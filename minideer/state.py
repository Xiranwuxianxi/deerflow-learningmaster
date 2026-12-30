"""状态（第 5 课）：一个对话的全部信息，以及怎样合并更新、怎样存盘。"""
import copy
import json
import os
import re
import uuid
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Overwrite:
    """包住新值，表示"直接替换，不要合并"。"""

    value: object


def with_id(message):
    return message if message.get("id") else {**message, "id": uuid.uuid4().hex}


def add_messages(old, new):
    """追加消息；id 相同时原地替换，所以中间件可以改写某一条。"""
    merged = list(old)
    position = {message["id"]: i for i, message in enumerate(merged)}
    for message in map(with_id, new):
        if message["id"] in position:
            merged[position[message["id"]]] = message
        else:
            position[message["id"]] = len(merged)
            merged.append(message)
    return merged


def merge_unique(old, new):
    """拼接并去重，保持先后顺序。"""
    return list(dict.fromkeys(old + new))


def keep_last(old, new):
    return new


# 每个字段用哪个函数合并新旧值。这种函数叫 reducer。
REDUCERS = {
    "messages": add_messages,
    "artifacts": merge_unique,
    "todos": keep_last,
    "summary": keep_last,
    "reminder": keep_last,
}


def new_state():
    return {"messages": [], "artifacts": [], "todos": [], "summary": "", "reminder": ""}


def apply_update(state, update):
    """返回合并后的新状态，不修改旧状态。"""
    result = dict(state)
    for key, value in update.items():
        result[key] = value.value if isinstance(value, Overwrite) else REDUCERS[key](state[key], value)
    return result


def check_thread_id(thread_id):
    """thread_id 会变成文件夹名，必须限制字符，否则 ../ 就能跑到别处。"""
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", thread_id):
        raise ValueError("thread_id 只能包含字母、数字、下划线和短横线，最长 64 个字符")
    return thread_id


class Checkpointer:
    """每走一步就保存一次。folder 为 None 时只放在内存里。"""

    def __init__(self, folder=None):
        self.folder = Path(folder) if folder else None
        self.cache = {}

    def load(self, thread_id):
        check_thread_id(thread_id)
        if self.folder is None:
            return copy.deepcopy(self.cache.get(thread_id, new_state()))
        path = self.folder / f"{thread_id}.json"
        return {**new_state(), **json.loads(path.read_text(encoding="utf-8"))} if path.exists() else new_state()

    def save(self, thread_id, state):
        check_thread_id(thread_id)
        if self.folder is None:
            self.cache[thread_id] = copy.deepcopy(state)
            return
        self.folder.mkdir(parents=True, exist_ok=True)
        # 先写临时文件再改名：中途断电也不会留下半个文件。
        temp = self.folder / f"{thread_id}.tmp"
        temp.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(temp, self.folder / f"{thread_id}.json")
