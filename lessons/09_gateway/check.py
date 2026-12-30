import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import json
import threading
import time
import urllib.error
import urllib.request
from types import SimpleNamespace

from coursekit import main


def check_format(m, folder):
    assert m.format_sse("end", {"a": 1}, 3) == 'event: end\ndata: {"a": 1}\nid: 3\n\n', "格式不对"
    assert "id:" not in m.format_sse("end", {}), "没有 event_id 时不要写 id 行"


def check_newline(m, folder):
    text = m.format_sse("message", {"text": "第一行\n第二行"})
    assert "第一行" in text, "中文不应该被转义，提示：ensure_ascii=False"
    assert text.count("\n") == 3, "数据里的换行要由 JSON 转义，不能真的换行"


def filled(m):
    bridge = m.StreamBridge()
    bridge.open("r")
    for i in range(1, 4):
        bridge.publish("r", "message", i)
    bridge.finish("r")
    return bridge


def check_replay(m, folder):
    assert list(filled(m).subscribe("r")) == [(1, "message", 1), (2, "message", 2), (3, "message", 3)], "应该按顺序给出全部事件，然后结束"


def check_resume(m, folder):
    assert list(filled(m).subscribe("r", after=2)) == [(3, "message", 3)], "after=2 时应该从第 3 个开始"
    assert list(filled(m).subscribe("r", after=3)) == [], "全部收到过时应该直接结束"


def check_live(m, folder):
    bridge, got, errors = m.StreamBridge(), [], []
    bridge.open("r")

    def read():
        try:
            got.extend(bridge.subscribe("r"))
        except Exception as error:
            errors.append(error)

    reader = threading.Thread(target=read, daemon=True)
    reader.start()
    for i in range(3):
        time.sleep(0.05)
        bridge.publish("r", "message", i)
    bridge.finish("r")
    reader.join(5)
    if errors:
        raise errors[0]
    assert not reader.is_alive(), "运行结束后，订阅也应该结束"
    assert [data for _, _, data in got] == [0, 1, 2], f"先订阅、后产生的事件也要收到，实际 {got}"


def check_heartbeat(m, folder):
    bridge = m.StreamBridge()
    bridge.open("r")
    assert next(bridge.subscribe("r", heartbeat=0.05)) is None, "空闲太久时应该给出 None"


def check_lock(m, folder):
    bridge = m.StreamBridge()
    bridge.open("r")
    bridge.publish("r", "message", 1)
    reader = bridge.subscribe("r")
    next(reader)  # 停在 yield 上，相当于网页接收得很慢
    writer = threading.Thread(target=bridge.publish, args=("r", "message", 2), daemon=True)
    writer.start()
    writer.join(2)
    assert not writer.is_alive(), "yield 时还占着锁，接收很慢的网页会让 agent 停下来等待"


class FakeApp:
    """代替真正的 agent，方便单独检查服务层。"""

    def __init__(self, fail=False):
        self.gate = threading.Event()
        self.fail = fail
        self.agent = SimpleNamespace(checkpointer=SimpleNamespace(load=lambda thread_id: {"messages": []}))

    def stream(self, text, thread_id="default", cancel=None):
        yield {"type": "message", "message": {"role": "user", "content": text}}
        if self.fail:
            raise RuntimeError("模型接口出错")
        while not self.gate.wait(0.02):
            if cancel.is_set():
                yield {"type": "end", "reason": "cancelled", "state": {}}
                return
        yield {"type": "end", "reason": "completed", "state": {}}


def check_busy(m, folder):
    app = FakeApp()
    bridge = m.StreamBridge()
    manager = m.RunManager(app, bridge)
    run_id = manager.start("t1", "一")
    try:
        manager.start("t1", "二")
        raise AssertionError("同一个对话正在运行时，应该拒绝第二次")
    except m.ThreadBusy:
        pass
    manager.start("t2", "别的对话不受影响")
    app.gate.set()
    assert list(bridge.subscribe(run_id))[-1][1:] == ("end", {"reason": "completed"}), "最后应该有 end 事件"
    manager.start("t1", "三")


