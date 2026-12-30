"""结课项目验收。

python acceptance.py            检查 mydeer（你写的）
python acceptance.py 3          只检查第 3 个里程碑
python acceptance.py answer     检查参考实现 minideer
"""
import importlib.util
import json
import sys
import threading
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1])]

from coursekit import Names, run_checks


def tool_texts(end):
    return [message["content"] for message in end["state"]["messages"] if message["role"] == "tool"]


def check_files(m, folder):
    model = m.ScriptedModel(
        m.ask_tool("write_todos", todos=["[进行中] 读数据", "[待办] 写报告"]),
        m.ask_tool("read_file", path="/workspace/sales.txt"),
        m.ask_tool("write_file", path="/workspace/report.md", content="合计 300"),
        m.ask_tool("str_replace", path="/workspace/report.md", old="300", new="300 元"),
        m.say("报告在 /workspace/report.md"),
    )
    app = m.create_mini_deer(model, folder)
    app.sandbox("t1").write("/workspace/sales.txt", "一月 100\n二月 200")
    end = app.run("汇总销售", "t1")
    assert end["reason"] == "completed", f"应该正常结束，实际 {end['reason']}"
    assert app.sandbox("t1").read("/workspace/report.md") == "合计 300 元", "报告内容不对"
    assert end["state"]["artifacts"] == ["/workspace/report.md"], "产物清单不对"
    assert len(end["state"]["todos"]) == 2, "任务清单没有保存"
    assert app.sandbox("t2").list("/workspace") == [], "不同对话的文件应该互相看不到"


def check_recover(m, folder):
    model = m.ScriptedModel(
        m.ask_tool("read_file", path="/workspace/sale.txt"),
        m.ask_tool("read_file", path="../../../secret.txt"),
        m.ask_tool("no_such_tool"),
        m.say("没有找到文件"),
    )
    end = m.create_mini_deer(model, folder).run("读文件")
    assert end["reason"] == "completed", "工具出错后，agent 应该继续工作"
    assert all(text.startswith("Error") for text in tool_texts(end)), f"三次调用都应该得到错误消息：{tool_texts(end)}"


def check_skill(m, folder):
    model = m.ScriptedModel(m.ask_tool("read_file", path="/skills/weekly-report/SKILL.md"), m.say("好的"))
    end = m.create_mini_deer(model, folder).run("写周报")
    system = model.seen[0][0]
    assert system["role"] == "system" and "/skills/weekly-report/SKILL.md" in system["content"], "system prompt 里应该有 skill 目录"
    assert "待补充" not in system["content"], "全文不应该放进 system prompt"
    assert "待补充" in tool_texts(end)[0], "模型应该能用 read_file 读到全文"


def check_restart(m, folder):
    m.create_mini_deer(m.ScriptedModel(m.say("记住了")), folder).run("项目代号是蓝鲸", "t1")
    model = m.ScriptedModel(m.say("蓝鲸"))
    m.create_mini_deer(model, folder).run("代号是什么？", "t1")
    assert "项目代号是蓝鲸" in str(model.seen[0]), "重启后应该能接着之前的对话"


def check_interrupted(m, folder):
    def crash(messages, tools):
        if messages[-1]["role"] == "user":
            return m.ask_tool("read_file", "lost", path="/workspace/a.txt")
        raise AssertionError("不应该走到这里")

    app = m.create_mini_deer(crash, folder)
    for event in app.stream("读文件", "t1"):
        if event["type"] == "message" and event["message"].get("tool_calls"):
            break  # 工具请求已保存，结果还没有：相当于这时程序被关掉
    model = m.ScriptedModel(m.say("好的"))
    assert m.create_mini_deer(model, folder).run("继续", "t1")["reason"] == "completed", "中断后应该能继续"
    assert "tool" in [message["role"] for message in model.seen[0]], "发给模型前，应该补上缺少的工具结果"


def check_clarify(m, folder):
    model = m.ScriptedModel(m.ask_tool("ask_clarification", question="哪个季度？", options=["一季度", "二季度"]), m.say("好的，一季度。"))
    app = m.create_mini_deer(model, folder)
    end = app.run("写季度报告")
    assert end["reason"] == "waiting" and "哪个季度" in tool_texts(end)[-1], "提问后应该暂停"
    assert app.run("一季度")["reason"] == "completed", "回答后应该继续"


def check_loop(m, folder):
    end = m.create_mini_deer(m.ScriptedModel(m.ask_tool("ls")), folder).run("看看文件")
    assert end["reason"] == "completed" and len(tool_texts(end)) < 10, "重复调用应该被停下来"


def check_subagent(m, folder):
    model = m.ScriptedModel(
        m.ask_tool("task", description="写大纲", prompt="把大纲写到 /workspace/outline.md"),
        m.ask_tool("write_file", path="/workspace/outline.md", content="大纲"),
        m.say("大纲已写好"),
        m.say("全部完成"),
    )
    end = m.create_mini_deer(model, folder).run("写大纲", "t1")
    assert tool_texts(end) == ["大纲已写好"], "主 agent 应该只看到子 agent 的结论"
    assert end["state"]["artifacts"] == ["/workspace/outline.md"], "子 agent 的产物应该交还给主 agent"


