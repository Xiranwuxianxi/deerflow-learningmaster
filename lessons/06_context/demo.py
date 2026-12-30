"""演示：对话越来越长时，压缩前后每次发给模型多少内容。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from minideer.agent import Agent
from minideer.context import DynamicContextMiddleware, SummarizationMiddleware, estimate_tokens
from minideer.llm import ScriptedModel, ask_tool, say
from minideer.tools import tool


@tool
def read_page(number: int):
    """读取一页资料。"""
    return f"第 {number} 页：" + "资料" * 100


def run(middlewares):
    model = ScriptedModel(*[ask_tool("read_page", f"c{i}", number=i) for i in range(1, 9)], say("读完了。"))
    Agent(model, [read_page], middlewares).run("读完 8 页资料，然后总结")
    return model.seen


summarizer = ScriptedModel(say("用户要求读完 8 页资料后总结，前几页已读完。"))
before = run([])
after = run([SummarizationMiddleware(summarizer, trigger=1000, keep=4)])
print("每次调用模型时的内容长度（字符数）：")
print("  轮次  不压缩  压缩")
for i, (a, b) in enumerate(zip(before, after), 1):
    print(f"  {i:>4}  {estimate_tokens(a):>6}  {estimate_tokens(b):>4}")
print(f"  合计  {sum(map(estimate_tokens, before)):>6}  {sum(map(estimate_tokens, after)):>4}")
extra = sum(map(estimate_tokens, summarizer.seen))
print(f"\n压缩了 {len(summarizer.seen)} 次，写摘要另外读了 {extra} 个字符，这部分开销也要算上。")
print("最后一次调用时，模型看到：")
for message in after[-1]:
    print(f"  {message['role']:<9} {(message.get('content') or '请求工具')[:40]!r}")

print("\n日期和记忆放在 system prompt 外面：")
model = ScriptedModel(say("好的"))
Agent(model, [], [DynamicContextMiddleware()], "你是一个助手。").run("你好")
for message in model.seen[0]:
    print(f"  {message['role']:<9} {message['content']!r}")
