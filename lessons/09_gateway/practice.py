"""第 9 课练习：SSE 和断线续传。写完运行 python check.py。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import json

from minideer import server


def format_sse(event, data, event_id=None):
    """拼出一个 SSE 事件。format_sse("end", {"a": 1}, 3) 应该得到：

    event: end
    data: {"a": 1}
    id: 3
    （空行）

    也就是每个字段一行，最后以两个换行符结束。data 是 JSON，中文不转义。event_id 为 None 时没有 id 行。
    """
    raise NotImplementedError("空 1：拼出 SSE 文本")


class StreamBridge(server.StreamBridge):
    # 已经继承过来：
    #   self.events[run_id]  事件列表，每项是 (事件名, 数据)
    #   self.ended           已结束的 run_id 集合
    #   self.condition       锁加通知：publish 和 finish 会叫醒正在等待的人

    def subscribe(self, run_id, after=0, heartbeat=15):
        """从第 after 个事件之后开始，逐个 yield (编号, 事件名, 数据)，编号从 1 开始。

        - 有新事件：yield 它。
        - 没有新事件，而且运行已结束：return。
        - 没有新事件，还在运行：self.condition.wait(timeout=heartbeat)。
          被叫醒时返回 True，继续循环；超时返回 False，yield None 作为心跳。

        注意：读取数据要放在 with self.condition: 里面，yield 要放在外面。
        """
        raise NotImplementedError("空 2：订阅事件")
        yield  # 有 yield 的函数才是生成器。写完后删掉这两行
