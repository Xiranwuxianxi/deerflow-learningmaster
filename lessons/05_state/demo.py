"""演示：并行工具怎样合并结果，以及程序崩溃后怎样接着跑。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import tempfile

from minideer.agent import Agent
from minideer.llm import ScriptedModel, ask_tool, ask_tools, say
from minideer.sandbox import Sandbox, write_file
from minideer.state import Checkpointer, apply_update, new_state

print("一、两个工具各写了一个文件：")
updates = [{"artifacts": ["/workspace/a.md"]}, {"artifacts": ["/workspace/b.md"]}]
plain, state = {}, new_state()
for update in updates:
    plain.update(update)
    state = apply_update(state, update)
print("  普通 dict.update：", plain["artifacts"], "丢了一个")
print("  按 reducer 合并：", state["artifacts"])

print("\n二、写完文件后，程序崩溃：")


def crashing_model(messages, tools):
    if messages[-1]["role"] == "tool":
        raise RuntimeError("断电了")
    return ask_tools(ask_tool("write_file", "a", path="a.md", content="甲"), ask_tool("write_file", "b", path="b.md", content="乙"))


with tempfile.TemporaryDirectory() as folder:
    box = Sandbox(Path(folder) / "workspace")
    saved = Path(folder) / "checkpoints"
    try:
        Agent(crashing_model, [write_file], checkpointer=Checkpointer(saved)).run("写两个文件", "t1", box)
    except RuntimeError as error:
        print("  崩溃：", error)
    print("  磁盘上的存档：", [path.name for path in saved.iterdir()])

    print("\n三、重新创建一个 Agent，用同一个 thread_id 接着聊：")
    model = ScriptedModel(say("a.md 和 b.md 已经写好了，不用重写。"))
    end = Agent(model, [write_file], checkpointer=Checkpointer(saved)).run("继续", "t1", box)
    print("  模型看到的历史：", [message["role"] for message in model.seen[0]])
    print("  产物清单：", end["state"]["artifacts"])
