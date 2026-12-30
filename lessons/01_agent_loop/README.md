# 第 1 课：agent 的基本概念与循环

本课顺序：背景 → 基础知识 → 整体结构 → 相关语法 → 一步步写出最小的 agent → 对照 DeerFlow → 练习。

第 4、5 节的代码可以依次复制到同一个文件里运行，例如在本课文件夹新建 `try.py`。

## 1. 背景

### 1.1 从聊天到 agent

2022 年 11 月 30 日，[OpenAI 发布 ChatGPT](https://openai.com/index/chatgpt/)，大语言模型开始被很多人使用。那时它只能聊天：你提问，它回答，具体的事情还要自己去做。

怎样让模型自己做事？两个进展打下了基础：

- **2022 年 10 月，论文 [ReAct](https://arxiv.org/abs/2210.03629)** 提出让模型交替进行"思考"和"行动"：先想下一步做什么，再执行一个操作，看到结果后继续想。现在大多数 agent 的工作方式都和它相似。
- **2023 年 6 月 13 日，[OpenAI 的接口增加了函数调用](https://openai.com/index/function-calling-and-other-api-updates/)。** 在这之前，程序要从模型的一段话里猜测它想做什么，很容易出错。有了函数调用，模型会用固定的格式给出函数名和参数，程序可以直接执行。

这两点合在一起，就是本课要写的循环。

### 1.2 模型的限制

大语言模型的输入是文字，输出也是文字。它有三个限制：

- 不能直接读取你电脑上的文件，也不能上网；
- 不能执行操作，例如保存文件、发送请求；
- 每次调用互相独立，不会记住上一次的内容。

假设有一个任务：读取 `sales.txt`，找出营收最高的公司，把结论写进 `report.txt`。只用聊天窗口，需要人来配合：打开文件，复制内容，粘贴给模型，再把回答复制到新文件里。

如果让程序代替人完成这些步骤，模型只负责判断下一步做什么，这个程序就是 agent。

[DeerFlow](https://github.com/bytedance/deer-flow) 是字节跳动开源的 agent 项目。本课程以它为参照，从最小的版本写起，逐步加上它的主要功能。本课程参照的版本是 **2.3.0-dev**（v2.2.0 之后的开发版），固定在 2026-12-29（UTC）的提交 [`4f63a1b`](https://github.com/bytedance/deer-flow/tree/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf)，所有源码链接都指向这个版本。

> DeerFlow 2.0 是重写的版本，和 1.x 没有共用代码。介绍 1.x 的教程和现在的仓库对不上。

### 1.3 DeerFlow 实际运行的样子

下面是 [DeerFlow 官网的演示对话](https://deerflow.tech/workspace/chats/7cfa5f8f-a2f8-47ad-acbd-da7137baf990)，用户问的是"2026 年有哪些趋势和机会"：

![DeerFlow 的网页。左边是对话列表，中间是 agent 的工作步骤，右边是它生成的网页](../../images/deerflow-chat.png)

- **左边**：对话列表。
- **中间**：agent 的工作过程。它先思考，再更新待办清单，然后搜索网页，看到结果后继续。这就是循环。
- **右边**：它最后生成的文件，这里是一个网页。

用户只说了一句话，中间的步骤都由 agent 自己决定。本课程最后会写出一个有这些基本功能的小型版本。

## 2. 基础知识

### 2.1 怎样调用模型

程序通过 HTTP 接口调用模型：发送一组消息，收到一条回复。很多厂商的接口格式和 OpenAI 相同，称为"OpenAI 兼容接口"，本课程使用这种格式。

### 2.2 消息和角色

每条消息都有一个 `role`，表示这句话是谁说的：

| role | 含义 | 例子 |
|---|---|---|
| `system` | 开发者的设定 | "你是一个办公助手" |
| `user` | 用户的输入 | "哪家公司营收最高？" |
| `assistant` | 模型的回复 | "北辰数据营收最高" |
| `tool` | 工具执行的结果 | 文件的内容 |

因为模型不记得上一次调用，所以每次都要把完整的消息列表重新发过去。

### 2.3 工具调用

工具就是我们写好的函数，例如读文件。模型不能执行函数，但可以在回复里说明"我要调用哪个函数、参数是什么"。过程分四步：

1. 我们把工具的说明和消息一起发给模型；
2. 模型回复一个工具请求，放在 `tool_calls` 字段里；
3. 我们的程序执行对应的函数；
4. 把结果作为 `tool` 消息加进列表，再次调用模型。

真正执行操作的始终是我们的程序，不是模型。

### 2.4 agent 和 harness

- **agent**：重复上面的过程，直到模型不再请求工具，给出最终回答。
- **harness**：模型之外的那部分程序，负责执行工具、保存状态、处理错误等。DeerFlow 就是一个 harness。

## 3. 整体结构

这一节先把 DeerFlow 的全部组成讲完，再开始写代码。

### 3.1 从外到内的三层

```mermaid
flowchart TD
    U[用户] --> W[前端<br/>网页]
    W -- 发送消息 --> G[Gateway<br/>后端服务]
    G -- 不断返回进展 --> W
    G -- 启动一次运行 --> P
    subgraph H[Harness]
        P[组装<br/>模型、工具<br/>中间件、提示词] --> L
        subgraph L[循环，中间件在各个位置做额外处理]
            M[调用模型] -- 有工具请求 --> T[执行工具]
            T -- 工具结果 --> M
        end
        L <--> S[(状态和检查点)]
        T --> B[沙箱<br/>文件和命令]
        T --> C[子 agent<br/>另一个循环]
        P -.- K[Skills 和长期记忆]
    end
    M <--> X[模型服务<br/>由厂商提供]
```

| 层 | 作用 |
|---|---|
| 前端 | 显示对话，把用户的消息发给后端 |
| Gateway | 接收网络请求，检查登录和权限，启动运行，把进展发回网页 |
| Harness | 真正运行 agent 的部分 |

模型服务不在 DeerFlow 里面，它由厂商提供，Harness 通过 HTTP 调用。

[DeerFlow 官网](https://deerflow.tech/)首页也有一张结构图，可以和上面的图对照（2026-12-30 的截图）：

![DeerFlow 官网首页，右侧是分成三层的结构图](../../images/deerflow-home.png)

图中第 1 层是使用的入口：网页、即时通讯软件、定时任务，对应上面的前端和 Gateway。第 2 层是 Harness，里面有主 agent 的循环和子 agent。第 3 层是可以接入的部分：模型、沙箱、skill、MCP 工具。

分成 Gateway 和 Harness 两层，是因为它们处理的问题不同：Gateway 处理网络和用户，Harness 处理 agent 怎样工作。这样 Harness 也可以不经过网页，在命令行或其他程序里使用。

### 3.2 Harness 的各个部分

**循环。** 第 2.3 节的过程：调用模型，执行工具，再调用模型，直到模型给出最终回答。其他部分都围绕它工作。

**工具。** 循环能执行的操作，例如读写文件、搜索网页。没有工具，模型只能输出文字。

**沙箱。** 执行文件操作和命令的受限环境。模型给出的路径和命令不一定可靠，沙箱保证它们只影响允许的范围，并且每个对话互相分开。

**中间件。** 在循环的固定位置加入的额外处理，例如调用模型之前压缩旧消息，工具报错时把错误变成消息。没有中间件，这些处理都要写进循环，循环会变得很难修改。

**状态和检查点。** 状态是一个对话的全部信息，包括消息、待办、生成的文件。检查点是把状态保存下来，这样程序重新启动后可以继续。

**Skills。** 写明某类任务步骤的文档，例如怎样做深度调研。模型在需要时读取，按里面的步骤做。

**长期记忆。** 从对话中提取的用户信息，例如身份和习惯。状态只属于一个对话，长期记忆在所有对话中都能使用。

**子 agent。** 由主 agent 创建的另一个 agent，有自己的循环和消息列表。它完成一部分工作，只把结论交回来。

**组装。** 运行开始时，根据配置选好模型、工具、中间件，写好提示词，创建出这次要用的 agent。

### 3.3 一次请求的完整过程

仍然用这个例子："看看 sales.txt，哪家公司营收最高？把结论写进 report.txt。"

| 步骤 | 发生了什么 | 负责的部分 | DeerFlow 源码 |
|---|---|---|---|
| 1 | 用户在网页输入，网页把消息发给后端 | 前端、Gateway | [`stream_run`](https://github.com/bytedance/deer-flow/blob/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/app/gateway/routers/thread_runs.py#L1496) |
| 2 | 创建一次运行，放到后台执行；同时保持和网页的连接 | Gateway | [`start_run_reporting_reuse`](https://github.com/bytedance/deer-flow/blob/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/app/gateway/services.py#L2725) |
| 3 | 后台开始执行这次运行 | Harness | [`run_agent`](https://github.com/bytedance/deer-flow/blob/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/packages/harness/deerflow/runtime/runs/worker.py#L1268) |
| 4 | 选好模型、工具、中间件，写好提示词，创建 agent | 组装 | [`_assemble_lead_agent`](https://github.com/bytedance/deer-flow/blob/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/packages/harness/deerflow/agents/lead_agent/agent.py#L1184) |
| 5 | 读取这个对话之前的状态，加上用户的新消息，开始循环 | 检查点、循环 | [`agent.astream`](https://github.com/bytedance/deer-flow/blob/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/packages/harness/deerflow/runtime/runs/worker.py#L2175) |
| 6 | 加上今天的日期和用户的长期记忆 | 中间件、长期记忆 | [`DynamicContextMiddleware`](https://github.com/bytedance/deer-flow/blob/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/packages/harness/deerflow/agents/middlewares/dynamic_context_middleware.py#L852) |
| 7 | 第 1 轮：模型请求读取 `sales.txt` | 循环 | |
| 8 | 检查路径，读取文件，把内容作为工具结果加进状态 | 工具、沙箱、状态 | [`read_file`](https://github.com/bytedance/deer-flow/blob/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/packages/harness/deerflow/sandbox/tools.py#L3661) |
| 9 | 第 2 轮：模型看到内容，请求写入 `report.txt` | 循环 | |
| 10 | 写入文件，把结果加进状态 | 工具、沙箱、状态 | [`write_file`](https://github.com/bytedance/deer-flow/blob/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/packages/harness/deerflow/sandbox/tools.py#L3844) |
| 11 | 第 3 轮：模型给出结论，没有工具请求，循环结束 | 循环 | |
| 12 | 把对话放进队列，之后提取长期记忆 | 中间件、长期记忆 | [`after_agent`](https://github.com/bytedance/deer-flow/blob/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/packages/harness/deerflow/agents/middlewares/memory_middleware.py#L237) |

从第 5 步到第 12 步，每产生一条新内容，都会马上发给网页（[`_publish_stream_item`](https://github.com/bytedance/deer-flow/blob/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/packages/harness/deerflow/runtime/runs/worker.py#L2203) 放入，[`sse_consumer`](https://github.com/bytedance/deer-flow/blob/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/app/gateway/services.py#L3886) 取出并发送），所以用户能看到进展，不用等到全部完成。

这个例子没有用到 Skills 和子 agent。如果任务是"调研 5 家公司并写报告"，会多出两步：模型先读取调研用的 skill，再把 5 家公司分给几个子 agent。

### 3.4 源码在哪些文件夹

| 部分 | 文件夹 |
|---|---|
| 前端 | [frontend/](https://github.com/bytedance/deer-flow/tree/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/frontend) |
| Gateway | [backend/app/gateway/](https://github.com/bytedance/deer-flow/tree/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/app/gateway) |
| 循环的组装、中间件、状态、长期记忆 | [deerflow/agents/](https://github.com/bytedance/deer-flow/tree/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/packages/harness/deerflow/agents) |
| 工具 | [deerflow/tools/](https://github.com/bytedance/deer-flow/tree/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/packages/harness/deerflow/tools) |
| 沙箱 | [deerflow/sandbox/](https://github.com/bytedance/deer-flow/tree/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/packages/harness/deerflow/sandbox) |
| Skills 的读取 | [deerflow/skills/](https://github.com/bytedance/deer-flow/tree/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/packages/harness/deerflow/skills) |
| Skills 的内容 | [skills/public/](https://github.com/bytedance/deer-flow/tree/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/skills/public) |
| 子 agent | [deerflow/subagents/](https://github.com/bytedance/deer-flow/tree/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/packages/harness/deerflow/subagents) |
| 后台运行、事件发送、检查点 | [deerflow/runtime/](https://github.com/bytedance/deer-flow/tree/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/packages/harness/deerflow/runtime) |

`deerflow/` 的完整位置是 `backend/packages/harness/deerflow/`。

循环本身的代码不在 DeerFlow 仓库里。它由 LangChain 的 `create_agent` 函数提供，DeerFlow 负责准备好各个部分交给它。本课程自己写这个循环，这样能看清楚里面做了什么。

### 3.5 本课程怎样实现这些部分

其他部分都建立在循环之上：中间件要插在循环里，工具由循环执行，子 agent 是另一个循环。所以本课先写循环，后面每课增加一个部分，第 10 课把它们全部组合起来。

| 部分 | 在哪一课实现 | 对应的文件 |
|---|---|---|
| 循环 | 第 1 课 | [agent.py](agent.py) |
| 工具、沙箱 | 第 2 课 | [tools.py](../../minideer/tools.py)、[sandbox.py](../../minideer/sandbox.py) |
| 中间件 | 第 3、4、6 课 | [middleware.py](../../minideer/middleware.py)、[guards.py](../../minideer/guards.py)、[context.py](../../minideer/context.py) |
| 状态和检查点 | 第 5 课 | [state.py](../../minideer/state.py) |
| Skills、长期记忆 | 第 7 课 | [skills.py](../../minideer/skills.py)、[memory.py](../../minideer/memory.py) |
| 子 agent | 第 8 课 | [subagent.py](../../minideer/subagent.py) |
| Gateway、前端 | 第 9 课 | [server.py](../../minideer/server.py)、[index.html](../../minideer/index.html) |
| 组装 | 第 10 课 | [factory.py](../../minideer/factory.py) |

## 4. 相关语法

变量、列表、字典、循环、函数等基础语法，以及注释的作用，都在[准备课 1](../00a_python/README.md)。这里只讲本课特别需要的几项。

### 4.1 用字典表示消息，用列表表示历史

```python
messages = [{"role": "user", "content": "你好"}]
messages.append({"role": "assistant", "content": "你好，有什么可以帮你？"})

print(len(messages))               # 输出：2
print(messages[0]["content"])      # 输出：你好
print(messages[0].get("tool_calls"))  # 输出：None
```

- `append` 在列表末尾加一项。
- `字典["键"]`：键不存在时会报错。`字典.get("键")`：键不存在时返回 `None`，不报错。

### 4.2 JSON 和字典互相转换

JSON 是一种文本格式，用来在程序之间传递数据。它看起来像字典，但其实是字符串。

```python
import json

text = '{"path": "sales.txt"}'
args = json.loads(text)            # 字符串 -> 字典
print(args["path"])                # 输出：sales.txt
print(json.dumps({"城市": "上海"}, ensure_ascii=False))  # 输出：{"城市": "上海"}
```

`ensure_ascii=False` 表示保留中文，否则中文会变成 `\u4e0a` 这样的编码。

### 4.3 函数可以放进字典

```python
def add(a, b):
    return a + b

functions = {"add": add}           # 写 add，不写 add()，表示函数本身
print(functions["add"](1, 2))      # 输出：3
```

模型给出的是函数名字（字符串），用这样的字典就能找到对应的函数。

### 4.4 用 `**` 展开字典参数

```python
args = {"a": 1, "b": 2}
print(add(**args))                 # 输出：3
```

`add(**args)` 等于 `add(a=1, b=2)`。模型给出的参数是一个字典，用这种写法可以直接传给函数。

### 4.5 主动报错和处理错误

```python
def check(age):
    if age < 0:
        raise ValueError("年龄不能是负数")   # 主动报错，函数到这里停止
    return "正确"

try:
    print(check(-1))
except ValueError as error:                  # 处理这个错误，程序继续运行
    print("出错：", error)                   # 输出：出错： 年龄不能是负数
```

如果没有 `try` 和 `except`，报错会让整个程序停止。

## 5. 一步步实现

为了不联网、不花钱，本课使用 [models.py](models.py) 里的 `script_model`。它用固定规则模拟模型的回复，输入和输出的格式与真实模型相同。

### 第 1 步：调用一次模型

```python
from models import script_model

messages = [{"role": "user", "content": "看看 sales.txt，哪家公司营收最高？"}]
reply = script_model(messages, [])

print(reply["content"])            # 输出：None
print(reply["tool_calls"][0]["function"])  # 输出：{'name': 'read_file', 'arguments': '{"path": "sales.txt"}'}
```

模型没有直接回答，而是请求调用 `read_file`。注意 `arguments` 是 JSON 字符串，不是字典。

### 第 2 步：准备工具

```python
from pathlib import Path

folder = Path("workspace")

def read_file(path):
    return (folder / path).read_text(encoding="utf-8")

def write_file(path, content):
    (folder / path).write_text(content, encoding="utf-8")
    return f"已写入 {path}"

TOOLS = {"read_file": read_file, "write_file": write_file}
```

`Path` 表示文件路径，`folder / path` 表示把两段路径拼起来。

### 第 3 步：执行工具，把结果交给模型

```python
messages.append(reply)             # 先保存模型的请求

call = reply["tool_calls"][0]
name = call["function"]["name"]
args = json.loads(call["function"]["arguments"])
result = TOOLS[name](**args)

messages.append({"role": "tool", "tool_call_id": call["id"], "content": result})
print([message["role"] for message in messages])  # 输出：['user', 'assistant', 'tool']
```

有两点必须注意：

- **先保存请求，再保存结果。** 如果列表里只有结果、没有请求，很多接口会报错。
- **带上 `tool_call_id`。** 一次回复可能包含多个请求，靠它说明这个结果对应哪一个。

### 第 4 步：再次调用模型

```python
reply = script_model(messages, [])
print(reply["tool_calls"][0]["function"]["name"])  # 输出：write_file
```

模型看到文件内容后，请求写入结论。接下来又要执行工具、再调用模型。步骤和前面完全一样，所以改成循环。

### 第 5 步：改成循环

```python
messages = [{"role": "user", "content": "看看 sales.txt，哪家公司营收最高？把结论写进 report.txt。"}]

while True:
    reply = script_model(messages, [])
    messages.append(reply)
    if not reply.get("tool_calls"):     # 没有工具请求，说明已完成
        break
    for call in reply["tool_calls"]:    # 可能有多个请求，逐个执行
        args = json.loads(call["function"]["arguments"])
        result = TOOLS[call["function"]["name"]](**args)
        messages.append({"role": "tool", "tool_call_id": call["id"], "content": result})

print(reply["content"])            # 输出：北辰数据营收最高，为 4850 万元。结论已写入 report.txt。
```

这就是 agent 的核心。什么时候结束由模型决定：它不再请求工具，循环就停止。

### 第 6 步：加上轮数上限，写成函数

如果模型一直请求工具，`while True` 不会停止。改成 `for`，最多执行 10 轮：

```python
MAX_TURNS = 10

def run_agent(model, user_input):
    messages = [{"role": "user", "content": user_input}]
    for _ in range(MAX_TURNS):
        reply = model(messages, [])
        messages.append(reply)
        if not reply.get("tool_calls"):
            return reply["content"], messages
        for call in reply["tool_calls"]:
            args = json.loads(call["function"]["arguments"])
            result = TOOLS[call["function"]["name"]](**args)
            messages.append({"role": "tool", "tool_call_id": call["id"], "content": result})
    raise RuntimeError(f"超过 {MAX_TURNS} 轮还没有完成")

answer, messages = run_agent(script_model, "看看 sales.txt，哪家公司营收最高？把结论写进 report.txt。")
print([message["role"] for message in messages])
# 输出：['user', 'assistant', 'tool', 'assistant', 'tool', 'assistant']
```

- `for _ in range(MAX_TURNS)`：重复 10 次。变量名写成 `_`，表示这个变量不会用到。
- `return` 会直接结束整个函数，所以得到回答后，循环不再继续。
- 10 轮都没有得到回答，才会执行到最后的 `raise`。

用一个始终请求工具的模型检查上限是否有效：

```python
def endless_model(messages, tools):
    return {"role": "assistant", "content": None, "tool_calls": [
        {"id": "1", "type": "function", "function": {"name": "read_file", "arguments": '{"path": "sales.txt"}'}}
    ]}

try:
    run_agent(endless_model, "你好")
except RuntimeError as error:
    print(error)                   # 输出：超过 10 轮还没有完成
```

### 第 7 步：加上工具说明

前面传给模型的工具列表是空的 `[]`。`script_model` 按固定规则回复，不需要说明；真实模型必须知道有哪些工具、怎样使用：

```python
def describe(name, description, params):
    properties = {}
    for key, text in params.items():       # 逐个取出参数名和它的说明
        properties[key] = {"type": "string", "description": text}
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {"type": "object", "properties": properties, "required": list(params)},
        },
    }

TOOL_SCHEMAS = [
    describe("read_file", "读取一个文本文件的全部内容", {"path": "文件名"}),
    describe("write_file", "把内容写入文本文件", {"path": "文件名", "content": "要写入的内容"}),
]
print(TOOL_SCHEMAS[1]["function"]["parameters"]["required"])   # 输出：['path', 'content']
```

这个格式由接口规定。`properties` 是每个参数的类型和含义，`required` 是必须填写的参数。调用模型时改成 `model(messages, TOOL_SCHEMAS)`。

`agent.py` 里把 `for` 循环写成了一行，效果相同：`{k: {...} for k, v in params.items()}`。这种写法叫字典推导式。

### 第 8 步：限制文件的访问范围

`read_file` 现在可以读取任何文件，例如 `../agent.py`。加上检查，只允许访问 `workspace` 文件夹：

```python
WORKSPACE = Path("workspace").resolve()

def safe_path(name):
    path = (WORKSPACE / name).resolve()
    if WORKSPACE not in path.parents:
        raise PermissionError(f"不允许访问：{name}")
    return path

print(safe_path("sales.txt").name)         # 输出：sales.txt
try:
    safe_path("../agent.py")
except PermissionError as error:
    print(error)                           # 输出：不允许访问：../agent.py
```

- `resolve()` 得到完整的路径，并算清其中的 `..`（表示上一级文件夹）。
- `path.parents` 是这个路径的所有上级文件夹。`WORKSPACE` 不在里面，说明文件在 `workspace` 外面。

### 第 9 步：加上 system 消息

在消息列表的最前面加一条 `system` 消息，说明模型的身份和做事的要求：

```python
SYSTEM_PROMPT = "你是一个办公助手。需要读写文件时使用工具，完成后用一句话告诉用户结论。"
messages = [
    {"role": "system", "content": SYSTEM_PROMPT},
    {"role": "user", "content": "你好"},
]
print([message["role"] for message in messages])   # 输出：['system', 'user']
```

到这里，全部内容都有了。[agent.py](agent.py) 就是第 2 到第 9 步的代码放在一起，另外多了一个 `show` 函数，用来把每一步打印出来。

现在打开 `agent.py` 从头读一遍，然后运行：

```powershell
python agent.py
```

![终端里依次显示用户的要求、两次工具请求和结果、模型的回答](../../images/terminal-agent.png)

每个"模型请求"和它下面的"工具结果"是一轮，共两轮；第三轮模型直接回答，循环结束。

输出中可以看到三轮：

| 轮次 | 模型的回复 | 程序的处理 |
|---|---|---|
| 1 | 请求 `read_file` | 读取文件，把内容加进消息列表 |
| 2 | 请求 `write_file` | 写入文件，把"已写入"加进消息列表 |
| 3 | 一段文字，没有工具请求 | 结束循环 |

### 第 10 步：换成真实的模型

怎样得到 API Key、怎样发送请求、怎样处理错误，在[准备课 2](../00b_cloud_model/README.md) 里有详细的说明。这里只看它怎样和循环连接。

`models.py` 里的 `real_model` 和 `script_model` 的输入输出完全相同，所以 `run_agent` 不用修改。它的主要代码是：

```text
request = urllib.request.Request(
    base_url + "/chat/completions",
    data=json.dumps({"model": model, "messages": messages, "tools": tools, **extra}).encode("utf-8"),
    headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"},
)
with urllib.request.urlopen(request, timeout=120) as response:
    return json.load(response)["choices"][0]["message"]
```

- `urllib.request` 是 Python 自带的发送 HTTP 请求的工具。
- `data` 是发送的内容：模型名、消息列表、工具说明，转换成 JSON，再用 `encode` 转换成字节。
- `Authorization` 用来说明身份，`key` 是厂商提供的 API Key，从环境变量读取，不写在代码里。
- `extra` 是个别厂商才有的参数，这里用来关闭百炼的思考模式。
- 返回的 JSON 里，`choices[0].message` 就是模型的回复，格式和 `script_model` 返回的一样。

按照准备课 2 设置好 API Key 后，运行 `python agent.py --real` 就会调用云端的模型，消耗你自己的额度。没有 API Key 时跳过这一步，不影响后面的学习。

## 6. 这个版本的不足

```powershell
python agent.py --crash
```

这次模型把文件名写成了 `sale.txt`，读取时报错，整个程序停止。实际上只要告诉模型文件不存在，它就有机会改正。

类似的不足还有几个，后面的课程逐个解决：

| 不足 | 在哪一课解决 |
|---|---|
| 每加一个工具，要改三处代码 | 第 2 课 |
| 工具报错，程序就停止 | 第 3 课 |
| 模型重复同一个请求，或运行中途被打断 | 第 4 课 |
| 程序关闭后，对话丢失 | 第 5 课 |
| 对话太长，超过模型的上限 | 第 6 课 |

## 7. 在 DeerFlow 中的对应

| 本课 | DeerFlow | 区别 |
|---|---|---|
| `run_agent` 的循环 | [`create_agent(...)`](https://github.com/bytedance/deer-flow/blob/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/packages/harness/deerflow/agents/factory.py#L195-L203) | 循环由 LangChain 提供，DeerFlow 负责准备模型、工具和中间件 |
| `messages` 列表 | [`ThreadState`](https://github.com/bytedance/deer-flow/blob/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/packages/harness/deerflow/agents/thread_state.py#L490-L517) | 除了消息，还保存待办、文件、沙箱等 |
| `TOOLS` 字典 | [`get_available_tools`](https://github.com/bytedance/deer-flow/blob/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/packages/harness/deerflow/tools/tools.py#L165) | 合并多个来源的工具，并按名字去重 |
| `safe_path` | [`Sandbox`](https://github.com/bytedance/deer-flow/blob/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/packages/harness/deerflow/sandbox/sandbox.py#L64) | 文件和命令操作都通过统一的接口 |
| `MAX_TURNS` | [`recursion_limit`](https://github.com/bytedance/deer-flow/blob/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/config.example.yaml#L132) | 示例配置是 100，按执行步数计算，不等于 100 轮 |
| `print` | [`agent.astream`](https://github.com/bytedance/deer-flow/blob/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/packages/harness/deerflow/runtime/runs/worker.py#L2175) | 运行过程中不断产生事件，发送给网页 |

一次请求的完整过程和对应的源码见第 3.3 节。

## 8. 填空练习

关掉 `agent.py`，打开 [practice.py](practice.py)，填写 5 个空，然后检查：

```powershell
python check.py
```

不会写时，回到第 5 节对应的步骤，看完再自己写。

## 9. 课后练习

**基础 1**：加一个工具 `list_files`，返回 workspace 里的所有文件名。要改哪几个地方？

<details><summary>答案</summary>

三处：写函数、登记到 `TOOLS`、在 `TOOL_SCHEMAS` 里加说明。

```python
def list_files():
    return "\n".join(sorted(path.name for path in WORKSPACE.iterdir()))

TOOLS = {"read_file": read_file, "write_file": write_file, "list_files": list_files}
# TOOL_SCHEMAS 里加一项：
describe("list_files", "列出所有文件名", {})
```

三处要一起改，漏掉一处就会出错。第 2 课会把它们合并成一处。

</details>

**基础 2**：把 `practice.py` 里的 `messages.append(reply)` 注释掉，再运行 `check.py`。哪些检查会失败，为什么？

<details><summary>答案</summary>

"能执行一次回复里的多个工具"会失败：第二次调用模型时，消息里只有工具结果，没有对应的请求。"没有工具请求时结束"也会失败，因为最后的回答没有保存。

</details>

**进阶**：模型可能一次读入很大的文件。给工具结果加一个长度上限，超过时截断，并告诉模型内容不完整。

<details><summary>答案</summary>

```python
def limit(text, size=2000):
    if len(text) <= size:
        return text
    return text[:size] + f"\n（内容太长，只显示前 {size} 个字符，全文共 {len(text)} 个）"
```

在保存工具结果时用 `limit(result)`。一定要写明被截断了，否则模型会以为看到的就是全部。

</details>

**读源码**：打开 [`create_agent(...)`](https://github.com/bytedance/deer-flow/blob/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/packages/harness/deerflow/agents/factory.py#L195-L203)，它收了哪些参数？分别对应最小版里的什么？

<details><summary>提示</summary>

对照第 7 节的表格：模型、工具、系统提示词都能在 `agent.py` 里找到。中间件在第 3 课实现，状态在第 5 课实现，它们的作用见第 3.2 节。

</details>

## 10. 自测

不看代码，试着回答：

1. 去掉 `messages.append(reply)`，会出什么问题？
2. 为什么需要 `tool_call_id`？
3. 循环由谁决定结束？还有什么保险？
4. 工具报错时，为什么不该直接让程序崩溃？

<details><summary>答案</summary>

1. 模型看到没有请求的结果，很多接口会报错；它也不知道自己刚才做过什么。
2. 一次可能请求多个工具，要靠它说明每个结果对应哪次请求。
3. 模型不再请求工具时结束。保险是 `MAX_TURNS`。
4. 很多错误模型自己能改正，例如文件名写错。把错误告诉它，比整个任务失败好。

</details>

下一课：[工具与沙箱](../02_tools_sandbox/README.md)
