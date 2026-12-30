"""准备课 2 参考答案。先自己写，写完再看。"""
import json
import time


class ApiError(Exception):
    """模拟接口返回的错误，code 是状态码。"""

    def __init__(self, code):
        super().__init__(f"接口返回 {code}")
        self.code = code


def build_request(model, messages, key, tools=None):
    headers = {"Content-Type": "application/json", "Authorization": f"Bearer {key}"}
    body = {"model": model, "messages": messages}
    if tools:
        body["tools"] = tools
    return headers, body


def read_reply(data):
    return data["choices"][0]["message"]["content"], data["usage"]["total_tokens"]


def talk(messages, text, send):
    messages.append({"role": "user", "content": text})
    reply = send(messages)
    messages.append(reply)
    return reply["content"]


def cost(usage, price_in, price_out):
    return (usage["prompt_tokens"] * price_in + usage["completion_tokens"] * price_out) / 1_000_000


def with_retry(call, retries=2, wait=0.01):
    for attempt in range(retries + 1):
        try:
            return call()
        except ApiError as error:
            if error.code not in (429, 500, 503) or attempt == retries:
                raise
        time.sleep(wait * 2 ** attempt)


def join_stream(lines):
    pieces = []
    for line in lines:
        if not line.startswith("data: ") or line == "data: [DONE]":
            continue
        choices = json.loads(line[6:])["choices"]
        if choices:
            pieces.append(choices[0]["delta"].get("content") or "")
    return "".join(pieces)
