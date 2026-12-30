"""agent 循环（第 1、3 课）：第 1 课的 while 循环，加上中间件、状态和事件。"""
import threading
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field

from .llm import user
from .middleware import ModelRequest, ToolRequest, wrap
from .state import Checkpointer, Overwrite, apply_update, with_id
from .tools import Command


@dataclass
class Context:
    """一次运行的上下文。state 会存盘，run 只在这次运行里有效。"""

    thread_id: str
    state: dict
    sandbox: object = None
    run: dict = field(default_factory=dict)
    cancel: threading.Event = field(default_factory=threading.Event)


class Agent:
    def __init__(self, model, tools=(), middlewares=(), system_prompt="", max_turns=20, checkpointer=None):
        self.model = model
        self.tools = {tool.name: tool for tool in tools}
        self.middlewares = list(middlewares)
        self.system_prompt = system_prompt
        self.max_turns = max_turns
        self.checkpointer = checkpointer or Checkpointer()

    def run(self, user_input, thread_id="default", sandbox=None, cancel=None):
        """跑完整个循环，返回最后一个事件：{"type": "end", "reason": ..., "state": ...}。"""
        for event in self.stream(user_input, thread_id, sandbox, cancel):
            pass
        return event

    def stream(self, user_input, thread_id="default", sandbox=None, cancel=None):
        """和 run 一样，但每有进展就产出一个事件。"""
        ctx = Context(thread_id, self.checkpointer.load(thread_id), sandbox, cancel=cancel or threading.Event())
        yield from self._update(ctx, {"messages": [user(user_input)]})
        yield from self._hooks(ctx, "before_agent", self.middlewares)

        reason = "max_turns"
        for _ in range(self.max_turns):
            if ctx.cancel.is_set():
                reason = "cancelled"
                break
            yield from self._hooks(ctx, "before_model", self.middlewares)
            yield from self._update(ctx, {"messages": [self._call_model(ctx)]})
            yield from self._hooks(ctx, "after_model", reversed(self.middlewares))

            # 重新从状态里取：after_model 可能改写了刚才那条回复。
            calls = ctx.state["messages"][-1].get("tool_calls")
            if not calls:
                reason = "completed"
                break
            commands = self._call_tools(ctx, calls)
            for command in commands:
                yield from self._update(ctx, command.update)
            if any(command.end for command in commands):
                reason = "waiting"
                break

        yield from self._hooks(ctx, "after_agent", reversed(self.middlewares))
        yield {"type": "end", "reason": reason, "state": ctx.state}

    def _update(self, ctx, update):
        """唯一修改状态的地方：合并、存盘、发事件。"""
        update = dict(update)
        messages = update.get("messages", [])
        if not isinstance(messages, Overwrite):
            messages = [with_id(message) for message in messages]
            if messages:
                update["messages"] = messages
        ctx.state = apply_update(ctx.state, update)
        self.checkpointer.save(ctx.thread_id, ctx.state)

        for message in [] if isinstance(messages, Overwrite) else messages:
            yield {"type": "message", "message": message}
        changed = {key: ctx.state[key] for key in update if key != "messages"}
        if changed:
            yield {"type": "state", "changed": changed}

    def _hooks(self, ctx, name, middlewares):
        for middleware in middlewares:
            update = getattr(middleware, name)(ctx)
            if update:
                yield from self._update(ctx, update)

    def _call_model(self, ctx):
        def core(request):
            system = [{"role": "system", "content": request.system_prompt}] if request.system_prompt else []
            return self.model(system + request.messages, request.tools)

        schemas = [tool.schema for tool in self.tools.values()]
        request = ModelRequest(ctx.state["messages"], schemas, self.system_prompt, ctx)
        return wrap(self.middlewares, "wrap_model_call", core)(request)

    def _call_tools(self, ctx, calls):
        def core(request):
            if request.name not in self.tools:
                raise LookupError(f"没有这个工具，可用的有：{'、'.join(self.tools)}")
            return self.tools[request.name].invoke(request.args, request.ctx)

        handler = wrap(self.middlewares, "wrap_tool_call", core)

        def execute(call):
            result = handler(ToolRequest(call, ctx))
            command = result if isinstance(result, Command) else Command(str(result))
            message = {"role": "tool", "tool_call_id": call["id"], "content": command.content}
            return Command(command.content, {**command.update, "messages": [message]}, command.end)

        # 并行执行，但结果按请求顺序返回；状态在全部完成后才逐个合并。
        with ThreadPoolExecutor(max_workers=8) as pool:
            return list(pool.map(execute, calls))