def check_run_cancel(m, folder):
    bridge = m.StreamBridge()
    manager = m.RunManager(FakeApp(), bridge)
    run_id = manager.start("t1", "一")
    manager.cancel(run_id)
    assert list(bridge.subscribe(run_id))[-1][1:] == ("end", {"reason": "cancelled"}), "取消后应该收到 cancelled"


def check_run_error(m, folder):
    bridge = m.StreamBridge()
    manager = m.RunManager(FakeApp(fail=True), bridge)
    last = list(bridge.subscribe(manager.start("t1", "一")))[-1]
    assert last[1] == "error" and "模型接口出错" in last[2]["message"], "出错时网页应该收到 error 事件，而不是一直等待"
    manager.start("t1", "出错之后还能继续使用")


def call(url, data=None, **headers):
    body = None if data is None else json.dumps(data).encode("utf-8")
    headers = {"Content-Type": "application/json", **{key.replace("_", "-"): value for key, value in headers.items()}}
    try:
        with urllib.request.urlopen(urllib.request.Request(url, body, headers), timeout=10) as response:
            return response.status, response.headers, response.read().decode("utf-8")
    except urllib.error.HTTPError as error:
        return error.code, error.headers, error.read().decode("utf-8")


def check_http(m, folder):
    app = FakeApp()
    app.gate.set()
    server = m.make_server(app, 0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}"
    try:
        status, headers, text = call(f"{base}/api/threads/t1/runs/stream", {"message": "你好"})
        assert status == 200 and headers["Content-Type"].startswith("text/event-stream"), "应该返回 SSE"
        assert text.startswith("event: message\n") and "event: end\n" in text, f"事件不完整：{text}"
        again = call(f"{base}/api/runs/{headers['X-Run-Id']}/stream?after=1")[2]
        assert "event: message" not in again and "event: end" in again, "重连后应该从断开的地方继续"
        assert call(f"{base}/")[0] == 200, "首页应该能打开"
        assert call(f"{base}/api/threads/t1")[0] == 200, "应该能读取对话状态"
        assert call(f"{base}/api/nothing")[0] == 404, "没有的地址应该返回 404"
        assert call(f"{base}/api/threads/t1/runs/stream", {"message": " "})[0] == 400, "空消息应该返回 400"
        assert call(f"{base}/api/threads/a.b/runs/stream", {"message": "x"})[0] == 400, "危险的 thread_id 应该返回 400"
        assert call(f"{base}/api/threads/t1/runs/stream", {"message": "x"}, Content_Type="text/plain")[0] == 403, "不是 JSON 的请求应该拒绝"
        assert call(f"{base}/api/threads/t1/runs/stream", {"message": "x"}, Host="evil.example")[0] == 403, "Host 不是本机时应该拒绝"
        app.gate.clear()  # 之后的运行会一直等待，直到被取消
        request = urllib.request.Request(f"{base}/api/threads/t9/runs/stream", b'{"message": "x"}', {"Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=10) as running:
            assert call(f"{base}/api/threads/t9/runs/stream", {"message": "x"})[0] == 409, "对话正在运行时应该返回 409"
            assert call(f"{base}/api/runs/{running.headers['X-Run-Id']}/cancel", {})[0] == 200, "应该能取消运行"
            assert "cancelled" in running.read().decode("utf-8"), "取消后，正在接收的网页应该收到 cancelled"
    finally:
        server.shutdown()
        server.server_close()


CHECKS = [
    ("SSE 格式", check_format),
    ("数据里有换行和中文", check_newline),
    ("读取全部事件", check_replay),
    ("断线续传", check_resume),
    ("实时接收", check_live),
    ("心跳", check_heartbeat),
    ("yield 时不占锁", check_lock),
]
PROJECT_CHECKS = [
    ("同一对话不能同时运行", check_busy),
    ("取消运行", check_run_cancel),
    ("出错时通知网页", check_run_error),
    ("HTTP 接口", check_http),
]

if __name__ == "__main__":
    main(CHECKS)
