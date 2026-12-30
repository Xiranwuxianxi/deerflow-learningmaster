"""第 8 课练习：子 agent。写完运行 python check.py。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from minideer.agent import Agent
from minideer.subagent import CHILD_PROMPT, NOT_FOR_CHILD
from minideer.tools import Command


def pick_child_tools(tools):
    """去掉名字在 NOT_FOR_CHILD 里的工具，返回新列表。"""
    # 想一想：如果子 agent 也有 task 工具，会发生什么？
    raise NotImplementedError("空 1：挑选子 agent 的工具")


def run_child(ctx, model, tools, middlewares, prompt, max_turns=15):
    """跑一个子 agent，返回 Command。ctx 是主 agent 的上下文，有 ctx.sandbox 和 ctx.cancel。"""
    # 空 2：创建 Agent(model, 工具列表, middlewares, CHILD_PROMPT, max_turns)。
    # 空 3：调用 child.run(prompt, sandbox=..., cancel=...)。
    #       返回值形如 {"reason": "completed", "state": {"messages": [...], "artifacts": [...]}}。
    # 空 4：返回 Command(最后一条消息的内容, {"artifacts": 子 agent 的产物})。
    #       reason 不是 "completed" 时，内容里要写明 reason，让主 agent 知道没做完。
    raise NotImplementedError("空 2 到空 4：运行子 agent")


def limit_calls(calls, allowed):
    """只保留前 allowed 个 task 调用，其他工具全部保留，顺序不变。allowed 可能是 0 或负数。"""
    # 提示：工具名在 call["function"]["name"]。
    raise NotImplementedError("空 5：限制数量")
