"""防护中间件（第 4 课）：处理模型和用户的各种意外。"""
import json
from collections import Counter

from .llm import user
from .middleware import Middleware
from .tools import Command, tool


def fingerprint(calls):
    """同样的工具加同样的参数，得到同样的指纹；与参数和调用的先后顺序无关。"""
    parts = []
    for call in calls:
        function = call["function"]
        try:
            args = json.dumps(json.loads(function["arguments"]), sort_keys=True, ensure_ascii=False)
        except ValueError:
            args = function["arguments"]
        parts.append(f"{function['name']}:{args}")
    return "|".join(sorted(parts))


class LoopDetectionMiddleware(Middleware):
    """反复做同一个调用时，先提醒，再强制停止。"""

    def __init__(self, warn=3, limit=5):
        self.warn, self.limit = warn, limit

    def after_model(self, ctx):
        message = ctx.state["messages"][-1]
        if not message.get("tool_calls"):
            return None
        counts = ctx.run.setdefault("loop_counts", Counter())
        key = fingerprint(message["tool_calls"])
        counts[key] += 1
        if counts[key] >= self.limit:
            # 去掉工具请求，循环自然就结束了。id 不变，所以是替换而不是追加。
            text = (message.get("content") or "") + "检测到重复调用，已停止。请换一种说法或提供更多信息。"
            return {"messages": [{**message, "content": text, "tool_calls": None}]}
        if counts[key] == self.warn:
            # 现在不能插消息：工具请求后面必须紧跟工具结果。先记下，下次调用模型时再加。
            ctx.run["loop_warning"] = "你在重复同一个调用。请换一种做法，或根据已有结果直接回答。"
        return None

    def wrap_model_call(self, request, handler):
        warning = request.ctx.run.pop("loop_warning", None)
        if warning:
            request = request.override(messages=request.messages + [user(warning)])
        return handler(request)


def repair(messages):
    """保证每个工具请求后面都有且只有一个对应的结果。"""
    results = {m["tool_call_id"]: m for m in messages if m["role"] == "tool"}
    fixed = []
    for message in messages:
        if message["role"] == "tool":
            continue  # 统一在对应的请求后面放回；找不到请求的就丢掉
        fixed.append(message)
        for call in message.get("tool_calls") or []:
            missing = {"role": "tool", "tool_call_id": call["id"], "content": "Error: 调用被中断，没有结果。"}
            fixed.append(results.get(call["id"], missing))
    return fixed


class DanglingToolCallMiddleware(Middleware):
    """上次运行被打断时，历史里会留下没有结果的请求。发给模型前补好。"""

    def wrap_model_call(self, request, handler):
        return handler(request.override(messages=repair(request.messages)))


@tool
def ask_clarification(question: str, options: list = None):
    """信息不足、无法继续时向用户提问。调用后会暂停，等待用户回答。

    question: 要问的问题
    options: 可选的答案
    """
    raise RuntimeError("这个工具由 ClarificationMiddleware 拦截，不应该真正执行")


class ClarificationMiddleware(Middleware):
    """拦下提问工具：不执行它，而是结束本次运行，把问题交给用户。"""

    def after_model(self, ctx):
        message = ctx.state["messages"][-1]
        calls = message.get("tool_calls") or []
        asks = [call for call in calls if call["function"]["name"] == "ask_clarification"]
        # 要提问，就不能同时做别的事，否则用户还没回答，事情已经做了。
        if asks and len(calls) > 1:
            return {"messages": [{**message, "tool_calls": asks[:1]}]}
        return None

    def wrap_tool_call(self, request, handler):
        if request.name != "ask_clarification":
            return handler(request)
        args = request.args
        lines = [args["question"]] + [f"{i}. {option}" for i, option in enumerate(args.get("options") or [], 1)]
        return Command("\n".join(lines), end=True)
