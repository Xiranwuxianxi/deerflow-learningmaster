"""模型层（第 1 课）。所有模型形状相同：model(messages, tools) -> 一条 assistant 消息。"""
import copy
import json
import os
import urllib.error
import urllib.request

DASHSCOPE_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1"


def to_api(message):
    """我们给消息加了 id 等内部字段，发给接口前只保留它认识的。"""
    clean = {"role": message["role"], "content": message.get("content")}
    return {**clean, **{key: message[key] for key in ("tool_calls", "tool_call_id") if message.get(key)}}


def user(text):
    return {"role": "user", "content": text}


def say(text):
    return {"role": "assistant", "content": text}


def ask_tool(name, call_id="call_1", /, **args):
    """拼出一条"我想调用某个工具"的消息。/ 前面的参数只按位置传，所以工具参数也可以叫 name。"""
    function = {"name": name, "arguments": json.dumps(args, ensure_ascii=False)}
    return {"role": "assistant", "content": None, "tool_calls": [{"id": call_id, "type": "function", "function": function}]}


def ask_tools(*replies):
    """把多条单工具请求合并成一条，模拟模型一次请求多个工具。"""
    return {"role": "assistant", "content": None, "tool_calls": [call for reply in replies for call in reply["tool_calls"]]}


class ScriptedModel:
    """模拟模型：按顺序返回预先写好的回复，用完后重复最后一条。seen 记录每次收到的消息。"""

    def __init__(self, *replies):
        self.replies = replies
        self.seen = []

    def __call__(self, messages, tools):
        reply = self.replies[min(len(self.seen), len(self.replies) - 1)]
        self.seen.append(copy.deepcopy(messages))
        return copy.deepcopy(reply)


def demo_model(messages, tools):
    """离线演示用：把用户的话写进文件，再回答。没有工具时，是记忆或摘要在调用它。"""
    if not tools:
        return say('{"facts": []}')
    if messages[-1]["role"] == "tool":
        return say("演示模式：你的话已写入 /workspace/note.txt。加 --real 可以换成真实模型。")
    return ask_tool("write_file", f"call_{len(messages)}", path="/workspace/note.txt", content=messages[-1]["content"])


def real_model(messages, tools):
    """调用任意 OpenAI 兼容接口。

    默认：阿里云百炼，读取环境变量 DASHSCOPE_API_KEY。可以用 LLM_MODEL 换模型。
    换别家：同时设置 LLM_BASE_URL、LLM_API_KEY、LLM_MODEL。
    怎样得到 API Key，看准备课 2（lessons/00b_cloud_model）。
    """
    extra = {}
    base_url = os.environ.get("LLM_BASE_URL")
    if base_url:
        key, model = os.environ.get("LLM_API_KEY"), os.environ.get("LLM_MODEL")
    else:
        base_url = DASHSCOPE_URL
        key, model = os.environ.get("DASHSCOPE_API_KEY"), os.environ.get("LLM_MODEL", "qwen3.8-flash")
        extra = {"enable_thinking": False}  # 百炼的参数：不先思考，回复更快，费用更低
    if not key or not model:
        raise RuntimeError("缺少 API Key 或模型名，请看 llm.py 里 real_model 的说明。")

    body = {"model": model, "messages": [to_api(message) for message in messages], **extra}
    if tools:
        body["tools"] = tools
    request = urllib.request.Request(
        base_url.rstrip("/") + "/chat/completions",
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"},
    )
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            return json.load(response)["choices"][0]["message"]
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", "replace")[:500]
        raise RuntimeError(f"模型接口返回 {error.code}：{detail}")
