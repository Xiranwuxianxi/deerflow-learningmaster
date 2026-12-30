"""第 1 课练习：自己写出 agent 循环。

做法：
1. 先读懂 agent.py，然后关掉它。
2. 把下面每一行 raise NotImplementedError(...) 换成你自己的代码。
3. 运行 python check.py，按提示修改，直到全部通过。

工具和模型已经写好，这里只练循环。
"""
import json

from agent import MAX_TURNS, SYSTEM_PROMPT, TOOL_SCHEMAS, TOOLS


def run_agent(model, user_input):
    # 空 1：建立 messages，先放一条 system 消息，再放一条 user 消息。
    raise NotImplementedError("空 1：建立 messages")

    for _ in range(MAX_TURNS):
        # 空 2：调用 model(messages, TOOL_SCHEMAS)，把返回的 reply 加进 messages。
        raise NotImplementedError("空 2：调用模型并保存回复")

        # 空 3：如果 reply 里没有 tool_calls，返回 (回答文字, messages)。
        raise NotImplementedError("空 3：判断什么时候结束")

        for call in reply["tool_calls"]:
            name = call["function"]["name"]
            # 空 4：取出参数（注意它是 JSON 字符串），执行工具得到 result。
            raise NotImplementedError("空 4：执行工具")

            # 空 5：把 result 作为 role 为 "tool" 的消息加进 messages。
            #       想一想：怎么让模型知道这个结果对应哪次调用？
            raise NotImplementedError("空 5：把结果交还给模型")

    raise RuntimeError(f"超过 {MAX_TURNS} 轮还没有完成")
