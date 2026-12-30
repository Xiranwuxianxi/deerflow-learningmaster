# 准备课 2：调用云端的模型

本课顺序：背景 → 基础知识 → 准备 API Key → 一步步实现 → 在 DeerFlow 中的对应 → 练习。

本课讲怎样用 Python 调用云端的大模型。后面的课默认使用模拟的模型，学完本课，你可以随时换成真实的模型。

**没有 API Key 也能学完本课。** [mock_server.py](mock_server.py) 是一个在你自己电脑上运行的模拟服务，请求和回复的格式与云端相同。先用它把每一步跑通，最后再换成云端的地址。

## 1. 背景

### 1.1 "云端"是什么

"云端"指的是别人机房里的计算机。这些计算机叫**服务器**，一直开着，通过网络为别人提供服务。"调用云端的模型"，就是把你的问题通过网络发给这些服务器，它们运行模型，再把回答发回来。

![机房里的两排机柜，每个机柜里装满了服务器](https://live.staticflickr.com/2054/2414578731_82c451232d_b.jpg)

*弗吉尼亚理工大学的机房。照片：[cbowns](https://www.flickr.com/photos/15417585@N00/2414578731)，[CC BY-SA 2.0](https://creativecommons.org/licenses/by-sa/2.0/)。*

### 1.2 为什么不在自己的电脑上运行

大语言模型由大量的数字组成，这些数字叫**参数**。运行时要把它们全部放进显卡的内存。以 700 亿个参数的模型为例，每个参数占 2 字节，一共需要约 140 GB，而普通电脑的显卡只有几 GB 到十几 GB。

所以常见的做法是：厂商把模型放在自己的服务器上，其他人通过网络使用，按使用量付费。小一些的模型可以在自己的电脑上运行，但效果通常比不上云端的大模型。

### 1.3 从聊天网页到接口

[2022 年 11 月 30 日](https://openai.com/index/chatgpt/)，OpenAI 发布了 ChatGPT，很多人第一次通过网页使用大模型。网页适合人来操作，但程序不方便点击网页。所以厂商还提供了另一种使用方式：程序按照规定的格式发送请求，得到结果。这种给程序使用的入口叫 **API**，中文是"应用程序接口"。

OpenAI 的接口出现得早，很多工具都是按照它的格式写的。后来其他厂商也提供了格式相同的接口，叫"OpenAI 兼容接口"。这对我们很有用：**代码只写一次，换厂商时只改地址、API Key 和模型名。**

## 2. 基础知识

### 2.1 一次调用的过程

```mermaid
sequenceDiagram
    participant P as 你的程序
    participant S as 云端的服务
    P->>S: 请求：模型名、对话内容、API Key
    S->>S: 检查 API Key，运行模型
    S-->>P: 回复：模型的回答、使用量
```

程序和服务器之间用 **HTTP** 通信，浏览器打开网页用的也是它。一次请求包含：

| 部分 | 作用 | 本课的内容 |
|---|---|---|
| 地址 | 发到哪里 | `https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions` |
| 方法 | 做什么。`GET` 是读取，`POST` 是提交内容 | `POST` |
| 请求头 | 附加的说明 | 内容的格式、API Key |
| 请求体 | 提交的内容 | 模型名和对话，JSON 格式 |

服务器返回一个**状态码**和内容。200 表示成功，4 开头表示请求有问题，5 开头表示服务器有问题。

### 2.2 API Key

API Key 是厂商给你的一串文字，用来说明"这次请求是谁发的"，费用也记在这个账号上。

**谁拿到你的 API Key，谁就能用你的钱调用模型。** 所以它和密码一样，不能告诉别人，也不能写进代码。

### 2.3 环境变量

不能写进代码，程序怎样得到它？常用的办法是**环境变量**：由操作系统保存的变量，程序运行时可以读取。这样代码里只有变量的名字，没有真正的内容，把代码发给别人也不会泄露。

```python
import os

print(os.environ.get("NO_SUCH_NAME"))      # 输出：None
```

`os.environ` 用起来像字典，保存了所有的环境变量。

### 2.4 token 和费用

模型处理文字时，先把文字切成小段，每一段叫一个 **token**。它可能是一个字、一个词，或者词的一部分。厂商按 token 的数量收费，发送的内容（输入）和模型的回答（输出）分开计算。

以 `qwen3.8-flash` 为例，[官方价格](https://help.aliyun.com/zh/model-studio/model-pricing)是每 100 万个输入 token 0.8 元，输出 2.7 元（北京地域，2026-12-30 查看，以官网为准）。用代码计算一次调用的费用：

```python
def cost(usage, price_in=0.8, price_out=2.7):
    """返回费用，单位是元。价格是每 100 万个 token 的价格。"""
    return (usage["prompt_tokens"] * price_in + usage["completion_tokens"] * price_out) / 1_000_000

print(cost({"prompt_tokens": 1000, "completion_tokens": 500}))    # 输出：0.00215
```

数字里的下划线只是方便阅读，`1_000_000` 就是 `1000000`。

第 1 课的任务会调用 3 次模型，一共发送约 2800 个字符，按上面的价格估算不到 1 分钱。

## 3. 准备 API Key

本课程默认使用阿里云百炼。已经有其他厂商的 API Key，可以直接看 [3.3 节](#33-使用其他厂商)。

### 3.1 得到 API Key

1. 打开[阿里云百炼控制台](https://bailian.console.aliyun.com/)，登录阿里云账号，完成实名认证，开通服务。
2. 确认地域是**华北2（北京）**。新人免费额度只在这个地域提供，而且不同地域的 API Key 不能混用。
3. 进入 API Key 页面，点击**创建 API Key**，其他选项保持默认。
4. 马上复制并保存好。**新创建的 API Key 只完整显示一次**，关闭后就看不到了，丢失时只能重新创建。

页面可能会变化，以[官方说明](https://help.aliyun.com/zh/model-studio/get-api-key)为准。

**关于免费额度**（[官方规则](https://help.aliyun.com/zh/model-studio/new-free-quota)，2026-12-30 查看）：

- 首次开通时自动发放，每个模型分开计算，通常是 100 万 token，有效期 90 天。
- 不是每个模型都有。`qwen3.8-flash` 有，所以本课程默认使用它；`qwen-plus` 当时没有。
- 用完后**会自动开始收费**。不希望产生费用，可以在控制台的免费额度页面打开"免费额度用完即停"。

### 3.2 保存到环境变量

**方法一：长期保存。** 在 Windows 上：

1. 按 `Win` 键，搜索"编辑账户的环境变量"，打开它。
2. 在上面的"用户变量"里点击**新建**。
3. 变量名填 `DASHSCOPE_API_KEY`，变量值填你的 API Key，点击确定。
4. **关闭终端，重新打开一个。** 已经打开的终端读不到新的变量。使用 VS Code 时，要把整个 VS Code 重新打开。

**方法二：只在当前终端有效。** 运行下面的命令，粘贴 API Key，按回车。关闭终端后就没有了：

```powershell
$env:DASHSCOPE_API_KEY = Read-Host "粘贴 API Key"
```

不要直接写成 `$env:DASHSCOPE_API_KEY = "sk-..."`，因为 PowerShell 会把输入过的命令保存在历史文件里，API Key 也会留在里面。

在 macOS 或 Linux 上，对应的命令是：

```text
read -s DASHSCOPE_API_KEY && export DASHSCOPE_API_KEY
```

检查是否设置成功。下面的命令只显示长度，不显示内容：

```powershell
python -c "import os; print(len(os.environ.get('DASHSCOPE_API_KEY', '')))"
```

显示 0 表示没有设置成功。

### 3.3 使用其他厂商

本课程的程序都可以用下面三个环境变量换成其他厂商，设置的方法和上面相同：

| 环境变量 | 内容 |
|---|---|
| `LLM_BASE_URL` | 接口地址，不包含最后的 `/chat/completions` |
| `LLM_API_KEY` | 这个厂商的 API Key |
| `LLM_MODEL` | 模型名，在厂商的文档里查看 |

几个提供 OpenAI 兼容接口的厂商：

| 厂商 | `LLM_BASE_URL` |
|---|---|
| [阿里云百炼](https://help.aliyun.com/zh/model-studio/compatibility-of-openai-with-dashscope) | `https://dashscope.aliyuncs.com/compatible-mode/v1` |
| [DeepSeek](https://api-docs.deepseek.com/zh-cn/) | `https://api.deepseek.com` |
| [智谱](https://docs.bigmodel.cn/) | `https://open.bigmodel.cn/api/paas/v4` |
| [月之暗面 Kimi](https://platform.moonshot.cn/docs) | `https://api.moonshot.cn/v1` |

> 百炼现在建议改用带业务空间编号的新地址：`https://{WorkspaceId}.cn-beijing.maas.aliyuncs.com/compatible-mode/v1`，性能和稳定性更好。编号在控制台的业务空间详情里查看。旧地址仍然可以使用，而且不用填编号，所以本课程用它作为默认值。

### 3.4 保护 API Key

- 不写进代码，不发到聊天、截图、论坛里。
- 不提交到 Git。提交后即使再删除，历史记录里仍然有。
- 怀疑泄露时，马上到控制台删除它，再创建一个新的。
- 发给模型的内容会传到厂商的服务器，所以不要发送密码、身份证号等信息。

## 4. 相关语法

### 4.1 字节和 `encode`

网络上传输的是**字节**，也就是一串数字，不能直接传输文字。`encode` 把文字转换成字节，`decode` 转换回来：

```python
data = "你好".encode("utf-8")
print(len("你好"), len(data))        # 输出：2 6
print(data.decode("utf-8"))         # 输出：你好
```

在 UTF-8 里，一个常用汉字占 3 个字节，所以 2 个字是 6 个字节。

### 4.2 `with`

有些东西用完要关闭，例如文件和网络连接。`with` 会在缩进的代码结束后自动关闭，中间出错也一样：

```python
from pathlib import Path

Path("note.txt").write_text("内容", encoding="utf-8")
with open("note.txt", encoding="utf-8") as file:     # 打开的文件保存到变量 file
    print(file.read())                               # 输出：内容
print(file.closed)                                   # 输出：True
```

## 5. 一步步实现

### 第 1 步：发送一次请求

先启动模拟服务，得到它的地址，再发送请求：

```python
import json
import urllib.request

import mock_server

BASE_URL = mock_server.start()       # 模拟服务的地址，在你自己的电脑上
KEY = mock_server.KEY                # 模拟服务的 API Key，没有实际价值，可以写在代码里
MODEL = mock_server.MODEL

body = {
    "model": MODEL,
    "messages": [{"role": "user", "content": "你好"}],
}
request = urllib.request.Request(
    BASE_URL + "/chat/completions",
    data=json.dumps(body).encode("utf-8"),
    headers={"Content-Type": "application/json", "Authorization": f"Bearer {KEY}"},
)
with urllib.request.urlopen(request, timeout=120) as response:
    data = json.load(response)

print(data["choices"][0]["message"]["content"])      # 输出：收到：你好
```

| 代码 | 作用 |
|---|---|
| `urllib.request` | Python 自带的发送 HTTP 请求的模块 |
| `body` | 请求体。`messages` 是对话，格式和准备课 1 的例子一样 |
| `json.dumps(body).encode("utf-8")` | 字典 → JSON 文字 → 字节 |
| `data=` | 有这一项时，`urllib` 会使用 `POST` 方法 |
| `Content-Type` | 说明内容是 JSON |
| `Authorization` | 说明身份。`Bearer` 后面有一个空格，再写 API Key |
| `urlopen(...)` | 发送请求，等待回复 |
| `timeout=120` | 最多等 120 秒。不写的话，网络有问题时程序可能一直等下去 |
| `json.load(response)` | 读取回复，把 JSON 转换成字典 |

`role` 是说话的人：`system` 是对模型的要求，`user` 是用户，`assistant` 是模型。

### 第 2 步：看懂回复

用 `print(json.dumps(data, ensure_ascii=False, indent=2))` 显示完整的回复：

```json
{
  "id": "chatcmpl-mock",
  "object": "chat.completion",
  "model": "mock-model",
  "choices": [
    {
      "index": 0,
      "message": {
        "role": "assistant",
        "content": "收到：你好"
      },
      "finish_reason": "stop"
    }
  ],
  "usage": {
    "prompt_tokens": 35,
    "completion_tokens": 41,
    "total_tokens": 76
  }
}
```

`indent=2` 让结果按层次缩进显示。需要用到的是：

| 位置 | 内容 |
|---|---|
| `choices[0].message` | 模型的回复。`choices` 是列表，因为可以要求一次生成多个回答，通常只有一个 |
| `finish_reason` | 为什么停止：`stop` 是说完了，`length` 是达到长度上限，`tool_calls` 是要使用工具 |
| `usage` | 使用了多少 token，用来计算费用 |

```python
print(data["choices"][0]["finish_reason"])      # 输出：stop
print(data["usage"]["total_tokens"])            # 输出：76
```

### 第 3 步：写成函数

以后每次调用只有 `messages` 不同，所以写成函数：

```python
def chat(messages, **extra):
    """调用一次模型，返回完整的回复（字典）。"""
    body = {"model": MODEL, "messages": messages, **extra}
    request = urllib.request.Request(
        BASE_URL + "/chat/completions",
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {KEY}"},
    )
    with urllib.request.urlopen(request, timeout=120) as response:
        return json.load(response)

reply = chat([{"role": "user", "content": "今天学什么？"}])["choices"][0]["message"]
print(reply["content"])              # 输出：收到：今天学什么？
```

`**extra` 有两个作用。写在函数的参数里，表示收集其他带名字的参数，放进字典 `extra`；写在 `{}` 里，表示把字典展开，加进去。所以 `chat(messages, temperature=0)` 会在请求体里加上 `"temperature": 0`。`temperature` 控制回答的随机程度，数值越小，每次的回答越接近。

### 第 4 步：连续对话

模型不会记住上一次调用。分两次发送，它不知道你说过什么：

```python
chat([{"role": "user", "content": "我叫小明。"}])
reply = chat([{"role": "user", "content": "我叫什么？"}])["choices"][0]["message"]
print(reply["content"])              # 输出：你还没有告诉我你的名字。
```

要让它知道，就要自己保存全部对话，每次都一起发送：

```python
messages = []

def say(text):
    messages.append({"role": "user", "content": text})
    reply = chat(messages)["choices"][0]["message"]
    messages.append(reply)           # 模型的回复也要保存
    return reply["content"]

say("我叫小明。")
print(say("我叫什么？"))              # 输出：你叫小明。
print(len(messages))                 # 输出：4
```

聊天网页能记住之前的内容，也是因为网站保存了对话，每次一起发给模型。agent 也是这样做的。

### 第 5 步：处理错误

云端的调用可能失败。先看 API Key 不对时会怎样：

```python
import urllib.error

def try_chat(key, model):
    global KEY, MODEL                # 要在函数里修改外面的变量，需要用 global 说明
    old = KEY, MODEL
    KEY, MODEL = key, model
    try:
        chat([{"role": "user", "content": "你好"}])
        return "成功"
    except urllib.error.HTTPError as error:
        detail = json.loads(error.read())["error"]
        return f"{error.code} {detail['code']}"
    finally:                         # 不管成功还是失败，都会执行
        KEY, MODEL = old

print(try_chat("wrong-key", "mock-model"))    # 输出：401 invalid_api_key
print(try_chat("test-key", "no-model"))       # 输出：404 model_not_found
```

服务器返回错误时，`urlopen` 会抛出 `HTTPError`，里面有状态码和具体的说明。用错误的 API Key 调用真正的百炼，得到的也是 `401 invalid_api_key`。

常见的错误和处理方法：

| 状态码 | 意思 | 怎么办 |
|---|---|---|
| 400 | 请求的内容不对 | 看错误说明，检查 `messages` 的格式和参数 |
| 401 | API Key 不对 | 检查环境变量；确认 API Key 和地址属于同一个厂商、同一个地域 |
| 403 | 没有权限，或者免费额度用完并且打开了"用完即停" | 到控制台查看 |
| 404 | 地址或模型名写错 | 和文档对照 |
| 429 | 请求太快，或者额度用完 | 请求太快就等一会儿再试；额度用完时，重试没有用 |
| 500、503 | 服务器出错或太忙 | 等一会儿再试 |

不同厂商的状态码可能有少许区别，以错误说明为准。

### 第 6 步：等一会儿再试

429 和 5 开头的错误是暂时的，可以自动重试。每次等待的时间加倍，避免在服务器很忙时继续增加它的负担：

```python
import time

def chat_with_retry(messages, model, retries=2, wait=0.1):
    for attempt in range(retries + 1):
        try:
            return chat(messages, model=model)
        except urllib.error.HTTPError as error:
            if error.code not in (429, 500, 503) or attempt == retries:
                raise                                  # 不能重试，或者次数用完：把错误交给调用者
            seconds = wait * 2 ** attempt              # 2 ** attempt 是 2 的 attempt 次方：1、2、4
            print(f"{error.code}，等 {seconds} 秒")
            time.sleep(seconds)

data = chat_with_retry([{"role": "user", "content": "你好"}], model="busy-model")
print(data["choices"][0]["message"]["content"])
# 输出：429，等 0.1 秒
# 输出：429，等 0.2 秒
# 输出：收到：你好
```

`busy-model` 是模拟服务里专门用来练习的模型，前两次请求会返回 429。实际使用时，`wait` 一般从 1 秒开始。

401 不能重试：API Key 不对，再试多少次也不会成功。

### 第 7 步：让模型使用工具

请求里可以加上 `tools`，说明有哪些工具。模型需要时，会返回工具的名字和参数：

```python
tools = [{
    "type": "function",
    "function": {
        "name": "get_weather",
        "description": "查询一个城市现在的天气",
        "parameters": {
            "type": "object",
            "properties": {"city": {"type": "string", "description": "城市名"}},
            "required": ["city"],
        },
    },
}]

messages = [{"role": "user", "content": "上海天气怎么样？"}]
reply = chat(messages, tools=tools)["choices"][0]["message"]
call = reply["tool_calls"][0]
print(reply["content"])                 # 输出：None
print(call["function"])                 # 输出：{'name': 'get_weather', 'arguments': '{"city": "上海"}'}
```

模型只是**提出请求**，不会自己执行。执行工具、把结果发回去，要由程序完成：

```python
messages.append(reply)
messages.append({"role": "tool", "tool_call_id": call["id"], "content": "晴，25 度"})
reply = chat(messages, tools=tools)["choices"][0]["message"]
print(reply["content"])                 # 输出：查询结果是：晴，25 度。
```

把这个过程写成循环，就是第 1 课的 agent。

### 第 8 步：边生成边显示

前面都是等模型全部写完再返回。加上 `"stream": true`，服务器会一小段一小段地发送，用户能更早看到内容：

```python
body = {"model": MODEL, "messages": [{"role": "user", "content": "你好呀"}], "stream": True}
request = urllib.request.Request(
    BASE_URL + "/chat/completions",
    data=json.dumps(body).encode("utf-8"),
    headers={"Content-Type": "application/json", "Authorization": f"Bearer {KEY}"},
)
pieces = []
with urllib.request.urlopen(request, timeout=120) as response:
    for line in response:                              # 收到一行就处理一行
        line = line.decode("utf-8").strip()
        if not line.startswith("data: ") or line == "data: [DONE]":
            continue
        choices = json.loads(line[6:])["choices"]      # 去掉开头的 "data: "
        if choices and choices[0]["delta"].get("content"):
            pieces.append(choices[0]["delta"]["content"])

print(pieces)                                          # 输出：['收到', '：你', '好呀']
print("".join(pieces))                                 # 输出：收到：你好呀
```

`delta` 的意思是"增加的部分"。每次只有新的几个字，连接起来就是完整的回答。这种格式叫 SSE，第 9 课会自己实现它。

### 第 9 步：换成云端的模型

[cloud.py](cloud.py) 把前面的内容放在一起。先用模拟服务运行：

```powershell
python cloud.py
```

![终端里运行 python cloud.py，显示地址、模型名、问题、回答和用量](../../images/terminal-cloud.png)

设置好 API Key 以后，加上 `--real` 调用云端的模型，**会消耗你自己的额度**：

```powershell
python cloud.py --real "用一句话解释什么是 agent"
```

和模拟服务相比，只有 `load_settings` 返回的地址、API Key、模型名不同，其他代码完全一样。

它还多了一个参数 `enable_thinking`。新的千问模型默认会先思考再回答，效果更好，但是更慢，输出的 token 也更多。学习时不需要，所以关闭。这是百炼的参数，换成其他厂商时不会发送。

后面的课也可以这样换成真实的模型：

| 课 | 命令 |
|---|---|
| 第 1 课 | `python agent.py --real` |
| 完整的参考实现，在项目的最外层文件夹运行 | `python -m minideer --real` |

> 真实模型的回答每次可能不同，也可能做错。这很正常，后面的课会讲怎样处理。

### 补充：官方的 SDK

很多教程使用 `openai` 这个库，写法更短：

```text
import os
from openai import OpenAI        # 需要先安装：pip install openai

client = OpenAI(api_key=os.environ["DASHSCOPE_API_KEY"], base_url="https://dashscope.aliyuncs.com/compatible-mode/v1")
result = client.chat.completions.create(model="qwen3.8-flash", messages=[{"role": "user", "content": "你好"}])
print(result.choices[0].message.content)
```

它做的事情和第 1 步相同：拼出请求，发送，解析回复。本课程直接使用 HTTP，是为了看清楚中间发生了什么，也不需要安装任何库。

## 6. 在 DeerFlow 中的对应

| 本课 | DeerFlow | 说明 |
|---|---|---|
| 地址、API Key、模型名 | [`config.example.yaml` 里的模型配置](https://github.com/bytedance/deer-flow/blob/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/config.example.yaml#L201-L212) | 写在配置文件里。`api_key: $VOLCENGINE_API_KEY` 表示从环境变量读取，配置文件里没有真正的 API Key |
| `chat` 函数 | [`create_chat_model`](https://github.com/bytedance/deer-flow/blob/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/packages/harness/deerflow/models/factory.py#L621) | 根据配置创建模型。具体的请求由 LangChain 的模型类发送 |
| `retries` | 同一段配置里的 `max_retries` | 失败后重试的次数 |

## 7. 填空练习

打开 [practice.py](practice.py)，完成 6 个空。不需要 API Key。写完后检查：

```powershell
python check.py
```

参考答案在 [answer.py](answer.py)。

## 8. 课后练习

**基础 1**：运行下面的命令，用自己的问题调用模拟服务，观察 `[用量]` 怎样变化。

```powershell
python cloud.py "请介绍一下大语言模型的发展历史"
```

<details><summary>答案</summary>

问题越长，输入的 token 越多。模拟服务用字符数代替 token 数，真实的模型会不同，但规律相同。

</details>

**基础 2**：在 `cloud.py` 的最后，加一行显示这次调用的费用。

<details><summary>答案</summary>

```text
price = (usage["prompt_tokens"] * 0.8 + usage["completion_tokens"] * 2.7) / 1_000_000
print(f"[费用] 约 {price:.6f} 元")
```

`:.6f` 表示显示 6 位小数。

</details>

**进阶**：修改 `cloud.py`，不带问题运行时，可以一直对话：读取用户的输入，保存全部消息，直到用户直接按回车。用 `input("你> ")` 读取一行输入。

<details><summary>答案</summary>

```text
messages = []
while True:
    text = input("你> ").strip()
    if not text:
        break
    messages.append({"role": "user", "content": text})
    reply, usage = chat(settings, messages)
    messages.append(reply)
    print(f"模型> {reply['content']}")
```

</details>

## 9. 自测

1. 换一个厂商，需要修改哪三项？
2. API Key 为什么不能写在代码里？
3. 模型不会记住上一次的对话，聊天程序怎样让它"记住"？
4. 收到 401 和 429，处理方法有什么不同？
5. 模型返回 `tool_calls` 时，工具已经执行了吗？

<details><summary>答案</summary>

1. 接口地址、API Key、模型名。
2. 代码会发给别人，或者上传到网上，拿到 API Key 的人可以用你的账号调用，费用由你承担。
3. 程序保存全部对话，每次调用都一起发送。
4. 401 是 API Key 不对，要修改设置，重试没有用。429 是请求太快时，等一会儿再试；额度用完时，要到控制台处理。
5. 没有。模型只给出名字和参数，由程序执行。

</details>

下一课：[第 1 课：agent 的基本概念与循环](../01_agent_loop/README.md)
