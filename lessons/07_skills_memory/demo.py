"""演示：模型按需读取 skill，以及跨对话的记忆。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import tempfile

from minideer.factory import SKILLS_DIR, create_mini_deer
from minideer.llm import ScriptedModel, ask_tool, say
from minideer.skills import load_skills, skills_prompt

catalog = skills_prompt(load_skills(SKILLS_DIR))
full = sum(len(path.read_text(encoding="utf-8")) for path in SKILLS_DIR.glob("*/SKILL.md"))
print(f"一、提示词里只有目录（{len(catalog)} 个字符，全文 {full} 个字符）：\n{catalog}\n")

with tempfile.TemporaryDirectory() as folder:
    model = ScriptedModel(
        ask_tool("read_file", path="/skills/weekly-report/SKILL.md"),
        say("我会按周报的步骤来写。"),
        # 对话结束后，记忆模块会再调用一次模型：
        say('好的，提取结果：```json\n{"facts": ["用户每周五写周报", "用户偏好简短的回答"]}\n```'),
        say("好的，我会写得简短。"),
    )
    app = create_mini_deer(model, folder)
    print("二、任务匹配时，模型自己去读全文：")
    for event in app.stream("我每周五写周报，回答请简短。先帮我准备一下", "monday"):
        if event["type"] == "message":
            message = event["message"]
            calls = [call["function"]["arguments"] for call in message.get("tool_calls") or []]
            print(f"  {message['role']:<9} {(message.get('content') or str(calls))[:50]!r}")

    app.close()  # 不等 30 秒，立即提取记忆
    print("\n三、保存的记忆：", (Path(folder) / "memory.json").read_text(encoding="utf-8"))
    app.run("帮我写封邮件", "tuesday")
    print("\n四、换一个新对话，模型看到的提醒：\n" + model.seen[-1][1]["content"])
    app.close()
