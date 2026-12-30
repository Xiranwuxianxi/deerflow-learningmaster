import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import json
import os
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from types import SimpleNamespace

from coursekit import main


def make_sample(m):
    def search(ctx, query: str, limit: int = 5, tags: list = None):
        """搜索资料。

        query: 关键词
        limit: 最多几条
        """
        return f"{ctx}:{query}:{limit}"

    return m.tool(search)


def check_basic(m, folder):
    sample = make_sample(m)
    assert sample.name == "search" and sample.description == "搜索资料。", "工具名或描述不对"


def check_params(m, folder):
    properties = make_sample(m).parameters["properties"]
    assert "ctx" not in properties, "ctx 不应该让模型看到"
    assert properties["query"] == {"type": "string", "description": "关键词"}, f"query 的说明不对：{properties['query']}"
    assert properties["limit"]["type"] == "integer", "limit 应该是 integer"
    assert properties["tags"]["type"] == "array", "tags 应该是 array"


def check_required(m, folder):
    required = make_sample(m).parameters["required"]
    assert required == ["query"], f"只有 query 没有默认值，实际是 {required}"


def check_invoke(m, folder):
    assert make_sample(m).invoke({"query": "鹿"}, ctx="C") == "C:鹿:5", "执行结果不对"


def mounts(folder):
    (folder / "work").mkdir()
    (folder / "work-secret").mkdir()
    (folder / "skills").mkdir()
    return {"/workspace": (folder / "work", True), "/skills": (folder / "skills", False)}


def check_normal(m, folder):
    table = mounts(folder)
    expected = (folder / "work" / "a.txt").resolve()
    assert m.resolve_path(table, "/workspace/a.txt") == expected, "正常路径算错了"
    assert m.resolve_path(table, "a.txt") == expected, "相对路径应该算在 /workspace 下"
    assert m.resolve_path(table, "/workspace") == (folder / "work").resolve(), "应该允许访问根文件夹本身"


def check_escape(m, folder):
    table = mounts(folder)
    for path in ["/workspace/../x.txt", "../x.txt", "/workspace/../work-secret/x.txt", "/etc/passwd", "/workspace-other/a", "/workspace/C:/Windows/win.ini"]:
        try:
            real = m.resolve_path(table, path)
        except PermissionError:
            continue
        # 最后一个路径在 Windows 上会越界；在 Mac 和 Linux 上只是个怪文件名
        assert (folder / "work").resolve() in real.parents and ".." not in path, f"没有拦住 {path}"


def check_readonly(m, folder):
    table = mounts(folder)
    m.resolve_path(table, "/skills/a.md")
    try:
        m.resolve_path(table, "/skills/a.md", write=True)
    except PermissionError:
        return
    raise AssertionError("/skills 是只读的，写入应该被拦住")


def check_file_tools(m, folder):
    tools = {t.name: t for t in m.FILE_TOOLS}
    ctx = SimpleNamespace(sandbox=m.Sandbox(folder / "work"))
    command = tools["write_file"].invoke({"path": "/workspace/sub/a.txt", "content": "一二二"}, ctx)
    assert command.update == {"artifacts": ["/workspace/sub/a.txt"]}, "写文件后应该登记产物"
    tools["str_replace"].invoke({"path": "/workspace/sub/a.txt", "old": "一", "new": "零"}, ctx)
    assert tools["read_file"].invoke({"path": "/workspace/sub/a.txt"}, ctx) == "零二二", "替换结果不对"
    assert "sub" in tools["ls"].invoke({}, ctx), "ls 默认应该列出 /workspace"
    try:
        tools["str_replace"].invoke({"path": "/workspace/sub/a.txt", "old": "二", "new": "三"}, ctx)
    except ValueError:
        return
    raise AssertionError("原文出现多次时，str_replace 应该报错，不能随便改")


def check_real_model(m, folder):
    """在本机起一个假接口，不访问外网，也不消耗额度。"""
    received = {}

    class Fake(BaseHTTPRequestHandler):
        def do_POST(self):
            body = self.rfile.read(int(self.headers["Content-Length"]))
            received.update(path=self.path, key=self.headers["Authorization"], body=json.loads(body))
            reply = json.dumps({"choices": [{"message": {"role": "assistant", "content": "收到"}}]}).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Length", str(len(reply)))
            self.end_headers()
            self.wfile.write(reply)

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Fake)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    before = dict(os.environ)
    os.environ.update(LLM_BASE_URL=f"http://127.0.0.1:{server.server_port}/v1", LLM_API_KEY="test", LLM_MODEL="fake")
    try:
        history = [{**m.user("问"), "id": "1"}, {**m.say("停"), "id": "2", "tool_calls": None}]
        assert m.real_model(history, [])["content"] == "收到", "应该返回接口给的消息"
    finally:
        os.environ.clear()
        os.environ.update(before)
        server.shutdown()
        server.server_close()
    assert received["path"] == "/v1/chat/completions" and received["key"] == "Bearer test", "地址或密钥的格式不对"
    assert received["body"]["messages"] == [m.user("问"), m.say("停")], f"内部字段不要发给接口：{received['body']['messages']}"
    assert "tools" not in received["body"], "没有工具时不要发送 tools"


CHECKS = [
    ("工具名和描述", check_basic),
    ("参数说明", check_params),
    ("必填参数", check_required),
    ("执行工具", check_invoke),
    ("正常路径", check_normal),
    ("拦住越界路径", check_escape),
    ("拦住只读写入", check_readonly),
]
PROJECT_CHECKS = [
    ("文件工具", check_file_tools),
    ("真实模型的请求格式", check_real_model),
]

if __name__ == "__main__":
    main(CHECKS)
