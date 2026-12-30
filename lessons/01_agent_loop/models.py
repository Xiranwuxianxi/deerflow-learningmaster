"""三个可以互换的"模型"。

它们的形状完全一样：输入 messages 和工具说明，返回一条 assistant 消息。
所以 agent 循环不需要区分真实模型和模拟模型。
"""
import json
import os
import urllib.error
import urllib.request

DASHSCOPE_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1"


def ask_tool(call_id, name, **args):
    """拼出一条"我想调用某个工具"的消息，格式和 OpenAI 兼容接口一致。"""
    return {
        "role": "assistant",
        "content": None,
        "tool_calls": [
            {
                "id": call_id,
                "type": "function",
                # arguments 是 JSON 字符串，不是字典，所以循环里要 json.loads。
                "function": {"name": name, "arguments": json.dumps(args, ensure_ascii=False)},
            }
        ],
    }


def script_model(messages, tools):
    """用固定规则模拟模型的回复，方便离线观察循环。"""
    results = [m["content"] for m in messages if m["role"] == "tool"]

    if len(results) == 0:
        return ask_tool("call_1", "read_file", path="sales.txt")

    # 结论来自工具读到的内容，不是写死的：改 sales.txt，答案会跟着变。
    rows = [line.split(",") for line in results[0].strip().splitlines()[1:]]
    company, revenue = max(rows, key=lambda row: int(row[1]))
    answer = f"{company}营收最高，为 {revenue} 万元。"

    if len(results) == 1:
        return ask_tool("call_2", "write_file", path="report.txt", content=answer)
    return {"role": "assistant", "content": answer + "结论已写入 report.txt。"}


def crash_model(messages, tools):
    """会记错文件名的模型：真实模型经常这样。"""
    return ask_tool("call_1", "read_file", path="sale.txt")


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
        raise SystemExit("缺少 API Key 或模型名，请看 models.py 里 real_model 的说明。")

    request = urllib.request.Request(
        base_url.rstrip("/") + "/chat/completions",
        data=json.dumps({"model": model, "messages": messages, "tools": tools, **extra}).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"},
    )
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            return json.load(response)["choices"][0]["message"]
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", "replace")[:500]
        raise SystemExit(f"模型接口返回 {error.code}：{detail}")
