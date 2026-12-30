"""调用云端的模型。

python cloud.py                   使用本机的模拟服务，不联网，不花钱
python cloud.py --real            使用云端的模型，会消耗你自己的额度
python cloud.py --real "你的问题"   自己写问题
"""
import json
import os
import sys
import time
import urllib.error
import urllib.request

import mock_server

DASHSCOPE_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1"
RETRY_CODES = (429, 500, 503)   # 请求太多、服务出错、服务太忙：等一会儿再试，可能就成功了


class CloudError(Exception):
    """调用失败。文字里说明原因。"""


def load_settings(real):
    """返回调用需要的信息：地址、API Key、模型名、额外参数。"""
    extra = {}
    if not real:
        return mock_server.start(), mock_server.KEY, mock_server.MODEL, extra
    base_url = os.environ.get("LLM_BASE_URL")
    if base_url:                                   # 用其他厂商：三项都从环境变量读取
        key, model = os.environ.get("LLM_API_KEY"), os.environ.get("LLM_MODEL")
    else:                                          # 默认用阿里云百炼
        base_url = DASHSCOPE_URL
        key, model = os.environ.get("DASHSCOPE_API_KEY"), os.environ.get("LLM_MODEL", "qwen3.8-flash")
        extra = {"enable_thinking": False}  # 百炼的参数：不先思考，回复更快，费用更低
    if not key or not model:
        raise CloudError("没有找到 API Key 或模型名。请先按讲义第 3 节设置环境变量，再打开一个新的终端。")
    return base_url, key, model, extra


def post(url, key, body, retries=2, wait=1):
    """发送请求，返回字典形式的回复。遇到可以重试的错误时，等待后重试。"""
    request = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"},
    )
    for attempt in range(retries + 1):
        try:
            with urllib.request.urlopen(request, timeout=120) as response:
                return json.load(response)
        except urllib.error.HTTPError as error:    # 服务器收到了请求，但返回错误
            detail = error.read().decode("utf-8", "replace")[:300]
            if error.code not in RETRY_CODES or attempt == retries:
                raise CloudError(f"接口返回 {error.code}：{detail}")
        except urllib.error.URLError as error:     # 没有连上服务器
            raise CloudError(f"连接失败，请检查网络和地址：{error.reason}")
        time.sleep(wait * 2 ** attempt)            # 第 1 次等 1 秒，第 2 次等 2 秒


def chat(settings, messages, tools=None):
    """调用一次模型，返回 (回复消息, 用量)。"""
    base_url, key, model, extra = settings
    body = {"model": model, "messages": messages, **extra}
    if tools:
        body["tools"] = tools
    data = post(base_url.rstrip("/") + "/chat/completions", key, body)
    return data["choices"][0]["message"], data["usage"]


def main():
    sys.stdout.reconfigure(errors="replace")
    real = "--real" in sys.argv
    words = [arg for arg in sys.argv[1:] if arg != "--real"]
    question = words[0] if words else "用一句话介绍你自己。"

    settings = load_settings(real)
    print(f"[地址] {settings[0]}")                 # 只显示地址和模型名，不要显示 API Key
    print(f"[模型] {settings[2]}\n")
    reply, usage = chat(settings, [{"role": "user", "content": question}])
    print(f"[用户] {question}")
    print(f"[模型] {reply['content']}\n")
    print(f"[用量] 输入 {usage['prompt_tokens']}，输出 {usage['completion_tokens']}，单位是 token")


if __name__ == "__main__":
    try:
        main()
    except CloudError as error:
        raise SystemExit(f"[失败] {error}")
