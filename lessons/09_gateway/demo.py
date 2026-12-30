"""演示：启动服务，看 SSE 原文，然后故意断线再接上。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import json
import tempfile
import threading
import urllib.request

from minideer.factory import create_mini_deer
from minideer.llm import demo_model
from minideer.server import make_server

with tempfile.TemporaryDirectory() as folder:
    app = create_mini_deer(demo_model, folder)
    server = make_server(app, 0)  # 0 表示让系统选一个空闲端口
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}"

    print("一、发送一条消息，读两个事件后断开：")
    body = json.dumps({"message": "你好"}).encode("utf-8")
    request = urllib.request.Request(f"{base}/api/threads/demo/runs/stream", body, {"Content-Type": "application/json"})
    with urllib.request.urlopen(request) as response:
        run_id = response.headers["X-Run-Id"]
        for _ in range(8):  # 每个事件 4 行：event、data、id、空行
            print("  " + response.readline().decode("utf-8").rstrip()[:90])
    print("  （断开）")

    print("\n二、告诉服务器已经收到第 2 个事件，从第 3 个继续：")
    with urllib.request.urlopen(f"{base}/api/runs/{run_id}/stream?after=2") as response:
        for line in response:
            text = line.decode("utf-8").rstrip()
            if text.startswith(("event:", "id:")):
                print("  " + text)

    server.shutdown()
    server.server_close()
    app.close()
