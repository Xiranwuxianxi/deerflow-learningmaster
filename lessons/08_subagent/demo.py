"""演示：两个子 agent 并行工作，主 agent 的上下文里只留下结论。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import tempfile
import time

from minideer.agent import Agent
from minideer.context import estimate_tokens
from minideer.llm import ask_tool, ask_tools, say
from minideer.middleware import ToolErrorMiddleware
from minideer.sandbox import Sandbox
from minideer.subagent import SubagentLimitMiddleware, make_task_tool
from minideer.tools import tool


@tool
def read_long_page(topic: str):
    """读取一篇很长的资料。"""
    time.sleep(0.5)
    return f"{topic}的资料：" + "很长的正文" * 400


sizes = {"主 agent": 0, "子 agent": 0}


def model(messages, tools):
    names = [item["function"]["name"] for item in tools]
    role = "主 agent" if "task" in names else "子 agent"
    sizes[role] = max(sizes[role], estimate_tokens(messages))
    if messages[-1]["role"] == "tool":
        return say("A 更便宜，B 更快。" if role == "主 agent" else messages[-1]["content"][:5] + "已读完，结论是一句话。")
    if role == "主 agent":
        return ask_tools(*[ask_tool("task", f"t{x}", description=f"调查 {x}", prompt=f"阅读{x}的资料，给出一句话结论") for x in "AB"])
    return ask_tool("read_long_page", topic=messages[-1]["content"][2])


task = make_task_tool(model, [read_long_page], lambda: [ToolErrorMiddleware()])
with tempfile.TemporaryDirectory() as folder:
    started = time.time()
    end = Agent(model, [read_long_page, task], [ToolErrorMiddleware(), SubagentLimitMiddleware()]).run("比较 A 和 B", sandbox=Sandbox(folder))
    seconds = time.time() - started

print("主 agent 的全部消息：")
for message in end["state"]["messages"]:
    calls = [call["function"]["arguments"] for call in message.get("tool_calls") or []]
    print(f"  {message['role']:<9} {message.get('content') or calls}")
print(f"\n单次调用的最大长度：主 agent {sizes['主 agent']}，子 agent {sizes['子 agent']}（字符数）")
print(f"两份资料各要读 0.5 秒，总用时 {seconds:.1f} 秒，说明是并行的。")
