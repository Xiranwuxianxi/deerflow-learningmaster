# 第 4 课：防护

本课顺序：背景 → 基础知识 → 相关语法 → 一步步实现 → 对照 DeerFlow → 练习。

第 3、4 节的代码可以依次复制到同一个文件里运行，例如在本课文件夹新建 `try.py`。

## 1. 背景

### 1.1 模型为什么会出现意外

普通的程序，相同的输入得到相同的输出。大语言模型不同：它根据概率一个词一个词地生成内容，所以同样的问题，每次的回答可能不同，也可能出错。写 agent 时，不能假设模型总是正确的，要提前准备好出错时怎么办。

信息不足是其中一种情况。下面是 [DeerFlow 官网的演示对话](https://deerflow.tech/workspace/chats/21cfea46-34bd-4aa6-9e1f-3009452fbeb9)，用户的要求是"向 12 岁的男孩解释什么是 MOE"：

![DeerFlow 停下来提问，并给出三个选项](../../images/deerflow-ask.png)

MOE 有多个意思：动画人物的名字、教育部的缩写，等等。模型没有直接猜，而是使用 `ask_clarification` 工具提问，给出了三个选项。用户回答"和 AI 模型有关的那个"，原来说的是一种模型结构，模型最初猜测的动画人物并不对。如果当时没有提问，后面的工作就全部白做了。

本课会实现同样的功能。

### 1.2 本课要解决的问题

第 3 课处理了工具报错。实际运行中还有三种常见的情况：

1. **重复请求。** 模型有时会一直请求同一个工具、同样的参数。每一轮都要付费，只靠轮数上限会浪费很多次调用。
2. **运行中断。** 模型刚发出工具请求，程序就被关闭。历史里留下一个没有结果的请求，下次继续对话时，很多接口会拒绝。
3. **信息不足。** 用户说"写季度报告"，没有说明哪个季度。如果模型不能提问，就只能猜测。

本课为每种情况写一个中间件。

## 2. 基础知识

### 2.1 工具请求和结果必须配对

接口对消息的顺序有要求：带有 `tool_calls` 的消息后面，必须紧跟每个请求的结果，中间不能有其他消息。

```text
正确：assistant（请求 a、b） → tool（a 的结果） → tool（b 的结果） → user
错误：assistant（请求 a、b） → tool（a 的结果） → user            缺少 b 的结果
错误：assistant（请求 a） → user → tool（a 的结果）               中间插入了其他消息
```

本课有两处设计和这条规则有关。

### 2.2 怎样判断"重复"

工具名相同、参数也相同，就算重复。只看工具名不够，因为连续读取多个不同的文件是正常的。

### 2.3 暂停和继续

向用户提问时，循环要停下来等待回答。由于全部信息都在消息列表里，"暂停"只需要结束这次运行；用户回答后，把回答加进消息列表，再运行一次，就是"继续"。

## 3. 相关语法

### 3.1 排序后再比较

```python
import json

a = json.dumps({"x": 1, "y": 2}, sort_keys=True)
b = json.dumps({"y": 2, "x": 1}, sort_keys=True)
print(a == b)                         # 输出：True
print("|".join(sorted(["b", "a"])))   # 输出：a|b
```

`sort_keys=True` 按键名排序，所以书写顺序不同的字典得到相同的字符串。`"|".join(列表)` 用 `|` 把列表连成一个字符串。

### 3.2 用 `Counter` 计数

```python
from collections import Counter

counts = Counter()
counts["读文件"] += 1
counts["读文件"] += 1
print(counts["读文件"], counts["写文件"])   # 输出：2 0
```

`Counter` 是一种字典，没有的键默认为 0。

### 3.3 复制字典并修改其中几项

```python
old = {"id": "1", "content": "原内容"}
new = {**old, "content": "新内容"}
print(new)                            # 输出：{'id': '1', 'content': '新内容'}
print(old["content"])                 # 输出：原内容
```

`{**old, ...}` 先放入 `old` 的全部内容，再用后面的值覆盖。原字典不变。

### 3.4 字典推导式

```python
results = [{"tool_call_id": "a", "content": "甲"}, {"tool_call_id": "b", "content": "乙"}]
table = {item["tool_call_id"]: item for item in results}
print(table["b"]["content"])          # 输出：乙
print(table.get("c", "没有"))         # 输出：没有
```

把列表变成字典，之后可以按编号直接查找。

## 4. 一步步实现

### 第一部分：停止重复请求

**第 1 步：把工具请求变成一个字符串**

```python
def fingerprint(calls):
    parts = []
    for call in calls:
        function = call["function"]
        args = json.dumps(json.loads(function["arguments"]), sort_keys=True)
        parts.append(f"{function['name']}:{args}")
    return "|".join(sorted(parts))

call = {"id": "1", "function": {"name": "check", "arguments": '{"job": "A"}'}}
print(fingerprint([call]))            # 输出：check:{"job": "A"}
```

内容相同的请求得到相同的字符串，这种字符串叫指纹。比较指纹就能知道是否重复。

**第 2 步：计数，达到上限时停止**

```python
counts = Counter()

def check_reply(message, limit=3):
    if not message.get("tool_calls"):
        return message
    key = fingerprint(message["tool_calls"])
    counts[key] += 1
    if counts[key] >= limit:
        return {**message, "content": "检测到重复调用，已停止。", "tool_calls": None}
    return message

reply = {"role": "assistant", "content": None, "tool_calls": [call]}
for _ in range(3):
    print(bool(check_reply(reply)["tool_calls"]))
# 输出：True
# 输出：True
# 输出：False
```

达到上限时，去掉回复里的工具请求。第 1 课的规则是"没有工具请求就结束"，所以循环会正常结束，不需要另外写退出的代码。

**第 3 步：停止之前先提醒**

直接停止，任务就没有完成。更好的做法是在第 3 次重复时提醒模型换一种方法，第 5 次再停止。

提醒不能马上加进消息列表。此时工具还没有执行，加进去就会出现在请求和结果之间，违反 2.1 的规则。所以先把提醒存起来，等下一次调用模型时，再加到消息的最后：

```python
counts = Counter()
run = {}                                          # 只在这一次运行中使用的字典

def after_model(message, warn=3):
    key = fingerprint(message["tool_calls"])
    counts[key] += 1
    if counts[key] == warn:
        run["loop_warning"] = "你在重复同一个调用，请换一种做法。"

def before_send(messages):
    warning = run.pop("loop_warning", None)       # 取出并删除；没有时得到 None
    if warning:
        return messages + [{"role": "user", "content": warning}]
    return messages

result = {"role": "tool", "tool_call_id": "1", "content": "还在处理"}
for _ in range(4):
    after_model(reply)
    print([m["role"] for m in before_send([reply, result])])
# 输出：['assistant', 'tool']
# 输出：['assistant', 'tool']
# 输出：['assistant', 'tool', 'user']
# 输出：['assistant', 'tool']
```

第 3 次时，提醒出现在工具结果之后，顺序正确，而且只提醒一次。`messages + [...]` 得到一个新的列表，保存的历史里没有这条提醒。

在完整代码里，这两个函数分别是中间件的 `after_model` 和 `wrap_model_call`，`run` 是 `ctx.run`。

### 第二部分：修复中断的历史

```python
def repair(messages):
    results = {m["tool_call_id"]: m for m in messages if m["role"] == "tool"}
    fixed = []
    for message in messages:
        if message["role"] == "tool":
            continue                                  # 结果统一放到对应的请求后面
        fixed.append(message)
        for call in message.get("tool_calls") or []:
            missing = {"role": "tool", "tool_call_id": call["id"], "content": "Error: 调用被中断，没有结果。"}
            fixed.append(results.get(call["id"], missing))
    return fixed

broken = [{"role": "user"}, reply, {"role": "user"}]
print([m["role"] for m in repair(broken)])  # 输出：['user', 'assistant', 'tool', 'user']
```

过程分三步：先把所有结果按编号放进字典；再逐条处理消息，每个请求后面放上它的结果；找不到结果时，补一条错误消息。`or []` 用来处理 `tool_calls` 为 `None` 的情况。

### 第三部分：向用户提问

**第 1 步：让工具能够结束运行**

普通工具返回一段文字，循环会继续。提问之后要停下来，所以需要一种返回值，除了文字，还能说明"到这里结束"：

```python
class Command:
    def __init__(self, content, end=False):
        self.content = content
        self.end = end
```

循环执行完工具后检查 `end`，如果是 `True`，就结束这次运行。

**第 2 步：拦下提问**

提供一个工具 `ask_clarification`，模型需要提问时就请求它。这个工具不会真正执行，由中间件拦下：

```python
def wrap_tool_call(request, handler):
    if request["name"] != "ask_clarification":
        return handler(request)                   # 其他工具照常执行
    return Command(request["args"]["question"], end=True)

command = wrap_tool_call({"name": "ask_clarification", "args": {"question": "要哪个季度？"}}, None)
print(command.content, command.end)               # 输出：要哪个季度？ True
```

问题作为工具结果保存在历史里。用户回答后，回答作为新的 `user` 消息加入，再次运行，模型就能看到完整的问答。

**第 3 步：去掉同时发出的其他请求**

模型可能在一次回复里同时请求"提问"和"付款"。用户还没有回答，不能先付款，所以在执行工具之前，只保留提问：

```python
def keep_question(calls):
    asks = [call for call in calls if call["name"] == "ask_clarification"]
    if asks:
        return asks[:1]
    return calls

print(keep_question([{"name": "pay"}, {"name": "ask_clarification"}]))   # 输出：[{'name': 'ask_clarification'}]
print(keep_question([{"name": "pay"}]))                                  # 输出：[{'name': 'pay'}]
```

这一步写在 `after_model` 里，因为它发生在模型回复之后、执行工具之前。

三部分的完整代码在 [guards.py](../../minideer/guards.py)，每个部分是一个中间件类。

下面是本课程的参考实现在网页里的效果（网页在第 9 课实现，这里使用的是模拟的模型）。左上角的状态是"等待你的回答"，运行已经结束，用户回答后再继续：

![网页显示 agent 询问要写哪个季度的报告](../../images/web-ask.png)

### 查看完整效果

```mermaid
flowchart TD
    M[模型回复] --> C{是否向用户提问}
    C -- 是 --> Q[只保留提问<br/>结束本次运行，等待回答]
    C -- 否 --> L{同样的请求<br/>出现第几次}
    L -- 第 3 次 --> W[记下提醒<br/>下次调用模型时加上]
    L -- 第 5 次 --> X[去掉工具请求<br/>循环结束]
    L -- 其他 --> T[执行工具]
    W --> T
```

```powershell
cd lessons/04_guards
```

```powershell
python demo.py
```

演示中的模型一直查询同一个任务。不加防护时执行 20 次，达到轮数上限；加上防护后执行 4 次就停止。

## 5. 在 DeerFlow 中的对应

| 本课 | DeerFlow | 区别 |
|---|---|---|
| `LoopDetectionMiddleware` | [说明](https://github.com/bytedance/deer-flow/blob/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/packages/harness/deerflow/agents/middlewares/loop_detection_middleware.py#L1-L45)、[指纹](https://github.com/bytedance/deer-flow/blob/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/packages/harness/deerflow/agents/middlewares/loop_detection_middleware.py#L275-L293)、[处理](https://github.com/bytedance/deer-flow/blob/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/packages/harness/deerflow/agents/middlewares/loop_detection_middleware.py#L1732-L1782) | 默认同样是 3 次提醒、5 次停止。它只看最近一段（滑动窗口），还会比较工具结果：结果有变化，就分开计数 |
| `repair` | [DanglingToolCall](https://github.com/bytedance/deer-flow/blob/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/packages/harness/deerflow/agents/middlewares/dangling_tool_call_middleware.py#L1-L19) | 同样在 `wrap_model_call` 里做，还会清理格式不对的工具名和参数 |
| `ClarificationMiddleware` | [去掉并行调用](https://github.com/bytedance/deer-flow/blob/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/packages/harness/deerflow/agents/middlewares/clarification_middleware.py#L428)、[拦截](https://github.com/bytedance/deer-flow/blob/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/packages/harness/deerflow/agents/middlewares/clarification_middleware.py#L507-L579) | 做法相同 |

## 6. 填空练习

打开 [practice.py](practice.py)，填 5 个空，然后运行：

```powershell
python check.py
```

## 7. 课后练习

**基础**：模型交替做两个调用：A、B、A、B……本课的代码能发现吗？第几次停下？

<details><summary>答案</summary>

能。计数是累计的，不要求连续。A 是第 1、3、5、7、9 次调用，第 9 次时 A 累计到 5，停下。

</details>

**进阶**：模型每隔一会儿查一次"任务完成了吗"，参数完全一样，但结果从 10% 变到 90%。这不是死循环，本课的代码却会误判。怎么改？

<details><summary>答案</summary>

同一个调用的结果和上次不同，就说明有进展，重新计数：

```python
def last_result(messages, key):
    """往前找最近一次相同的调用，返回它的结果。"""
    for i in range(len(messages) - 1, -1, -1):
        calls = messages[i].get("tool_calls")
        if calls and fingerprint(calls) == key:
            return [m["content"] for m in messages[i + 1:i + 1 + len(calls)]]
    return None

class ResultAwareLoopDetection(LoopDetectionMiddleware):
    def after_model(self, ctx):
        messages = ctx.state["messages"]
        calls = messages[-1].get("tool_calls")
        if calls:
            key = fingerprint(calls)
            seen = ctx.run.setdefault("last_results", {})
            result = last_result(messages[:-1], key)
            if key in seen and seen[key] != result:
                ctx.run["loop_counts"][key] = 0
            if result is not None:
                seen[key] = result
        return super().after_model(ctx)
```

</details>

**读源码**：看[循环检测的说明](https://github.com/bytedance/deer-flow/blob/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/packages/harness/deerflow/agents/middlewares/loop_detection_middleware.py#L1-L45)。为什么"同一个工具用了很多次"只做记录，不会停下运行？

<details><summary>答案</summary>

批量工作本来就会多次使用同一个工具，例如读 50 个不同的文件。只看工具名会把正常的任务也停掉，所以要看参数和结果是否也相同。

</details>

## 8. 自测

1. 提醒为什么不能在 `after_model` 里直接插入？
2. 去掉工具请求后，循环为什么会结束？
3. 提问和付款同时出现时，为什么只保留提问？

<details><summary>答案</summary>

1. 会插在请求和结果之间，接口会报错。
2. 循环的规则是"没有工具请求就结束"。
3. 用户还没确认，付款不能先执行。

</details>

下一课：[状态](../05_state/README.md)
