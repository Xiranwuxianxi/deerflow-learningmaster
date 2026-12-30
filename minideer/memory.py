"""长期记忆（第 7 课）：对话结束后提取事实，下次对话开始时带上。"""
import json
import sys
import threading
from pathlib import Path

from .llm import user
from .middleware import Middleware

MEMORY_PROMPT = (
    "从对话中提取值得长期记住的用户信息：身份、偏好、长期目标。"
    "不要记一次性的任务、猜测，也不要记密码和密钥。"
    '只输出 JSON，例如 {"facts": ["用户偏好简短的回答"]}，没有就输出 {"facts": []}。'
)


def parse_facts(text):
    """模型常在 JSON 前后加解释或代码块，所以只取第一个 { 到最后一个 }。"""
    try:
        data = json.loads(text[text.index("{"): text.rindex("}") + 1])
    except (ValueError, AttributeError, TypeError):
        return []
    facts = data.get("facts")
    return [fact.strip() for fact in facts if isinstance(fact, str) and fact.strip()] if isinstance(facts, list) else []


class MemoryStore:
    def __init__(self, path, limit=50):
        self.path, self.limit = Path(path), limit

    def load(self):
        return json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() else []

    def add(self, facts):
        merged = list(dict.fromkeys(self.load() + facts))[-self.limit:]
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(merged, ensure_ascii=False, indent=2), encoding="utf-8")


class MemoryQueue:
    """防抖：用户连续说话时先等一等，安静 delay 秒后再提取一次，节省调用。"""

    def __init__(self, store, model, delay=30):
        self.store, self.model, self.delay = store, model, delay
        self.pending = {}
        self.timer = None
        self.lock = threading.Lock()
        self.work = threading.Lock()  # 同一时间只有一个线程在提取

    def add(self, thread_id, messages):
        with self.lock:
            self.pending[thread_id] = messages  # 同一对话只保留最新的
            if self.timer:
                self.timer.cancel()
            self.timer = threading.Timer(self.delay, self.flush)
            self.timer.daemon = True
            self.timer.start()

    def flush(self):
        """立即处理所有等待中的对话。程序退出前也要调用。"""
        with self.work:
            with self.lock:
                batch, self.pending = self.pending, {}
            for messages in batch.values():
                text = "\n".join(f"{m['role']}: {m['content']}" for m in messages)
                try:
                    reply = self.model([{"role": "system", "content": MEMORY_PROMPT}, user(text)], [])
                except Exception as error:
                    print(f"[记忆提取失败] {error}", file=sys.stderr)
                    continue
                facts = parse_facts(reply["content"])
                if facts:
                    self.store.add(facts)


class MemoryMiddleware(Middleware):
    def __init__(self, queue):
        self.queue = queue

    def after_agent(self, ctx):
        # 只看用户和模型说的话。工具结果来自外部，可能夹带恶意内容，不能进记忆。
        talk = [m for m in ctx.state["messages"] if m["role"] in ("user", "assistant") and m.get("content")]
        self.queue.add(ctx.thread_id, talk)
