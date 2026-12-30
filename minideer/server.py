"""服务层（第 9 课）：后台运行 agent，用 SSE 把进展实时推给网页。"""
import json
import os
import threading
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from .state import check_thread_id

PAGE = Path(__file__).with_name("index.html")
MAX_BODY = 1_000_000


def format_sse(event, data, event_id=None):
    """一个 SSE 事件：若干行"字段: 值"，最后用一个空行结束。"""
    lines = [f"event: {event}", f"data: {json.dumps(data, ensure_ascii=False)}"]
    if event_id is not None:
        lines.append(f"id: {event_id}")
    return "\n".join(lines) + "\n\n"


class StreamBridge:
    """生产者（agent 线程）和消费者（网页连接）之间的中转站。

    事件都留着，所以断线后可以带着上次的编号回来，从断开的地方继续。
    """

    def __init__(self):
        self.events = {}
        self.ended = set()
        self.condition = threading.Condition()

    def open(self, run_id):
        with self.condition:
            self.events[run_id] = []

    def publish(self, run_id, event, data):
        with self.condition:
            self.events[run_id].append((event, data))
            self.condition.notify_all()

    def finish(self, run_id):
        with self.condition:
            self.ended.add(run_id)
            self.condition.notify_all()

    def subscribe(self, run_id, after=0, heartbeat=15):
        """从第 after 个事件之后开始，逐个产出 (编号, 事件名, 数据)。空闲太久时产出 None 作为心跳。"""
        position = after
        while True:
            with self.condition:
                if position < len(self.events[run_id]):
                    event, data = self.events[run_id][position]
                    position += 1
                    item = (position, event, data)
                elif run_id in self.ended:
                    return
                elif self.condition.wait(timeout=heartbeat):
                    continue
                else:
                    item = None
            yield item  # 放在 with 外面：网络慢时不能一直占着锁


class ThreadBusy(Exception):
    pass


class RunManager:
    """保证同一个对话同一时间只有一次运行，并支持取消。"""

    def __init__(self, app, bridge):
        self.app, self.bridge = app, bridge
        self.busy = set()
        self.cancels = {}
        self.lock = threading.Lock()

    def start(self, thread_id, text):
        check_thread_id(thread_id)
        with self.lock:
            if thread_id in self.busy:
                raise ThreadBusy("这个对话正在运行，请等它结束或先取消")
            self.busy.add(thread_id)
            run_id = uuid.uuid4().hex
            self.cancels[run_id] = threading.Event()
        self.bridge.open(run_id)
        threading.Thread(target=self._work, args=(run_id, thread_id, text), daemon=True).start()
        return run_id

    def cancel(self, run_id):
        self.cancels[run_id].set()

    def _work(self, run_id, thread_id, text):
        final = ("error", {"message": "运行意外结束"})
        try:
            for event in self.app.stream(text, thread_id, self.cancels[run_id]):
                if event["type"] == "end":
                    final = ("end", {"reason": event["reason"]})
                else:
                    self.bridge.publish(run_id, event["type"], event.get("message") or event.get("changed"))
        except Exception as error:
            final = ("error", {"message": f"{type(error).__name__}: {error}"})
        # 先放开对话，再通知结束。反过来的话，用户立刻发下一句会碰到"正在运行"。
        with self.lock:
            self.busy.discard(thread_id)
        self.bridge.publish(run_id, *final)
        self.bridge.finish(run_id)


class Handler(BaseHTTPRequestHandler):
    """接口：
    GET  /                               网页
    GET  /api/threads/<id>               读取对话状态
    POST /api/threads/<id>/runs/stream   发消息，返回 SSE
    GET  /api/runs/<id>/stream?after=N   断线后继续接收
    POST /api/runs/<id>/cancel           取消
    """

    manager = None  # 由 make_server 填入

    def do_GET(self):
        url = urlparse(self.path)
        parts = url.path.strip("/").split("/")
        if not self._local():
            self._json(403, {"error": "只允许本机访问"})
        elif url.path == "/":
            self._send(200, "text/html; charset=utf-8", PAGE.read_bytes())
        elif len(parts) == 3 and parts[:2] == ["api", "threads"]:
            try:
                self._json(200, self.manager.app.agent.checkpointer.load(parts[2]))
            except ValueError as error:
                self._json(400, {"error": str(error)})
        elif len(parts) == 4 and parts[:2] == ["api", "runs"] and parts[3] == "stream" and parts[2] in self.manager.cancels:
            after = parse_qs(url.query).get("after", ["0"])[0]
            self._stream(parts[2], int(after) if after.isdigit() else 0)
        else:
            self._json(404, {"error": "没有这个地址"})

    def do_POST(self):
        parts = self.path.strip("/").split("/")
        size = self.headers.get("Content-Length", "0")
        if not size.isdigit() or int(size) > MAX_BODY:
            self._json(413, {"error": "内容太长"})
            return
        raw = self.rfile.read(int(size))  # 先读完再判断，否则拒绝时连接会被直接断开，对方看不到原因
        # 要求 JSON 类型：防止其他网站用普通表单向本机发送请求。
        if not self._local() or self.headers.get("Content-Type", "").split(";")[0] != "application/json":
            self._json(403, {"error": "只接受本机的 JSON 请求"})
        elif len(parts) == 4 and parts[:2] == ["api", "runs"] and parts[3] == "cancel" and parts[2] in self.manager.cancels:
            self.manager.cancel(parts[2])
            self._json(200, {"ok": True})
        elif len(parts) == 5 and parts[:2] == ["api", "threads"] and parts[3:] == ["runs", "stream"]:
            try:
                text = json.loads(raw)["message"]
                if not isinstance(text, str) or not text.strip():
                    raise ValueError("message 不能为空")
                run_id = self.manager.start(parts[2], text)
            except ThreadBusy as error:
                self._json(409, {"error": str(error)})
            except (ValueError, KeyError, TypeError) as error:
                self._json(400, {"error": f"请求格式不对：{error}"})
            else:
                self._stream(run_id)
        else:
            self._json(404, {"error": "没有这个地址"})

    def _local(self):
        return self.headers.get("Host", "").rsplit(":", 1)[0] in ("127.0.0.1", "localhost")

    def _stream(self, run_id, after=0):
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Run-Id", run_id)
        self.end_headers()
        try:
            for item in self.manager.bridge.subscribe(run_id, after):
                # 冒号开头的行是注释，浏览器会忽略，用来保持连接。
                frame = ": heartbeat\n\n" if item is None else format_sse(item[1], item[2], item[0])
                self.wfile.write(frame.encode("utf-8"))
                self.wfile.flush()
        except (BrokenPipeError, ConnectionError):
            pass  # 网页关掉了。agent 在自己的线程里继续跑，结果会存盘

    def _json(self, status, data):
        self._send(status, "application/json; charset=utf-8", json.dumps(data, ensure_ascii=False).encode("utf-8"))

    def _send(self, status, content_type, body):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


class Server(ThreadingHTTPServer):
    # 默认值在 Windows 上会让两个程序同时占用一个端口，请求不知道进了谁那里。关掉后会直接报错。
    allow_reuse_address = os.name != "nt"


def make_server(app, port=8000):
    handler = type("BoundHandler", (Handler,), {"manager": RunManager(app, StreamBridge())})
    return Server(("127.0.0.1", port), handler)
