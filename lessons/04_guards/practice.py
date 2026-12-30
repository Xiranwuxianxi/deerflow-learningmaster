"""第 4 课练习：循环检测和历史修复。写完运行 python check.py。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import json
from collections import Counter

from minideer import guards


def fingerprint(calls):
    """同样的工具加同样的参数，得到同样的字符串。

    calls 的每一项形如 {"function": {"name": "read", "arguments": '{"a": 1, "b": 2}'}}。
    参数顺序不同（{"b": 2, "a": 1}）、调用顺序不同，都应该算同一个指纹。
    """
    # 空 1：提示：json.dumps(..., sort_keys=True) 会按键名排序；arguments 可能不是合法 JSON。
    raise NotImplementedError("空 1：计算指纹")


class LoopDetectionMiddleware(guards.LoopDetectionMiddleware):
    # __init__（保存 self.warn、self.limit）和 wrap_model_call（注入提醒）已经继承过来。

    def after_model(self, ctx):
        message = ctx.state["messages"][-1]
        if not message.get("tool_calls"):
            return None
        # ctx.run 是这次运行专用的字典；setdefault 表示"没有就先放一个"。
        counts = ctx.run.setdefault("loop_counts", Counter())
        # 空 2：给这组调用的指纹计数。
        # 空 3：达到 self.limit 时，返回 {"messages": [改写后的消息]}：
        #       id 不变，tool_calls 设为 None，content 说明为什么停止。
        # 空 4：正好等于 self.warn 时，把提醒文字存到 ctx.run["loop_warning"]，返回 None。
        raise NotImplementedError("空 2 到空 4：检测重复调用")


def repair(messages):
    """保证每个工具请求后面都有且只有一个对应的结果。

    - 请求没有结果：补一条 content 以 "Error" 开头的 tool 消息。
    - 结果找不到请求：丢掉。
    """
    # 空 5：提示：先做一个字典 {tool_call_id: 结果消息}，再重新排列。
    raise NotImplementedError("空 5：修复历史")
