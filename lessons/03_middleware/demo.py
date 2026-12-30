"""演示：多个中间件的执行顺序，以及同一个错误在加中间件前后的区别。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from minideer.agent import Agent
from minideer.llm import ScriptedModel, ask_tool, say
from minideer.middleware import Middleware, ToolErrorMiddleware, wrap
from minideer.tools import tool


class Trace(Middleware):
    def __init__(self, name):
        self.name = name

    def wrap_tool_call(self, request, handler):
        print(f"  进入 {self.name}")
        result = handler(request)
        print(f"  离开 {self.name}")
        return result


print("一、执行顺序，列表是 [A, B]：")
wrap([Trace("A"), Trace("B")], "wrap_tool_call", lambda request: print("    执行工具"))("请求")


@tool
def read_price(fruit: str):
    """查询价格。"""
    return {"苹果": "5 元"}[fruit]


def new_model():
    # 第一次把名字写错，看到错误后改正。
    return ScriptedModel(ask_tool("read_price", "c1", fruit="平果"), ask_tool("read_price", "c2", fruit="苹果"), say("苹果 5 元。"))


print("\n二、不加中间件：")
try:
    Agent(new_model(), [read_price]).run("苹果多少钱？")
except KeyError as error:
    print("  程序崩溃，KeyError:", error)

print("\n三、加上 ToolErrorMiddleware：")
for message in Agent(new_model(), [read_price], [ToolErrorMiddleware()]).run("苹果多少钱？")["state"]["messages"]:
    calls = [call["function"]["arguments"] for call in message.get("tool_calls") or []]
    print(f"  {message['role']:<9} {message.get('content') or calls}")
