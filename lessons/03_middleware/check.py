import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import threading
import time

from coursekit import main


def tracer(m, name, log):
    class Trace(m.Middleware):
        def wrap_tool_call(self, request, handler):
            log.append(f"{name} 前")
            result = handler(request + name)
            log.append(f"{name} 后")
            return result

    return Trace()


def check_empty(m, folder):
    assert m.wrap([], "wrap_tool_call", lambda request: request * 2)("甲") == "甲甲", "没有中间件时，应该直接执行 core"


def check_order(m, folder):
    log = []
    run = m.wrap([tracer(m, "A", log), tracer(m, "B", log)], "wrap_tool_call", lambda request: log.append("core") or request)
    result = run("")
    assert log == ["A 前", "B 前", "core", "B 后", "A 后"], f"顺序不对：{log}"
    assert result == "AB", "每一层对请求的修改，应该传给里面的一层"


def check_reuse(m, folder):
    log = []
    run = m.wrap([tracer(m, "A", log)], "wrap_tool_call", lambda request: request)
    assert run("1") == "1A" and run("2") == "2A", "同一个函数应该能反复调用"


def bad_tool(m):
    def boom(text: str):
        """总是失败。"""
        raise ValueError("库存不足")

    return m.tool(boom)


def check_error(m, folder):
    model = m.ScriptedModel(m.ask_tool("boom", text="x"), m.say("好的"))
    end = m.Agent(model, [bad_tool(m)], [m.ToolErrorMiddleware()]).run("开始")
    results = [msg["content"] for msg in end["state"]["messages"] if msg["role"] == "tool"]
    assert end["reason"] == "completed", "出错后循环应该继续"
    assert "库存不足" in results[0] and "boom" in results[0], f"错误消息里要有工具名和原因，实际是 {results[0]!r}"


def check_success(m, folder):
    def ok(text: str):
        """原样返回。"""
        return text

    model = m.ScriptedModel(m.ask_tool("ok", text="正常结果"), m.say("好的"))
    end = m.Agent(model, [m.tool(ok)], [m.ToolErrorMiddleware()]).run("开始")
    assert end["state"]["messages"][2]["content"] == "正常结果", "没出错时，结果不应该被改动"


def check_unknown(m, folder):
    model = m.ScriptedModel(m.ask_tool("no_such_tool"), m.say("好的"))
    end = m.Agent(model, [], [m.ToolErrorMiddleware()]).run("开始")
    assert "no_such_tool" in end["state"]["messages"][2]["content"], "模型编造工具名时，也应该得到错误消息"


def ping(m):
    def ping():
        """测试工具。"""
        return "pong"

    return m.tool(ping)


def check_hooks(m, folder):
    log = []

    class Hooks(m.Middleware):
        def __init__(self, name):
            self.name = name

        def before_agent(self, ctx):
            log.append(f"开始{self.name}")

        def before_model(self, ctx):
            log.append(f"前{self.name}")

        def after_model(self, ctx):
            log.append(f"后{self.name}")

        def after_agent(self, ctx):
            log.append(f"结束{self.name}")

    m.Agent(m.ScriptedModel(m.say("好")), [], [Hooks("A"), Hooks("B")]).run("开始")
    expected = ["开始A", "开始B", "前A", "前B", "后B", "后A", "结束B", "结束A"]
    assert log == expected, f"after 开头的钩子要倒序执行，实际是 {log}"


def check_max_turns(m, folder):
    model = m.ScriptedModel(m.ask_tool("ping"))
    end = m.Agent(model, [ping(m)], max_turns=3).run("开始")
    assert end["reason"] == "max_turns" and len(model.seen) == 3, "应该在 3 轮后停下"


def check_cancel(m, folder):
    cancel = threading.Event()

    def model(messages, tools):
        cancel.set()
        return m.ask_tool("ping")

    end = m.Agent(model, [ping(m)]).run("开始", cancel=cancel)
    assert end["reason"] == "cancelled", "收到取消信号后，应该在下一轮之前停下"
    assert end["state"]["messages"][-1]["role"] == "tool", "停下时，已发出的工具请求应该有结果"


def check_parallel(m, folder):
    barrier = threading.Barrier(2, timeout=5)

    def meet(delay: float):
        """两个调用要同时到达这里。"""
        barrier.wait()
        time.sleep(delay)
        return str(delay)

    model = m.ScriptedModel(m.ask_tools(m.ask_tool("meet", "a", delay=0.2), m.ask_tool("meet", "b", delay=0.0)), m.say("好"))
    end = m.Agent(model, [m.tool(meet)]).run("开始")
    results = [(x["tool_call_id"], x["content"]) for x in end["state"]["messages"][2:4]]
    assert results == [("a", "0.2"), ("b", "0.0")], f"先完成的不能插队，实际是 {results}"


def check_events(m, folder):
    events = list(m.Agent(m.ScriptedModel(m.ask_tool("ping"), m.say("好")), [ping(m)]).stream("开始"))
    roles = [e["message"]["role"] for e in events if e["type"] == "message"]
    assert roles == ["user", "assistant", "tool", "assistant"], f"每条消息都应该产生一个事件，实际是 {roles}"
    assert events[-1]["type"] == "end" and events[-1]["reason"] == "completed", "最后一个事件应该是 end"


CHECKS = [
    ("没有中间件", check_empty),
    ("执行顺序", check_order),
    ("可以反复调用", check_reuse),
    ("错误变成消息", check_error),
    ("正常结果不变", check_success),
    ("不存在的工具", check_unknown),
]
PROJECT_CHECKS = [
    ("钩子的执行顺序", check_hooks),
    ("轮数上限", check_max_turns),
    ("取消", check_cancel),
    ("并行执行，按顺序返回", check_parallel),
    ("事件流", check_events),
]

if __name__ == "__main__":
    main(CHECKS)