def check_memory(m, folder):
    model = m.ScriptedModel(m.say("好的"), m.say('{"facts": ["用户是老师"]}'), m.say("你好，老师"))
    app = m.create_mini_deer(model, folder)
    app.run("我是老师", "t1")
    app.close()
    app.run("你好", "t2")
    assert "用户是老师" in str(model.seen[-1]), "新对话应该带上记忆"
    assert "用户是老师" not in model.seen[-1][0]["content"], "记忆不要放进 system prompt"
    app.close()


def check_long(m, folder):
    def model(messages, tools):
        if not tools:
            return m.say("摘要：用户在逐条报数")
        sizes.append(sum(len(message.get("content") or "") for message in messages[1:]))
        return m.say("收到" * 50)

    sizes = []
    app = m.create_mini_deer(model, folder, summary_trigger=1500)
    for i in range(30):
        end = app.run(f"第 {i} 条" * 20)
    assert max(sizes) < 3000, f"对话再长，每次发给模型的内容也应该有上限，实际最长 {max(sizes)}"
    assert end["state"]["summary"], "应该生成摘要"


def check_web(m, folder):
    model = m.ScriptedModel(m.ask_tool("write_file", path="/workspace/a.md", content="甲"), m.say("写好了"))
    server = m.make_server(m.create_mini_deer(model, folder), 0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}"
    try:
        body = json.dumps({"message": "写文件"}).encode("utf-8")
        request = urllib.request.Request(f"{base}/api/threads/web/runs/stream", body, {"Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=20) as response:
            text = response.read().decode("utf-8")
        assert "写好了" in text and '"reason": "completed"' in text, f"SSE 内容不完整：{text[-300:]}"
        with urllib.request.urlopen(f"{base}/api/threads/web", timeout=20) as response:
            state = json.load(response)
        assert state["artifacts"] == ["/workspace/a.md"], "结束后应该能读到对话状态"
    finally:
        server.shutdown()
        server.server_close()


def check_demo(m, folder):
    app = m.create_mini_deer(m.demo_model, folder)
    end = app.run("你好", "t1")
    assert end["reason"] == "completed", "演示模型应该能完成一次运行"
    assert "/workspace/note.txt" in end["state"]["artifacts"], "演示模型应该把用户的话写进 /workspace/note.txt"
    app.close()  # 提取记忆时不提供工具，演示模型也要能回答


END_TO_END = [
    ("演示模型", check_demo),
    ("读写文件和任务清单", check_files),
    ("工具出错后继续", check_recover),
    ("按需读取 skill", check_skill),
    ("重启后接着聊", check_restart),
    ("中断后继续", check_interrupted),
    ("提问并等待回答", check_clarify),
    ("停下死循环", check_loop),
    ("子 agent", check_subagent),
    ("跨对话记忆", check_memory),
    ("超长对话", check_long),
    ("网页接口", check_web),
]


def lesson(name):
    """取出某一课 check.py 里的全部检查。"""
    spec = importlib.util.spec_from_file_location(f"check_{name}", HERE.parent / name / "check.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.CHECKS + getattr(module, "PROJECT_CHECKS", [])


MILESTONES = [
    ("工具和沙箱（llm.py、tools.py、sandbox.py）", "02_tools_sandbox"),
    ("状态（state.py）", "05_state"),
    ("循环和中间件（middleware.py、agent.py）", "03_middleware"),
    ("防护（guards.py）", "04_guards"),
    ("上下文（context.py）", "06_context"),
    ("Skills 和记忆（skills.py、memory.py）", "07_skills_memory"),
    ("子 agent（subagent.py）", "08_subagent"),
    ("服务和网页（server.py、index.html）", "09_gateway"),
    ("组装（factory.py）和完整流程", None),
]


def main():
    sys.stdout.reconfigure(errors="replace")
    args = sys.argv[1:]
    package = "minideer" if "answer" in args else "mydeer"
    only = [int(arg) for arg in args if arg.isdigit()]
    if any(not 1 <= number <= len(MILESTONES) for number in only):
        raise SystemExit(f"里程碑编号是 1 到 {len(MILESTONES)}")
    names = Names(package)

    results = []
    for number, (title, folder) in enumerate(MILESTONES, 1):
        if only and number not in only:
            continue
        print(f"\n== 里程碑 {number}：{title} ==")
        checks = lesson(folder) if folder else END_TO_END
        results.append((number, run_checks(checks, names), len(checks)))

    print(f"\n{package} 验收结果：")
    for number, passed, total in results:
        print(f"  里程碑 {number}  {passed}/{total}{'  完成' if passed == total else ''}")
    raise SystemExit(0 if all(passed == total for _, passed, total in results) else 1)


if __name__ == "__main__":
    main()
