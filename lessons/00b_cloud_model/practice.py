"""准备课 2 练习：调用云端的模型。不联网，不需要 API Key。

做法：把每一行 raise NotImplementedError(...) 换成你自己的代码，
然后运行 python check.py，按提示修改，直到全部通过。
"""
import json
import time


class ApiError(Exception):
    """模拟接口返回的错误，code 是状态码。"""

    def __init__(self, code):
        super().__init__(f"接口返回 {code}")
        self.code = code


def build_request(model, messages, key, tools=None):
    # 空 1：返回 (请求头, 请求体)。
    #   请求头是字典，有 Content-Type 和 Authorization 两项，格式看讲义第 1 步。
    #   请求体是字典，有 model 和 messages；只有传了 tools 时，才加上 tools。
    raise NotImplementedError("空 1：拼出请求")


def read_reply(data):
    # 空 2：data 是接口返回的字典。返回 (回答的文字, 总共使用的 token 数)。
    raise NotImplementedError("空 2：读取回复")


def talk(messages, text, send):
    # 空 3：连续对话。把用户的话加进 messages，调用 send(messages) 得到回复消息，
    #   把回复也加进 messages，最后返回回复的文字。
    raise NotImplementedError("空 3：保存对话")


def cost(usage, price_in, price_out):
    # 空 4：返回费用（元）。价格是每 100 万个 token 的价格。
    raise NotImplementedError("空 4：计算费用")


def with_retry(call, retries=2, wait=0.01):
    # 空 5：执行 call() 并返回结果。遇到 ApiError，并且 code 是 429、500 或 503 时，
    #   用 time.sleep 等一会儿再试，最多重试 retries 次。其他情况把错误抛出去。
    raise NotImplementedError("空 5：失败后重试")


def join_stream(lines):
    # 空 6：lines 是一行行的 SSE 文字，例如 'data: {"choices": [{"delta": {"content": "你"}}]}'。
    #   跳过空行和 'data: [DONE]'，把所有 content 连接成一段文字返回。
    #   注意：choices 可能是空列表，content 可能没有，也可能是 None。
    raise NotImplementedError("空 6：连接流式输出")
