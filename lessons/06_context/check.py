import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from types import SimpleNamespace

from coursekit import main


def talk(m):
    """user, assistant(两个请求), tool, tool, assistant, user"""
    ask = m.ask_tools(m.ask_tool("f", "a"), m.ask_tool("f", "b"))
    results = [{"role": "tool", "tool_call_id": key, "content": "结果" * 50} for key in "ab"]
    return [m.user("最早的目标"), ask, *results, m.say("中间回答"), m.user("最新的问题")]


def context_of(m, summary=""):
    state = m.apply_update(m.new_state(), {"messages": talk(m), "summary": summary})
    return SimpleNamespace(state=state)


def check_short(m, folder):
    assert m.find_cutoff(talk(m), 10) == 0, "消息不够多时应该返回 0"


def check_cut(m, folder):
    assert m.find_cutoff(talk(m), 2) == 4, "保留最后 2 条，切分点应该是 4"


def check_pair(m, folder):
    assert m.find_cutoff(talk(m), 3) == 1, "切分点落在工具结果上时，要移到它的请求"
    assert m.find_cutoff(talk(m), 4) == 1, "切分点落在工具结果上时，要移到它的请求"


def check_below(m, folder):
    model = m.ScriptedModel(m.say("摘要"))
    assert not m.SummarizationMiddleware(model, trigger=10000, keep=2).before_model(context_of(m)), "没到阈值时不应该压缩"
    assert not m.SummarizationMiddleware(model, trigger=1, keep=50).before_model(context_of(m)), "没有可压缩的内容时应该返回 None"
    assert not model.seen, "不需要压缩时，不应该调用模型"


def check_compress(m, folder):
    model = m.ScriptedModel(m.say("新摘要"))
    ctx = context_of(m, summary="更早的摘要")
    update = m.SummarizationMiddleware(model, trigger=10, keep=2).before_model(ctx)
    state = m.apply_update(ctx.state, update)
    assert [x["content"] for x in state["messages"]] == ["中间回答", "最新的问题"], "应该只保留切分点之后的消息"
    assert state["summary"] == "新摘要", "摘要应该写进 summary"
    sent = str(model.seen[0])
    assert "最早的目标" in sent, "要压缩的旧消息应该发给模型"
    assert "更早的摘要" in sent, "已有的摘要也要发给模型，否则更早的内容会丢失"


def check_fail(m, folder):
    def broken(messages, tools):
        raise RuntimeError("接口超时")

    assert not m.SummarizationMiddleware(broken, trigger=10, keep=2).before_model(context_of(m)), "压缩失败时应该返回 None"
    empty = m.ScriptedModel(m.say(""))
    assert not m.SummarizationMiddleware(empty, trigger=10, keep=2).before_model(context_of(m)), "摘要为空时应该返回 None，不能丢掉旧消息"


def check_use(m, folder):
    model = m.ScriptedModel(m.say("回答"))
    summary = m.ScriptedModel(m.say("用户在做季度报告"))
    agent = m.Agent(model, [], [m.SummarizationMiddleware(summary, trigger=30, keep=1)])
    agent.run("第一个问题" * 5)
    end = agent.run("第二个问题" * 5)
    assert "用户在做季度报告" in str(model.seen[-1]), "压缩后，下一次调用模型应该带上摘要"
    assert "第一个问题" not in str(model.seen[-1]), "被压缩的消息不应该再发给模型"
    assert "用户在做季度报告" not in str(end["state"]["messages"]), "摘要只在调用时带上，不要存进 messages"


def check_reminder(m, folder):
    model = m.ScriptedModel(m.say("好"))
    agent = m.Agent(model, [], [m.DynamicContextMiddleware()], "固定提示")
    agent.run("一")
    agent.run("二")
    first, second = model.seen
    assert first[0]["content"] == second[0]["content"] == "固定提示", "system prompt 应该保持不变"
    assert "今天" in first[1]["content"] and first[1] == second[1], "日期提醒应该紧跟 system，并在整个对话里保持不变"


CHECKS = [
    ("消息不够多", check_short),
    ("普通切分", check_cut),
    ("不拆开请求和结果", check_pair),
    ("不需要压缩时不动", check_below),
    ("压缩并保留旧摘要", check_compress),
    ("压缩失败不影响主流程", check_fail),
    ("压缩后继续对话", check_use),
]
PROJECT_CHECKS = [("日期提醒固定不变", check_reminder)]

if __name__ == "__main__":
    main(CHECKS)
