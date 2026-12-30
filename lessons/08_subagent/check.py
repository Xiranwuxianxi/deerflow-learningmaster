import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import threading
from types import SimpleNamespace

from coursekit import main


def make_tool(m, name):
    def func(text: str = ""):
        """测试工具。"""
        return "结果"

    func.__name__ = name
    return m.tool(func)


def parent(m, folder):
    return SimpleNamespace(sandbox=m.Sandbox(folder), cancel=threading.Event())


def check_tools(m, folder):
    tools = [make_tool(m, name) for name in ["read_file", "task", "ask_clarification", "ls"]]
    assert [t.name for t in m.pick_child_tools(tools)] == ["read_file", "ls"], "应该去掉 task 和 ask_clarification"
    assert len(tools) == 4, "不能修改传入的列表"


def check_result(m, folder):
    model = m.ScriptedModel(m.ask_tool("write_file", path="a.md", content="内容"), m.say("写好了"))
    command = m.run_child(parent(m, folder), model, m.FILE_TOOLS, [m.ToolErrorMiddleware()], "写 a.md")
    assert command.content == "写好了", "只应该返回最后的结论"
    assert command.update.get("artifacts") == ["a.md"], "子 agent 的产物应该交还给主 agent"
    assert (folder / "a.md").exists(), "子 agent 应该和主 agent 用同一个沙箱"


def check_isolated(m, folder):
    model = m.ScriptedModel(m.say("好"))
    m.run_child(parent(m, folder), model, [], [], "完整的任务说明")
    assert [x["role"] for x in model.seen[0]] == ["system", "user"], "子 agent 应该从全新的对话开始"
    assert model.seen[0][1]["content"] == "完整的任务说明", "任务说明应该作为 user 消息"


def check_unfinished(m, folder):
    model = m.ScriptedModel(m.ask_tool("ls"))
    command = m.run_child(parent(m, folder), model, m.FILE_TOOLS, [], "一直查", max_turns=2)
    assert "max_turns" in command.content, "没做完时，要把原因告诉主 agent"


def check_cancel(m, folder):
    ctx = parent(m, folder)
    ctx.cancel.set()
    model = m.ScriptedModel(m.say("好"))
    m.run_child(ctx, model, [], [], "任务")
    assert not model.seen, "主 agent 已取消时，子 agent 也应该停下"


def check_limit(m, folder):
    calls = [m.ask_tool(name, key)["tool_calls"][0] for name, key in [("task", "1"), ("ls", "2"), ("task", "3"), ("task", "4")]]
    for allowed, expected in [(2, ["1", "2", "3"]), (0, ["2"]), (-1, ["2"]), (9, ["1", "2", "3", "4"])]:
        ids = [call["id"] for call in m.limit_calls(calls, allowed)]
        assert ids == expected, f"allowed={allowed} 时应保留 {expected}，实际 {ids}"


def check_parallel(m, folder):
    barrier = threading.Barrier(2, timeout=5)

    def model(messages, tools):
        if any(t["function"]["name"] == "task" for t in tools):
            if messages[-1]["role"] == "tool":
                return m.say("汇总")
            return m.ask_tools(*[m.ask_tool("task", key, description=key, prompt=key) for key in "ab"])
        barrier.wait()  # 两个子 agent 必须同时运行到这里，否则超时报错
        return m.say(f"{messages[-1]['content']} 完成")

    task = m.make_task_tool(model, [], lambda: [])
    end = m.Agent(model, [task]).run("开始", sandbox=m.Sandbox(folder))
    assert [x["content"] for x in end["state"]["messages"][2:4]] == ["a 完成", "b 完成"], "结果应该按请求顺序返回"


def check_total(m, folder):
    def task(description: str, prompt: str):
        """子任务。"""
        ran.append(prompt)
        return "完成"

    ran = []
    replies = [m.ask_tools(*[m.ask_tool("task", f"{i}{j}", description="", prompt=f"{i}{j}") for j in range(4)]) for i in range(3)]
    m.Agent(m.ScriptedModel(*replies, m.say("好")), [m.tool(task)], [m.SubagentLimitMiddleware(3, 5)]).run("开始")
    assert len(ran) == 5, f"每次最多 3 个、总共最多 5 个，实际执行了 {len(ran)} 个"


CHECKS = [
    ("子 agent 的工具", check_tools),
    ("返回结论和产物", check_result),
    ("上下文隔离", check_isolated),
    ("没做完时说明原因", check_unfinished),
    ("取消信号", check_cancel),
    ("限制数量", check_limit),
]
PROJECT_CHECKS = [
    ("并行运行", check_parallel),
    ("并发和总数上限", check_total),
]

if __name__ == "__main__":
    main(CHECKS)
