import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from coursekit import main


def call(m, name, call_id="c", **args):
    return m.ask_tool(name, call_id, **args)["tool_calls"][0]


def echo(m):
    def echo(text: str):
        """原样返回。"""
        return text

    return m.tool(echo)


def check_same(m, folder):
    one = [{"function": {"name": "f", "arguments": '{"a": 1, "b": 2}'}}]
    two = [{"function": {"name": "f", "arguments": '{"b": 2, "a": 1}'}}]
    assert m.fingerprint(one) == m.fingerprint(two), "参数顺序不同，应该算同一个指纹"
    x, y = call(m, "f", text="1"), call(m, "g", text="2")
    assert m.fingerprint([x, y]) == m.fingerprint([y, x]), "调用顺序不同，应该算同一个指纹"


def check_different(m, folder):
    assert m.fingerprint([call(m, "f", text="1")]) != m.fingerprint([call(m, "f", text="2")]), "参数不同，指纹应该不同"
    assert m.fingerprint([call(m, "f", text="1")]) != m.fingerprint([call(m, "g", text="1")]), "工具不同，指纹应该不同"


def check_bad_json(m, folder):
    m.fingerprint([{"function": {"name": "f", "arguments": "{坏的"}}])


def check_stop(m, folder):
    model = m.ScriptedModel(m.ask_tool("echo", text="x"))
    end = m.Agent(model, [echo(m)], [m.LoopDetectionMiddleware(warn=3, limit=5)]).run("开始")
    count = sum(msg["role"] == "tool" for msg in end["state"]["messages"])
    assert count == 4, f"第 5 次应该被拦下，所以工具只执行 4 次，实际 {count} 次"
    assert end["reason"] == "completed", "去掉工具请求后，循环应该正常结束"
    last = end["state"]["messages"][-1]
    assert last["role"] == "assistant" and last["content"] and not last.get("tool_calls"), "最后应该是一条有文字、没有工具请求的回复"


def check_warn(m, folder):
    model = m.ScriptedModel(m.ask_tool("echo", text="x"))
    m.Agent(model, [echo(m)], [m.LoopDetectionMiddleware(warn=2, limit=4)]).run("开始")
    warned = [i for i, seen in enumerate(model.seen) if seen[-1]["role"] == "user" and i > 0]
    assert warned == [2], f"第 2 次重复之后的那次模型调用应该带上提醒，且只提醒一次，实际位置 {warned}"


def check_vary(m, folder):
    replies = [m.ask_tool("echo", f"c{i}", text=str(i)) for i in range(8)]
    end = m.Agent(m.ScriptedModel(*replies, m.say("完成")), [echo(m)], [m.LoopDetectionMiddleware()]).run("开始")
    assert end["state"]["messages"][-1]["content"] == "完成", "参数每次都不同，不应该被当成死循环"


def check_repair(m, folder):
    ask = m.ask_tools(m.ask_tool("f", "a"), m.ask_tool("f", "b"))
    result = {"role": "tool", "tool_call_id": "b", "content": "结果"}
    fixed = m.repair([m.user("问"), ask, result, m.user("继续")])
    assert [msg["role"] for msg in fixed] == ["user", "assistant", "tool", "tool", "user"], "应该补上缺少的结果"
    assert [msg.get("tool_call_id") for msg in fixed[2:4]] == ["a", "b"], "结果应该紧跟请求，并按请求顺序排列"
    assert fixed[2]["content"].startswith("Error") and fixed[3]["content"] == "结果", "补的内容以 Error 开头，已有结果保持不变"


def check_orphan(m, folder):
    orphan = {"role": "tool", "tool_call_id": "gone", "content": "没人要"}
    assert m.repair([m.user("问"), orphan, m.say("答")]) == [m.user("问"), m.say("答")], "找不到请求的结果应该丢掉"


def check_ask(m, folder):
    ran = []

    def pay(amount: str):
        """付款。"""
        ran.append(amount)
        return "已付款"

    both = m.ask_tools(m.ask_tool("ask_clarification", "a", question="确定吗？"), m.ask_tool("pay", "b", amount="100"))
    model = m.ScriptedModel(both, m.say("好"))
    agent = m.Agent(model, [m.ask_clarification, m.tool(pay)], [m.ToolErrorMiddleware(), m.ClarificationMiddleware()])
    end = agent.run("付款")
    assert end["reason"] == "waiting" and end["state"]["messages"][-1]["content"].startswith("确定吗"), "提问后应该停下来等用户"
    assert not ran, "用户还没回答，其他工具不能执行"
    assert agent.run("不用了")["reason"] == "completed", "用户回答后应该能继续"


CHECKS = [
    ("指纹：顺序无关", check_same),
    ("指纹：内容不同", check_different),
    ("指纹：参数不是合法 JSON", check_bad_json),
    ("重复调用被停止", check_stop),
    ("重复调用有提醒", check_warn),
    ("正常的多次调用不受影响", check_vary),
    ("补上缺少的结果", check_repair),
    ("丢掉多余的结果", check_orphan),
]
# 只在结课项目里检查
PROJECT_CHECKS = [("提问时暂停", check_ask)]

if __name__ == "__main__":
    main(CHECKS)
