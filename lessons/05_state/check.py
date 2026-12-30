import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from coursekit import main


def msg(message_id, text):
    return {"id": message_id, "role": "user", "content": text}


def check_append(m, folder):
    old = [msg("1", "甲")]
    merged = m.add_messages(old, [msg("2", "乙")])
    assert [x["content"] for x in merged] == ["甲", "乙"], "新消息应该追加在末尾"
    assert len(old) == 1, "不能修改传入的旧列表"


def check_replace(m, folder):
    old = [msg("1", "甲"), msg("2", "乙")]
    merged = m.add_messages(old, [msg("1", "改")])
    assert [x["content"] for x in merged] == ["改", "乙"], "id 相同时应该在原位置替换"
    assert old[0]["content"] == "甲", "不能修改传入的旧列表"


def check_id(m, folder):
    merged = m.add_messages([], [{"role": "user", "content": "甲"}, {"role": "user", "content": "乙"}])
    ids = [x.get("id") for x in merged]
    assert len(ids) == 2 and all(ids) and ids[0] != ids[1], "没有 id 的消息要补上不同的 id"


def check_same_batch(m, folder):
    merged = m.add_messages([], [msg("1", "甲"), msg("1", "改")])
    assert [x["content"] for x in merged] == ["改"], "同一批里 id 重复时，也应该只保留最后一条"


def check_unique(m, folder):
    old = ["b", "a"]
    assert m.merge_unique(old, ["a", "c"]) == ["b", "a", "c"], "要去重，并保持先后顺序"
    assert old == ["b", "a"], "不能修改传入的旧列表"


def check_apply(m, folder):
    state = m.new_state()
    one = m.apply_update(state, {"artifacts": ["a"], "summary": "旧"})
    two = m.apply_update(one, {"artifacts": ["b"], "summary": "新"})
    assert two["artifacts"] == ["a", "b"] and two["summary"] == "新", "每个字段应该用自己的 reducer 合并"
    assert state["artifacts"] == [] and one["artifacts"] == ["a"], "不能修改传入的旧状态"
    assert two["todos"] == [], "没有更新的字段应该保留原值"


def check_overwrite(m, folder):
    state = m.apply_update(m.new_state(), {"messages": [msg("1", "甲"), msg("2", "乙")]})
    after = m.apply_update(state, {"messages": m.Overwrite([msg("2", "乙")])})
    assert [x["content"] for x in after["messages"]] == ["乙"], "Overwrite 应该直接替换，不合并"


def check_save(m, folder):
    state = m.apply_update(m.new_state(), {"messages": [msg("1", "你好")], "artifacts": ["a"]})
    m.Checkpointer(folder).save("t1", state)
    assert m.Checkpointer(folder).load("t1") == state, "换一个 Checkpointer 对象，应该能读回同样的状态"
    assert m.Checkpointer(folder).load("t2") == m.new_state(), "没保存过的对话应该得到空状态"


def check_memory_copy(m, folder):
    saver = m.Checkpointer()
    saver.save("t1", m.new_state())
    saver.load("t1")["artifacts"].append("脏数据")
    assert saver.load("t1")["artifacts"] == [], "放在内存里时，读出来的应该是副本"


def check_thread_id(m, folder):
    for bad in ["../x", "a/b", "", "a" * 100, "C:x"]:
        try:
            m.Checkpointer(folder).load(bad)
        except ValueError:
            continue
        raise AssertionError(f"没有拦住危险的 thread_id：{bad[:20]!r}")


CHECKS = [
    ("追加新消息", check_append),
    ("替换同 id 的消息", check_replace),
    ("自动补 id", check_id),
    ("同一批里 id 重复", check_same_batch),
    ("产物去重", check_unique),
    ("按字段合并", check_apply),
    ("Overwrite 直接替换", check_overwrite),
]
PROJECT_CHECKS = [
    ("存盘再读取", check_save),
    ("内存存档互不影响", check_memory_copy),
    ("拦住危险的 thread_id", check_thread_id),
]

if __name__ == "__main__":
    main(CHECKS)
