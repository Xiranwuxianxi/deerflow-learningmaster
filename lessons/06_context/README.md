# 第 6 课：上下文

本课顺序：背景 → 基础知识 → 相关语法 → 一步步实现 → 对照 DeerFlow → 练习。

第 3、4 节的代码可以依次复制到同一个文件里运行，例如在本课文件夹新建 `try.py`。

## 1. 背景

### 1.1 上下文窗口的变化

模型一次能接收的内容有上限，叫**上下文窗口**。这个上限增长得很快。2023 年 6 月，OpenAI [发布了 gpt-3.5-turbo 的 16k 版本](https://openai.com/index/function-calling-and-other-api-updates/)，上限约 16000 个 token，是原来的 4 倍，在当时已经算很长。现在很多模型可以接收 100 万个 token，例如准备课 2 使用的 `qwen3.8-flash`。

窗口变大以后，还需要控制长度吗？需要。2023 年 7 月的论文 [Lost in the Middle](https://arxiv.org/abs/2307.03172) 做了实验：把答案放在一段长内容的不同位置，让模型回答问题。答案在开头或结尾时，模型做得较好；在中间时，正确率明显下降。这项实验使用的是当时的模型，新的模型有改进，但"能接收"和"能用好"仍然是两回事。

而且内容越长，费用越高，回答也越慢。

### 1.2 本课要解决的问题

第 1 课讲过，模型不记得上一次调用，每次都要重新发送全部消息。对话越长，每次发送的内容越多。例如运行到第 50 轮时，前 49 轮的内容又要重新发一遍。这会带来三个问题：

- 费用增加，因为模型按处理的文字量收费；
- 总量会超过模型能接收的上限，调用失败；
- 内容过多时，模型可能忽略其中的重点。

所以需要控制每次发给模型的内容。

## 2. 基础知识

### 2.1 token

模型处理文字的单位是 token，一个 token 通常相当于一个汉字左右，或几个英文字母。费用和长度上限都按 token 计算。不同模型的划分方法不同，准确计算需要模型自己的工具。

本课用字符数估算，一个字符算一个 token。中文比较接近，英文会估得偏多，结果是提前压缩，不会超过上限。

### 2.2 上下文窗口

一次调用中，发送的内容加上回复的总长度有一个上限，叫上下文窗口。

### 2.3 压缩

把较早的消息交给模型写成一段摘要，用摘要代替这些消息，最近的几条消息保留原文。这样总长度就能控制在一定范围内。代价是会丢失一些细节，而且写摘要也要调用一次模型。

### 2.4 前缀缓存

很多模型服务会缓存相同的开头。如果这次发送的内容和上次的开头完全一样，这部分处理得更快，费用也更低。开头只要有一处不同，从那里往后的缓存都不能使用。

所以，不变的内容要放在最前面，会变的内容放在后面。

## 3. 相关语法

### 3.1 切片

```python
items = [0, 1, 2, 3, 4]
print(items[:2])          # 输出：[0, 1]
print(items[2:])          # 输出：[2, 3, 4]
print(items[-2:])         # 输出：[3, 4]
```

`[:n]` 表示前 n 项，`[n:]` 表示从第 n 项到最后，负数表示从末尾数起。

### 3.2 对列表求和

```python
messages = [{"content": "你好"}, {"content": None}]
print(sum(len(m["content"] or "") for m in messages))   # 输出：2
```

`m["content"] or ""`：内容为 `None` 时使用空字符串，避免 `len(None)` 报错。

### 3.3 带条件的循环

```python
n = 5
while n > 0 and n % 2 == 1:
    n -= 1
print(n)                  # 输出：4
```

两个条件都成立时才继续执行。

## 4. 一步步实现

先准备一段对话作为例子：

```python
messages = [
    {"role": "user", "content": "读完两页资料，然后总结"},
    {"role": "assistant", "content": None, "tool_calls": ["读第 1 页"]},
    {"role": "tool", "content": "第一页内容" * 20},
    {"role": "assistant", "content": None, "tool_calls": ["读第 2 页"]},
    {"role": "tool", "content": "第二页内容" * 20},
    {"role": "assistant", "content": "已读完"},
]
```

### 第 1 步：估算长度

```python
def estimate(messages):
    return sum(len(m.get("content") or "") for m in messages)

print(estimate(messages))             # 输出：214
```

超过设定的值时才压缩，对话短的时候不需要。

### 第 2 步：保留最后几条

```python
keep = 2
print([m["role"] for m in messages[-keep:]])     # 输出：['tool', 'assistant']
```

这里出现了问题：保留部分的第一条是工具结果，而它对应的请求被删掉了。第 4 课讲过，请求和结果必须配对，否则接口会报错。

### 第 3 步：调整切分的位置

```python
def find_cutoff(messages, keep):
    start = max(0, len(messages) - keep)
    while start > 0 and messages[start]["role"] == "tool":
        start -= 1
    return start

cutoff = find_cutoff(messages, 2)
print(cutoff, [m["role"] for m in messages[cutoff:]])   # 输出：3 ['assistant', 'tool', 'assistant']
```

如果切分点是工具结果，就往前移，直到把请求也包括进来。`max(0, ...)` 防止消息不够多时得到负数。

### 第 4 步：生成摘要

```python
def fake_model(messages, tools):
    return {"role": "assistant", "content": "用户要求读完两页资料后总结，第 1 页已读。"}

def compact(messages, summary, model, keep):
    cutoff = find_cutoff(messages, keep)
    if cutoff == 0:
        return messages, summary
    source = f"已有摘要：{summary or '无'}\n新的对话：{messages[:cutoff]}"
    reply = model([{"role": "system", "content": "把对话压缩成摘要"}, {"role": "user", "content": source}], [])
    return messages[cutoff:], reply["content"]

messages, summary = compact(messages, "", fake_model, keep=2)
print(len(messages), summary)         # 输出：3 用户要求读完两页资料后总结，第 1 页已读。
```

`source` 里包含"已有摘要"。对话继续变长时会再次压缩，如果不带上第一次的摘要，最早的内容，例如用户的目标，就会彻底丢失。

### 第 5 步：处理失败的情况

写摘要也是一次模型调用，可能失败，也可能返回空内容。这时应该保持原来的消息不变，下一轮再试：

```python
def safe_compact(messages, summary, model, keep):
    try:
        new_messages, new_summary = compact(messages, summary, model, keep)
    except Exception:
        return messages, summary          # 调用失败，保持不变
    if not new_summary:
        return messages, summary          # 摘要是空的，保持不变
    return new_messages, new_summary

def broken_model(messages, tools):
    raise RuntimeError("网络超时")

print(safe_compact(messages, summary, broken_model, keep=1) == (messages, summary))   # 输出：True
```

压缩是为了节省，不能因为它失败而让整个任务停止。

### 第 6 步：确定摘要和日期放在哪里

摘要保存在状态的 `summary` 字段，不写进 `messages`。这样 `messages` 里始终只有真实的对话，不会把摘要误当成用户说的话。

模型不知道今天的日期，也需要告诉它。如果写进 system prompt，日期一变，开头就变了，缓存全部失效。所以日期放在 system prompt 之后，在对话开始时生成一次，之后保持不变。

每次调用模型时，按这个顺序组成要发送的内容：

```python
from datetime import date

def build_request(system_prompt, reminder, summary, messages):
    request = [{"role": "system", "content": system_prompt}]
    request.append({"role": "user", "content": reminder})
    if summary:
        request.append({"role": "user", "content": f"更早对话的摘要：{summary}"})
    return request + messages

reminder = f"今天是 {date.today().isoformat()}。"
request = build_request("你是一个助手。", reminder, summary, messages)
print([m["role"] for m in request])       # 输出：['system', 'user', 'user', 'assistant', 'tool', 'assistant']
print(len(messages))                      # 输出：3
```

发送的内容有 6 条，保存的 `messages` 仍然是 3 条。

### 第 7 步：写成中间件

完整代码在 [context.py](../../minideer/context.py)，分成两个中间件：

| 中间件 | 钩子 | 做什么 |
|---|---|---|
| `SummarizationMiddleware` | `before_model` | 判断是否需要压缩，写摘要，用第 5 课的 `Overwrite` 替换消息列表 |
| | `wrap_model_call` | 发送前加上摘要 |
| `DynamicContextMiddleware` | `before_agent` | 对话开始时生成日期和记忆，存入 `reminder` 字段 |
| | `wrap_model_call` | 发送前加上日期和记忆 |

压缩放在 `before_model`，因为它要修改保存的状态；加上摘要和日期放在 `wrap_model_call`，因为它们只影响这一次发送的内容。

### 查看完整效果

```mermaid
flowchart LR
    subgraph 压缩前
        A1[较早的消息] --- A2[最近的消息]
    end
    A1 -- 调用模型 --> S[摘要]
    subgraph 压缩后发给模型的内容
        P[system prompt] --- D[日期和记忆] --- S2[摘要] --- B2[最近的消息]
    end
    S --> S2
    A2 -- 不变 --> B2
```

```powershell
cd lessons/06_context
```

```powershell
python demo.py
```

演示中模型要读 8 页资料，表格列出每一轮发送的字符数。不压缩时一直增加，压缩后保持在一千以内。演示里的摘要很短，实际的摘要会更长；写摘要读入的内容也单独列了出来，计算费用时要加上。

## 5. 在 DeerFlow 中的对应

| 本课 | DeerFlow | 区别 |
|---|---|---|
| 触发条件 | [示例配置](https://github.com/bytedance/deer-flow/blob/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/config.example.yaml#L2598) | 同样是 32000 token 触发、保留 10 条。还能按消息条数，或按模型上限的比例触发 |
| 替换旧消息 | [`_maybe_summarize`](https://github.com/bytedance/deer-flow/blob/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/packages/harness/deerflow/agents/middlewares/summarization_middleware.py#L1192-L1203) | 先提交 `RemoveMessage` 清空，再放回保留的消息，相当于本课的 `Overwrite` |
| 摘要的存放 | 同一段代码里的 `summary_text` | 同样是单独的状态字段 |
| 日期和记忆 | [DynamicContext](https://github.com/bytedance/deer-flow/blob/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/packages/harness/deerflow/agents/middlewares/dynamic_context_middleware.py#L1-L39) | 同样为了缓存而保持 system prompt 不变。对话跨过午夜时，会补发一条新日期 |

## 6. 填空练习

打开 [practice.py](practice.py)，填 4 个空，然后运行：

```powershell
python check.py
```

## 7. 课后练习

**基础**：在 `demo.py` 里把 `trigger` 改成 500，再改成 3000，看压缩次数和总长度怎么变。触发得越早越好吗？

<details><summary>答案</summary>

不是。触发得越早，每轮发送的内容越少，但压缩次数更多：写摘要要花钱，每次压缩都会丢细节，还会让缓存失效。要在两者之间选一个平衡点。

</details>

**进阶 1**：一个工具返回了 10 万字，还没轮到压缩就已经超过上限。写一个中间件：结果太长时，全文存进文件，只把开头交给模型。

<details><summary>答案</summary>

```python
from dataclasses import replace

class ToolOutputBudgetMiddleware(Middleware):
    def __init__(self, limit=2000):
        self.limit = limit

    def wrap_tool_call(self, request, handler):
        result = handler(request)
        command = result if isinstance(result, Command) else Command(str(result))
        if len(command.content) <= self.limit or request.name == "read_file":
            return command
        path = f"/workspace/outputs/{request.call['id']}.txt"
        request.ctx.sandbox.write(path, command.content)
        short = f"{command.content[:self.limit]}\n（内容太长，全文共 {len(command.content)} 个字符，已存到 {path}）"
        return replace(command, content=short)
```

`read_file` 要排除，否则模型去读全文，又会被截断。更好的做法是配合第 2 课练习里的 `read_lines` 分段读。DeerFlow 有专门的 [tool_output_budget_middleware.py](https://github.com/bytedance/deer-flow/blob/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/packages/harness/deerflow/agents/middlewares/tool_output_budget_middleware.py) 处理这个问题。

</details>

**进阶 2**：本课的日期只在对话开始时生成一次。用户第二天接着聊，模型会以为还是昨天。怎么改才不影响缓存？

<details><summary>答案</summary>

不要修改最前面的提醒，那会让后面的缓存全部失效。在状态里记下上次告诉模型的日期，发现变了，就在最新的消息前面补一条"今天是……"，并存盘。DeerFlow 就是这样做的，见 [DynamicContext 的说明](https://github.com/bytedance/deer-flow/blob/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/packages/harness/deerflow/agents/middlewares/dynamic_context_middleware.py#L1-L39)。

</details>

**读源码**：看[摘要的示例配置](https://github.com/bytedance/deer-flow/blob/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/config.example.yaml#L2598)。`trigger` 里列出多个条件时，是全部满足才触发，还是满足一个就触发？

<details><summary>答案</summary>

满足任意一个就触发。注释里写的是 "ANY threshold is met (OR logic)"。

</details>

## 8. 自测

1. 切分点为什么不能是工具结果？
2. 第二次压缩为什么要带上第一次的摘要？
3. 把今天的日期写进 system prompt，有什么坏处？

<details><summary>答案</summary>

1. 它的请求会被切掉，留下没有请求的结果，接口会报错。
2. 否则第一次压缩掉的内容会彻底丢失。
3. 日期一变，开头就变了，缓存全部失效。

</details>

下一课：[Skills 与记忆](../07_skills_memory/README.md)
