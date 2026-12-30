"""第 5 课练习：状态合并。写完运行 python check.py。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from minideer.state import Overwrite, keep_last, with_id


def add_messages(old, new):
    """把 new 合并进 old，返回新列表，不能修改 old。

    - new 里的消息 id 没出现过：追加到末尾。
    - id 已经存在：在原来的位置替换。
    - 新消息可能没有 id，先用 with_id(message) 补上。old 里的消息都有 id。
    """
    raise NotImplementedError("空 1：合并消息")


def merge_unique(old, new):
    """拼接两个列表并去重，保持先后顺序。"""
    # 提示：dict.fromkeys(列表) 会去重，而且保持顺序。
    raise NotImplementedError("空 2：合并产物清单")


REDUCERS = {
    "messages": add_messages,
    "artifacts": merge_unique,
    "todos": keep_last,
    "summary": keep_last,
    "reminder": keep_last,
}


def apply_update(state, update):
    """把 update 合并进 state，返回新字典，不能修改原来的 state。

    - 普通的值：用 REDUCERS[字段名](旧值, 新值) 合并。
    - Overwrite(新值)：直接替换，用 value.value 取出里面的新值。
    """
    raise NotImplementedError("空 3：合并状态")
