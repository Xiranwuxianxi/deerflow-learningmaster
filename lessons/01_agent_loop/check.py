"""检查 agent 循环写得对不对。

    python check.py          检查你的 practice.py
    python check.py answer   检查参考答案 agent.py
"""
import contextlib
import importlib
import io
import json
import sys

import agent
from models import ask_tool


def two_calls_model(seen):
    """第一轮同时请求两个工具，第二轮给出答案；顺便记录循环传来的内容。"""

    def model(messages, tools):
        seen.append(json.loads(json.dumps(messages)))
        if len(seen) == 1:
            reply = ask_tool("id_a", "echo", text="甲")
            reply["tool_calls"] += ask_tool("id_b", "echo", text="乙")["tool_calls"]
            return reply
        return {"role": "assistant", "content": "完成"}

    return model


def endless_model(messages, tools):
    return ask_tool("id_x", "echo", text="再来一次")


def check_start(run):
    seen = []
    run(two_calls_model(seen), "你好")
    roles = [m["role"] for m in seen[0]]
    assert roles == ["system", "user"], f"第一次调用模型时，消息应为 system、user，实际是 {roles}"
    assert seen[0][1]["content"] == "你好", "user 消息的内容应该是用户输入"


def check_tools(run):
    seen = []
    run(two_calls_model(seen), "你好")
    assert len(seen) == 2, f"工具执行完应该再问一次模型，共 2 次，实际 {len(seen)} 次"
    roles = [m["role"] for m in seen[1]]
    expected = ["system", "user", "assistant", "tool", "tool"]
    assert roles == expected, f"第二次调用模型时，消息应为 {expected}，实际是 {roles}"
    assert [m["content"] for m in seen[1][3:]] == ["收到甲", "收到乙"], "工具结果的内容或顺序不对"


def check_ids(run):
    seen = []
    run(two_calls_model(seen), "你好")
    ids = [m.get("tool_call_id") for m in seen[-1] if m["role"] == "tool"]
    assert ids == ["id_a", "id_b"], f"tool_call_id 应与请求一一对应，实际是 {ids}"


def check_finish(run):
    answer, messages = run(two_calls_model([]), "你好")
    assert answer == "完成", f"应返回模型最后的回答，实际是 {answer!r}"
    assert messages[-1].get("content") == "完成", "最后一条回答也要保存在 messages 里"


def check_limit(run):
    try:
        run(endless_model, "你好")
    except RuntimeError as error:
        if isinstance(error, NotImplementedError):
            raise
        return
    raise AssertionError("模型一直请求工具时，应该在 MAX_TURNS 轮后停下并报错")


CHECKS = [
    ("初始消息正确", check_start),
    ("能执行一次回复里的多个工具", check_tools),
    ("结果和调用能对应上", check_ids),
    ("没有工具请求时结束", check_finish),
    ("不会无限循环", check_limit),
]


def main():
    sys.stdout.reconfigure(errors="replace")
    name = "agent" if "answer" in sys.argv[1:] else "practice"
    agent.TOOLS["echo"] = lambda text: f"收到{text}"
    run = importlib.import_module(name).run_agent

    passed = 0
    for title, check in CHECKS:
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                check(run)
        except NotImplementedError as error:
            print(f"[还没写] {title}：{error}")
        except AssertionError as error:
            print(f"[未通过] {title}：{error}")
        except Exception as error:
            print(f"[出错了] {title}：{type(error).__name__}: {error}")
        else:
            passed += 1
            print(f"[通过]   {title}")

    print(f"\n{name}.py：{passed}/{len(CHECKS)} 通过")
    return 0 if passed == len(CHECKS) else 1


if __name__ == "__main__":
    raise SystemExit(main())
