"""第 6 课练习：上下文压缩。写完运行 python check.py。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import json

from minideer import context
from minideer.context import SUMMARY_PROMPT, estimate_tokens
from minideer.llm import user
from minideer.state import Overwrite


def find_cutoff(messages, keep):
    """返回一个下标：它之前的消息会被压缩，从它开始的消息原样保留。

    - 至少保留最后 keep 条；消息总数不够 keep 条时返回 0。
    - 保留部分的第一条不能是 role 为 "tool" 的消息，遇到就往前移。
    """
    raise NotImplementedError("空 1：找切分点")


class SummarizationMiddleware(context.SummarizationMiddleware):
    # 已经继承过来：self.model、self.trigger、self.keep，以及把摘要带给模型的 wrap_model_call。

    def before_model(self, ctx):
        messages = ctx.state["messages"]
        # 空 2：没有可压缩的内容，或 estimate_tokens(messages) 小于 self.trigger 时，返回 None。
        # 空 3：调用 self.model([system 消息, user 消息], [])，得到摘要文字。
        #       system 用 SUMMARY_PROMPT；user 消息里放"已有摘要"和要压缩的旧消息。
        #       调用失败或没有内容时返回 None，不能影响主流程。
        # 空 4：返回状态更新：messages 用 Overwrite 换成保留部分，summary 换成新摘要。
        raise NotImplementedError("空 2 到空 4：压缩旧消息")
