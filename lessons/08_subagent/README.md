# 第 8 课：子 agent

本课顺序：背景 → 基础知识 → 相关语法 → 一步步实现 → 对照 DeerFlow → 练习。

第 3、4 节的代码可以依次复制到同一个文件里运行，例如在本课文件夹新建 `try.py`。

## 1. 背景

### 1.1 为什么需要多个 agent

2025 年 6 月 13 日，Anthropic [介绍了他们的多 agent 调研系统](https://www.anthropic.com/engineering/multi-agent-research-system)：一个主 agent 负责制定计划，多个子 agent 同时搜索不同的方向，最后由主 agent 汇总。文章里有两个数字值得注意：

- 在他们内部的调研测试中，多 agent 系统的成绩比单个 agent 高 90.2%。
- 多 agent 系统使用的 token 大约是普通聊天的 15 倍。

也就是说，它有时效果更好，但费用也高得多。所以子 agent 适合价值较高、并且能够分成几份独立进行的任务，而不是每个任务都用。

### 1.2 本课要解决的问题

假设任务是比较 5 家公司的财报。如果只用一个 agent：

- 5 份财报的内容都要进入它的消息列表，长度很快达到上限，而最后需要的只是每家公司的几个数字；
- 只能一份一份地读，时间较长。

这 5 份财报互相没有关系，可以分给 5 个 agent 分别阅读，每个只汇报结论。负责分配任务的叫主 agent，被分配的叫子 agent。

## 2. 基础知识

### 2.1 上下文隔离

每个子 agent 有自己的消息列表，从空白开始。它看不到主 agent 的对话，主 agent 也看不到它的中间过程，只收到最后的结论。这叫上下文隔离。

因为子 agent 看不到主对话，所以任务说明必须写完整，包括背景、要求和文件路径。

### 2.2 并行和线程

程序默认一次只做一件事。线程可以让程序同时进行多件事，适合需要等待的工作，例如等待网络返回。调用模型的大部分时间都在等待，所以适合用线程。

线程池是一组准备好的线程，把任务交给它，由空闲的线程执行。

### 2.3 什么时候适合使用

适合：

- 几项工作互相独立，可以同时进行；
- 中间内容很多，但只需要结论。

不适合：

- 后一步依赖前一步的结果；
- 工作很小，写任务说明比直接做还麻烦。

每个子 agent 都要单独调用模型，会增加费用，所以不是任务复杂就应该使用。

## 3. 相关语法

### 3.1 线程池

```python
import time
from concurrent.futures import ThreadPoolExecutor

def work(name):
    time.sleep(0.2)
    return f"{name} 完成"

started = time.time()
with ThreadPoolExecutor(max_workers=8) as pool:
    results = list(pool.map(work, ["甲", "乙", "丙"]))

print(results)                         # 输出：['甲 完成', '乙 完成', '丙 完成']
print(time.time() - started < 0.5)     # 输出：True
```

- 三项各需要 0.2 秒，同时进行，总时间约 0.2 秒。
- `pool.map` 返回结果的顺序和输入相同，和谁先完成无关。
- `with` 结束时，会等待所有任务完成并关闭线程池。

### 3.2 `Event` 在线程之间传递信号

```python
import threading

cancel = threading.Event()
print(cancel.is_set())                 # 输出：False
cancel.set()
print(cancel.is_set())                 # 输出：True
```

一个线程调用 `set()`，其他线程用 `is_set()` 就能知道，适合用来通知"请停止"。

### 3.3 在函数里定义函数

```python
def make_greeter(word):
    def greet(name):
        return f"{word}，{name}"       # 可以使用外层的 word
    return greet

hello = make_greeter("你好")
print(hello("小明"))                   # 输出：你好，小明
```

内层函数会记住外层的变量，这叫闭包。本课创建 `task` 工具时用到它：模型和工具列表由外层函数提供，不需要写在工具的参数里。

## 4. 一步步实现

为了专注于结构，这里用一个简化的 `run_agent` 代替完整的 agent：它返回自己的消息列表。

```python
def run_agent(prompt):
    messages = [{"role": "user", "content": prompt}]
    messages.append({"role": "tool", "content": "很长的财报内容" * 100})
    messages.append({"role": "assistant", "content": f"{prompt}：营收增长"})
    return messages
```

### 第 1 步：在一个 agent 里再运行一个 agent

```python
def task(prompt):
    child_messages = run_agent(prompt)            # 子 agent 从空白的消息列表开始
    return child_messages[-1]["content"]          # 只返回最后的结论

print(task("甲公司"))                              # 输出：甲公司：营收增长
```

对主 agent 来说，`task` 是一个普通的工具：传入任务说明，得到一段文字。子 agent 使用的还是第 1 课的循环，没有新的机制。

### 第 2 步：同时运行多个

```python
with ThreadPoolExecutor(max_workers=8) as pool:
    print(list(pool.map(task, ["甲公司", "乙公司"])))   # 输出：['甲公司：营收增长', '乙公司：营收增长']
```

循环执行工具时统一使用线程池，所以普通的工具也能同时执行。这段代码在 [agent.py](../../minideer/agent.py) 里。

### 第 3 步：去掉不能给子 agent 的工具

```python
NOT_FOR_CHILD = {"task", "ask_clarification"}

def pick_child_tools(names):
    return [name for name in names if name not in NOT_FOR_CHILD]

print(pick_child_tools(["read_file", "task", "ask_clarification"]))   # 输出：['read_file']
```

- 去掉 `task`：否则子 agent 可以继续创建子 agent，层数没有限制。
- 去掉 `ask_clarification`：子 agent 不直接面对用户，提问得不到回答。

### 第 4 步：确定共享的内容

| 内容 | 是否共享 | 原因 |
|---|---|---|
| 消息列表 | 否 | 上下文隔离 |
| 中间件 | 否，每次新建 | 有的中间件会保存数据，共用会互相影响 |
| 沙箱 | 是 | 子 agent 写的文件，主 agent 要能读取 |
| 取消信号 | 是 | 主 agent 取消时，子 agent 也要停止 |

实际代码中的 `run_child` 就是按这张表写的：

```text
child = Agent(model, pick_child_tools(tools), middlewares, CHILD_PROMPT, max_turns)
result = child.run(prompt, sandbox=ctx.sandbox, cancel=ctx.cancel)
```

### 第 5 步：限制数量

```python
def limit_calls(names, allowed):
    kept = []
    for name in names:
        if name == "task":
            if allowed <= 0:
                continue                          # 超过数量，不保留
            allowed -= 1
        kept.append(name)
    return kept

print(limit_calls(["task", "read_file", "task", "task"], allowed=2))   # 输出：['task', 'read_file', 'task']
```

在提示词里写"最多 3 个"，模型不一定遵守，所以要在代码里限制。`SubagentLimitMiddleware` 在 `after_model` 里去掉多余的请求：每次最多 3 个，一次运行总共最多 6 个。

完整代码在 [subagent.py](../../minideer/subagent.py)。

### 查看完整效果

```mermaid
flowchart TD
    M[主 agent] -- 任务说明 A --> A[子 agent 1<br/>独立的消息列表]
    M -- 任务说明 B --> B[子 agent 2<br/>独立的消息列表]
    A -- 结论 --> M
    B -- 结论 --> M
    A <--> F[(共享的沙箱)]
    B <--> F
```

```powershell
cd lessons/08_subagent
```

```powershell
python demo.py
```

![终端里显示主 agent 的全部消息、最大长度和总用时](../../images/terminal-subagent.png)

演示中两个子 agent 各读一篇约 2000 字的资料，每篇需要 0.5 秒。结果显示：主 agent 的消息最长只有 300 多个字符，总时间约 0.5 秒。

## 5. 在 DeerFlow 中的对应

| 本课 | DeerFlow | 区别 |
|---|---|---|
| `run_child` | [再次调用 `create_agent`](https://github.com/bytedance/deer-flow/blob/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/packages/harness/deerflow/subagents/executor.py#L1439-L1449) | 做法相同 |
| `task` 工具 | [`task_tool`](https://github.com/bytedance/deer-flow/blob/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/packages/harness/deerflow/tools/builtins/task_tool.py#L941) | 可以选择不同类型的子 agent。默认和主对话隔离，也可以改成带上一份主对话的快照 |
| `pick_child_tools` | [`_filter_tools`](https://github.com/bytedance/deer-flow/blob/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/packages/harness/deerflow/subagents/executor.py#L959) | 支持允许名单和禁止名单 |
| `CHILD_PROMPT` | [通用子 agent](https://github.com/bytedance/deer-flow/blob/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/packages/harness/deerflow/subagents/builtins/general_purpose.py) | 同样禁用 `task` 和提问，要求汇报结果、路径和遇到的问题；最多 150 轮 |
| `limit_calls` | [SubagentLimit](https://github.com/bytedance/deer-flow/blob/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/packages/harness/deerflow/agents/middlewares/subagent_limit_middleware.py#L136-L222) | 默认值相同：每次 3 个，总共 6 个 |

## 6. 填空练习

打开 [practice.py](practice.py)，填 5 个空，然后运行：

```powershell
python check.py
```

## 7. 课后练习

**基础**：下面哪些适合交给子 agent？

1. 比较 5 家公司的财报，每家一份长文件。
2. 先查汇率，再用汇率换算金额。
3. 修改报告里的一个错别字。

<details><summary>答案</summary>

只有第 1 个适合：可以并行，而且中间内容很多。第 2 个的步骤互相依赖，第 3 个太小，写任务说明比直接做更麻烦。

</details>

**进阶**：本课有一个缺陷。如果子任务总数已经用完，而模型的回复里只有 `task` 请求，全部去掉后运行就结束了，用户只看到"数量超过上限"。怎么让模型用已有的结果给出回答？

<details><summary>答案</summary>

不去掉请求，而是拒绝执行，把原因作为工具结果告诉模型：

```python
class SoftSubagentLimit(SubagentLimitMiddleware):
    def after_model(self, ctx):
        calls = ctx.state["messages"][-1].get("tool_calls") or []
        tasks = [call for call in calls if call["function"]["name"] == "task"]
        used = ctx.run.get("task_count", 0)
        allowed = max(0, min(self.max_concurrent, self.max_total - used))
        ctx.run["task_count"] = used + len(tasks[:allowed])
        ctx.run["blocked"] = {call["id"] for call in tasks[allowed:]}

    def wrap_tool_call(self, request, handler):
        if request.call["id"] in request.ctx.run.get("blocked", set()):
            return Command("Error: 子任务数量已达上限，请根据已有的结果直接回答。")
        return handler(request)
```

DeerFlow 用另一种办法：去掉请求后，由 [SubagentLimitWrapUpMiddleware](https://github.com/bytedance/deer-flow/blob/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/packages/harness/deerflow/agents/middlewares/subagent_limit_middleware.py#L272) 再调用一次模型来收尾。

</details>

**读源码**：看[通用子 agent](https://github.com/bytedance/deer-flow/blob/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/packages/harness/deerflow/subagents/builtins/general_purpose.py) 的 `description`。它说什么情况下不该使用？

<details><summary>答案</summary>

不要只因为任务复杂、步骤多就用，也不要在会重复调查，或几个子 agent 的改动会互相影响时用。

</details>

## 8. 自测

1. 子 agent 和主 agent 共享什么，不共享什么？
2. 为什么子 agent 不能有 `task` 工具？
3. 为什么数量限制要写在代码里？

<details><summary>答案</summary>

1. 共享文件和取消信号，不共享对话。
2. 会无限派生。
3. 模型不一定遵守提示词。

</details>

下一课：[服务层](../09_gateway/README.md)
