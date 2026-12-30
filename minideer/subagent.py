"""子 agent（第 8 课）：把一块独立的工作交给另一个 agent，只收回结论。"""
from .agent import Agent
from .middleware import Middleware
from .tools import Command, tool

NOT_FOR_CHILD = {"task", "ask_clarification"}
CHILD_PROMPT = "你是子 agent，独立完成交给你的任务。不能向用户提问。完成后简要汇报：做了什么、关键结果、相关文件路径、遇到的问题。"


def pick_child_tools(tools):
    """子 agent 不能再派子 agent，也不能直接问用户。"""
    return [item for item in tools if item.name not in NOT_FOR_CHILD]


def run_child(ctx, model, tools, middlewares, prompt, max_turns=15):
    """用全新的状态跑一个子 agent。ctx 是主 agent 的上下文。"""
    child = Agent(model, pick_child_tools(tools), middlewares, CHILD_PROMPT, max_turns)
    # 新的状态（上下文隔离），同一个沙箱（文件共享），同一个取消信号。
    result = child.run(prompt, sandbox=ctx.sandbox, cancel=ctx.cancel)
    report = result["state"]["messages"][-1].get("content") or "（没有内容）"
    if result["reason"] != "completed":
        report = f"子任务没有正常完成（{result['reason']}）。最后的内容：{report}"
    return Command(report, {"artifacts": result["state"]["artifacts"]})


def make_task_tool(model, tools, make_middlewares, max_turns=15):
    """make_middlewares 是函数而不是列表：每个子 agent 都要一套新的中间件。"""

    @tool
    def task(ctx, description: str, prompt: str):
        """把一个独立的任务交给子 agent。适合可以并行的工作，或会产生大量中间内容的调查。

        子 agent 看不到当前对话，所以 prompt 必须写全背景、要求和文件路径。
        不要只因为任务复杂就使用；互相依赖的步骤请自己完成。

        description: 三到五个词的任务名称
        prompt: 完整的任务说明
        """
        return run_child(ctx, model, tools, make_middlewares(), prompt, max_turns)

    return task


def limit_calls(calls, allowed):
    """只保留前 allowed 个 task 调用，其他工具不受影响。"""
    kept = []
    for call in calls:
        if call["function"]["name"] == "task":
            if allowed <= 0:
                continue
            allowed -= 1
        kept.append(call)
    return kept


class SubagentLimitMiddleware(Middleware):
    """模型不一定遵守提示词，所以在代码里限制数量。"""

    def __init__(self, max_concurrent=3, max_total=6):
        self.max_concurrent, self.max_total = max_concurrent, max_total

    def after_model(self, ctx):
        message = ctx.state["messages"][-1]
        calls = message.get("tool_calls") or []
        used = ctx.run.get("task_count", 0)
        kept = limit_calls(calls, min(self.max_concurrent, self.max_total - used))
        ctx.run["task_count"] = used + sum(call["function"]["name"] == "task" for call in kept)
        if len(kept) == len(calls):
            return None
        note = f"（子任务数量超过上限，去掉了 {len(calls) - len(kept)} 个）"
        return {"messages": [{**message, "content": (message.get("content") or "") + note, "tool_calls": kept or None}]}
