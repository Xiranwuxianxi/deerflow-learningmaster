"""检查练习：python check.py。检查参考答案：python check.py answer。"""
import importlib
import json
import sys
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1])]

import mock_server
from coursekit import run_checks


def check_request(m, folder):
    messages = [{"role": "user", "content": "你好"}]
    headers, body = m.build_request(mock_server.MODEL, messages, mock_server.KEY)
    assert headers.get("Authorization") == f"Bearer {mock_server.KEY}", "Authorization 应该是 Bearer、空格、API Key"
    assert headers.get("Content-Type") == "application/json", "Content-Type 应该是 application/json"
    assert body == {"model": mock_server.MODEL, "messages": messages}, f"没有工具时，请求体只有 model 和 messages：{body}"
    assert m.build_request("a", messages, "k", tools=[1])[1].get("tools") == [1], "传了 tools 时要加进请求体"
    request = urllib.request.Request(mock_server.start() + "/chat/completions", json.dumps(body).encode("utf-8"), headers)
    with urllib.request.urlopen(request, timeout=10) as response:
        assert "你好" in json.load(response)["choices"][0]["message"]["content"], "模拟服务没有收到正确的内容"


def check_reply(m, folder):
    data = {"choices": [{"message": {"role": "assistant", "content": "好"}}], "usage": {"prompt_tokens": 3, "completion_tokens": 1, "total_tokens": 4}}
    assert m.read_reply(data) == ("好", 4), "应该返回 (文字, 总 token 数)"


def check_talk(m, folder):
    seen = []

    def send(messages):
        seen.append([message["content"] for message in messages])
        return {"role": "assistant", "content": f"第{len(seen)}次"}

    messages = []
    assert m.talk(messages, "甲", send) == "第1次", "应该返回回复的文字"
    m.talk(messages, "乙", send)
    assert seen == [["甲"], ["甲", "第1次", "乙"]], f"第二次应该带上之前的全部对话，实际发送：{seen}"
    assert [message["role"] for message in messages] == ["user", "assistant", "user", "assistant"], "回复也要保存进 messages"


def check_cost(m, folder):
    value = m.cost({"prompt_tokens": 1_000_000, "completion_tokens": 500_000}, 2, 4)
    assert abs(value - 4) < 1e-9, f"100 万输入（单价 2）加 50 万输出（单价 4）应该是 4 元，实际 {value}"


def check_retry(m, folder):
    def failing(*codes):
        left = list(codes)
        count = []

        def call():
            count.append(1)
            if left:
                raise m.ApiError(left.pop(0))
            return "成功"
        return call, count

    call, count = failing(429, 503)
    assert m.with_retry(call) == "成功" and len(count) == 3, "429 和 503 应该重试，第三次成功"
    for codes, times, reason in [((401,), 1, "401 不应该重试"), ((429, 429, 429, 429), 3, "最多重试 2 次，一共执行 3 次")]:
        call, count = failing(*codes)
        try:
            m.with_retry(call)
        except m.ApiError:
            pass
        else:
            raise AssertionError(f"{reason}，最后要把错误抛出去")
        assert len(count) == times, f"{reason}，实际执行了 {len(count)} 次"


def check_stream(m, folder):
    def line(content):
        return "data: " + json.dumps({"choices": [{"delta": {"content": content}}]})

    lines = [line("你"), "", line(None), line("好"), 'data: {"choices": [{"delta": {"role": "assistant"}}]}', 'data: {"choices": []}', "data: [DONE]"]
    assert m.join_stream(lines) == "你好", f"应该得到 你好，实际 {m.join_stream(lines)}"


CHECKS = [
    ("空 1 拼出请求", check_request),
    ("空 2 读取回复", check_reply),
    ("空 3 连续对话", check_talk),
    ("空 4 计算费用", check_cost),
    ("空 5 失败后重试", check_retry),
    ("空 6 流式输出", check_stream),
]

if __name__ == "__main__":
    sys.stdout.reconfigure(errors="replace")
    module = importlib.import_module("answer" if "answer" in sys.argv[1:] else "practice")
    raise SystemExit(0 if run_checks(CHECKS, module) == len(CHECKS) else 1)
