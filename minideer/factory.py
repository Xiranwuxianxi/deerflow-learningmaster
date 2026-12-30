"""组装（第 10 课）：把所有零件拼成一个能用的 agent。"""
from pathlib import Path

from .agent import Agent
from .context import DynamicContextMiddleware, SummarizationMiddleware
from .guards import ClarificationMiddleware, DanglingToolCallMiddleware, LoopDetectionMiddleware, ask_clarification
from .memory import MemoryMiddleware, MemoryQueue, MemoryStore
from .middleware import ToolErrorMiddleware
from .sandbox import FILE_TOOLS, Sandbox
from .skills import load_skills, skills_prompt
from .state import Checkpointer, check_thread_id
from .subagent import SubagentLimitMiddleware, make_task_tool
from .tools import write_todos

SKILLS_DIR = Path(__file__).with_name("skills")
SYSTEM_PROMPT = """你是一个能独立完成任务的助手。
- 需要文件时使用工具，文件放在 /workspace。
- 三步以上的任务先用 write_todos 列清单，并随进度更新。
- 缺少关键信息时用 ask_clarification 提问，不要猜。
- 完成后直接说结论和文件路径，不确定的地方要说明。"""


class MiniDeer:
    """对外的入口：负责给每个对话准备自己的沙箱。"""

    def __init__(self, agent, data_dir, skills_dir, memory_queue):
        self.agent, self.data_dir, self.skills_dir, self.memory_queue = agent, Path(data_dir), skills_dir, memory_queue

    def sandbox(self, thread_id):
        return Sandbox(self.data_dir / "threads" / check_thread_id(thread_id) / "workspace", self.skills_dir)

    def stream(self, text, thread_id="default", cancel=None):
        return self.agent.stream(text, thread_id, self.sandbox(thread_id), cancel)

    def run(self, text, thread_id="default", cancel=None):
        return self.agent.run(text, thread_id, self.sandbox(thread_id), cancel)

    def close(self):
        """退出前调用，避免丢掉还没提取的记忆。"""
        self.memory_queue.flush()


def create_mini_deer(model, data_dir, skills_dir=SKILLS_DIR, summary_trigger=32000, memory_delay=30):
    data_dir = Path(data_dir)
    store = MemoryStore(data_dir / "memory.json")
    queue = MemoryQueue(store, model, memory_delay)

    def child_middlewares():
        return [
            ToolErrorMiddleware(),
            DanglingToolCallMiddleware(),
            LoopDetectionMiddleware(),
            SummarizationMiddleware(model, summary_trigger),
            DynamicContextMiddleware(),
        ]

    base_tools = [*FILE_TOOLS, write_todos, ask_clarification]
    tools = [*base_tools, make_task_tool(model, base_tools, child_middlewares)]

    # 顺序就是行为：
    # - ToolError 在最外层，里面任何一层出错都能接住。
    # - Dangling 先修好历史，后面的中间件再往里加内容。
    # - after_model 倒序执行：先处理提问，再限制子任务数量，最后才由 LoopDetection 计数。
    middlewares = [
        ToolErrorMiddleware(),
        DanglingToolCallMiddleware(),
        LoopDetectionMiddleware(),
        SummarizationMiddleware(model, summary_trigger),
        DynamicContextMiddleware(store),
        MemoryMiddleware(queue),
        SubagentLimitMiddleware(),
        ClarificationMiddleware(),
    ]
    prompt = "\n\n".join(filter(None, [SYSTEM_PROMPT, skills_prompt(load_skills(skills_dir))]))
    agent = Agent(model, tools, middlewares, prompt, max_turns=30, checkpointer=Checkpointer(data_dir / "checkpoints"))
    return MiniDeer(agent, data_dir, skills_dir, queue)
