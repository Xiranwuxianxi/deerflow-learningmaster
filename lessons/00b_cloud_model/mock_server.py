"""本机的模拟服务：地址不同，但请求和回复的格式与云端的模型服务一样。

没有 API Key 时，用它完成本课的全部练习。它不是真正的模型，只按固定规则回复。
这个文件不属于要学的内容，学完第 9 课后可以回来读。
"""
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

KEY = "test-key"
MODEL = "mock-model"
BUSY_MODEL = "busy-model"   # 前两次请求返回 429，用来练习重试


def make_reply(messages, tools):
    """按固定规则生成一条 assistant 消息。"""
    last = messages[-1]
    text = last.get("content") or ""
    if last["role"] == "tool":
        return {"role": "assistant", "content": f"查询结果是：{text}。"}
    if tools and "天气" in text:
        name = tools[0]["function"]["name"]
        call = {"id": "call_1", "type": "function", "function": {"name": name, "arguments": '{"city": "上海"}'}}
        return {"role": "assistant", "content": None, "tool_calls": [call]}
    if "我叫什么" in text:
        told = [m["content"] for m in messages[:-1] if m["role"] == "user" and "我叫" in m["content"]]
        answer = f"你叫{told[-1].split('我叫')[1].strip('。')}。" if told else "你还没有告诉我你的名字。"
        return {"role": "assistant", "content": answer}
    return {"role": "assistant", "content": f"收到：{text}"}


class Handler(BaseHTTPRequestHandler):
    busy_count = 0

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.headers.get("Authorization") != f"Bearer {KEY}":
            return self.fail(401, "invalid_api_key", "Invalid API-key provided.")
        if body.get("model") == BUSY_MODEL:
            Handler.busy_count += 1
            if Handler.busy_count % 3:
                return self.fail(429, "rate_limit_exceeded", "Rate limit reached for requests.")
        elif body.get("model") != MODEL:
            return self.fail(404, "model_not_found", f"The model `{body.get('model')}` does not exist.")
        if not body.get("messages"):
            return self.fail(400, "invalid_request_error", "messages is required.")

        message = make_reply(body["messages"], body.get("tools"))
        if body.get("stream"):
            return self.stream(message["content"] or "")
        used = len(json.dumps(body["messages"], ensure_ascii=False))
        written = len(json.dumps(message, ensure_ascii=False))
        self.send(200, {
            "id": "chatcmpl-mock",
            "object": "chat.completion",
            "model": body["model"],
            "choices": [{"index": 0, "message": message, "finish_reason": "tool_calls" if message.get("tool_calls") else "stop"}],
            "usage": {"prompt_tokens": used, "completion_tokens": written, "total_tokens": used + written},
        })

    def stream(self, text):
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.end_headers()
        for i in range(0, len(text), 2):
            chunk = {"choices": [{"index": 0, "delta": {"content": text[i:i + 2]}, "finish_reason": None}]}
            self.wfile.write(f"data: {json.dumps(chunk, ensure_ascii=False)}\n\n".encode("utf-8"))
        self.wfile.write(b"data: [DONE]\n\n")

    def fail(self, status, code, message):
        self.send(status, {"error": {"message": message, "type": "invalid_request_error", "code": code}})

    def send(self, status, data):
        raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def log_message(self, *args):
        pass


def start():
    """在后台启动，返回地址。程序结束时，它也随之结束。"""
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{server.server_port}/v1"
