"""第 1 课：最小的 agent。

运行：
    python agent.py           用模拟的模型演示，不联网、不花钱
    python agent.py --crash   看最小版怎么崩溃（第 3 课要解决的问题）
    python agent.py --real    换成真实大模型
"""
import json
import sys
from pathlib import Path

from models import crash_model, real_model, script_model

WORKSPACE = Path(__file__).resolve().parent / "workspace"
MAX_TURNS = 10
SYSTEM_PROMPT = "你是一个办公助手。需要读写文件时使用工具，完成后用一句话告诉用户结论。"


# ---------- 1. 工具：就是普通的 Python 函数 ----------

def safe_path(name):
    """只允许访问 workspace 里的文件，防止模型读写别的地方。"""
    path = (WORKSPACE / name).resolve()
    if WORKSPACE not in path.parents:
        raise PermissionError(f"不允许访问 workspace 以外的路径：{name}")
    return path


def read_file(path):
    return safe_path(path).read_text(encoding="utf-8")


def write_file(path, content):
    safe_path(path).write_text(content, encoding="utf-8")
    return f"已写入 {path}，共 {len(content)} 个字符"


# 名字 -> 函数。模型只能说出名字，由我们负责找到函数并执行。
TOOLS = {"read_file": read_file, "write_file": write_file}


# ---------- 2. 工具说明：模型看不到函数代码，只能看到这些文字 ----------

def describe(name, description, params):
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": {k: {"type": "string", "description": v} for k, v in params.items()},
                "required": list(params),
            },
        },
    }


TOOL_SCHEMAS = [
    describe("read_file", "读取一个文本文件的全部内容", {"path": "文件名，例如 sales.txt"}),
    describe("write_file", "把内容写入文本文件，会覆盖原内容", {"path": "文件名", "content": "要写入的内容"}),
]


# ---------- 3. 核心：agent 循环 ----------

def run_agent(model, user_input):
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_input},
    ]

    for _ in range(MAX_TURNS):
        # 把完整历史发给模型。模型没有记忆，它知道的一切都在 messages 里。
        reply = model(messages, TOOL_SCHEMAS)
        messages.append(reply)
        show(reply)

        # 不再请求工具，说明任务完成。
        if not reply.get("tool_calls"):
            return reply["content"], messages

        # 一次回复可能请求多个工具，逐个执行。
        for call in reply["tool_calls"]:
            name = call["function"]["name"]
            args = json.loads(call["function"]["arguments"])
            result = TOOLS[name](**args)
            message = {"role": "tool", "tool_call_id": call["id"], "content": result}
            messages.append(message)
            show(message)

    raise RuntimeError(f"超过 {MAX_TURNS} 轮还没有完成")


def show(message):
    """把每一步打印出来，方便观察循环。"""
    if message["role"] == "tool":
        print(f"[工具结果] {message['content'].strip()}\n")
        return
    for call in message.get("tool_calls") or []:
        print(f"[模型请求] {call['function']['name']} {call['function']['arguments']}")
    if message.get("content"):
        print(f"[模型回答] {message['content']}")


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="replace")
    if "--real" in sys.argv:
        chosen = real_model
    elif "--crash" in sys.argv:
        chosen = crash_model
    else:
        chosen = script_model

    question = "看看 sales.txt，哪家公司营收最高？把结论写进 report.txt。"
    print(f"[用户] {question}\n")
    run_agent(chosen, question)
