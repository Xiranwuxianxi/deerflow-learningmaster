"""演示：死循环、中断后的历史、向用户提问。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from minideer.agent import Agent
from minideer.guards import ClarificationMiddleware, LoopDetectionMiddleware, ask_clarification, repair
from minideer.llm import ScriptedModel, ask_tool, say, user
from minideer.tools import tool


@tool
def check_status(job: str):
    """查询任务状态。"""
    return "还在处理"


def show(end):
    print(f"  调用工具 {sum(m['role'] == 'tool' for m in end['state']['messages'])} 次，结束原因 {end['reason']}")
    print(f"  最后一条：{end['state']['messages'][-1]['content']}")


stubborn = ask_tool("check_status", job="A")
print("一、模型重复同一个请求，不加防护：")
end = Agent(ScriptedModel(stubborn), [check_status]).run("查一下 A")
print(f"  调用工具 {sum(m['role'] == 'tool' for m in end['state']['messages'])} 次，结束原因 {end['reason']}")
print("\n二、加上 LoopDetection：")
show(Agent(ScriptedModel(stubborn), [check_status], [LoopDetectionMiddleware()]).run("查一下 A"))

print("\n三、修复被打断的历史：")
broken = [user("查一下 A"), stubborn, user("算了，换个问题")]
print("  修复前：", [m["role"] for m in broken])
print("  修复后：", [m["role"] for m in repair(broken)])

print("\n四、向用户提问，然后接着聊：")
model = ScriptedModel(ask_tool("ask_clarification", question="要哪种格式？", options=["Word", "PDF"]), say("好的，用 Word。"))
agent = Agent(model, [ask_clarification], [ClarificationMiddleware()])
show(agent.run("帮我导出"))
show(agent.run("Word"))
