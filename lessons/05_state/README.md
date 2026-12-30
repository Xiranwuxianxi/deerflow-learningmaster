# 第 5 课：状态

本课顺序：背景 → 基础知识 → 相关语法 → 一步步实现 → 对照 DeerFlow → 练习。

第 3、4 节的代码可以依次复制到同一个文件里运行，例如在本课文件夹新建 `try.py`。

## 1. 背景

### 1.1 reducer 和检查点的来历

**reducer。** 这个名字来自函数式编程，意思是把一组数据逐个处理，最后得到一个结果。例如把一列数字加起来，就是从 0 开始，每次用"当前的总和"和"下一个数字"算出新的总和。

网页开发工具 [Redux](https://redux.js.org/tutorials/fundamentals/part-2-concepts-data-flow) 用它来管理状态：根据"当前的状态"和"发生了什么"，算出新的状态，而不是到处直接修改。DeerFlow 使用的 LangGraph 也采用了这个办法，[状态的每个字段都可以指定一个 reducer](https://docs.langchain.com/oss/python/langgraph/graph-api#reducers)。

**检查点。** 英文是 checkpoint，意思是运行过程中保存下来的一个状态，之后可以从这里继续。它和游戏里的存档作用相同：关掉游戏后，不需要从头开始。

### 1.2 本课要解决的问题

前面的课程里，agent 只保存一个消息列表，而且只在内存里。这会带来两个问题：

1. **需要保存的不只是消息。** 还有待办清单、生成了哪些文件、对话摘要等。模型一次可能请求多个工具，这些工具同时执行，都可能要更新这些内容，直接修改容易互相覆盖。
2. **程序关闭后，内容全部丢失。** 下次打开不能接着之前的对话。

本课解决这两个问题：规定统一的更新方式，并在每一步之后保存到文件。

## 2. 基础知识

### 2.1 状态

一个对话的全部信息叫状态（state）。本课程的状态有五个字段：

| 字段 | 内容 |
|---|---|
| `messages` | 消息列表 |
| `artifacts` | 生成的文件清单 |
| `todos` | 待办清单 |
| `summary` | 旧对话的摘要（第 6 课） |
| `reminder` | 日期和记忆（第 6、7 课） |

### 2.2 更新和合并

工具不直接修改状态，只提交"要更新什么"，再由循环统一合并。这样合并总是按固定的顺序，一个一个进行。

不同字段的合并方法不同：

- 消息：加到末尾；
- 文件清单：加到末尾，并去掉重复的；
- 待办清单：用新的替换旧的。

### 2.3 reducer

负责合并的函数叫 reducer。它接收旧值和新值，返回合并后的值。每个字段对应一个 reducer。

### 2.4 检查点

把某个时刻的状态保存下来，叫检查点（checkpoint）。程序重新启动后，读取最近的检查点，就能从那里继续。每个对话用一个编号（`thread_id`）区分。

## 3. 相关语法

### 3.1 赋值不会复制

```python
a = [1, 2]
b = a                  # b 和 a 是同一个列表
c = list(a)            # c 是新的列表
b.append(3)
print(a, c)            # 输出：[1, 2, 3] [1, 2]
```

修改 `b` 时，`a` 也变了。要得到独立的副本，可以用 `list(...)` 或 `dict(...)`。它们只复制最外一层，本课够用。

### 3.2 去重并保持顺序

```python
print(list(dict.fromkeys(["b", "a", "b", "c"])))   # 输出：['b', 'a', 'c']
```

`dict.fromkeys` 用列表的内容作为字典的键。键不会重复，并且按放入的顺序保存。`set` 也能去重，但不保证顺序。

### 3.3 `enumerate` 同时得到位置和内容

```python
for i, name in enumerate(["甲", "乙"]):
    print(i, name)
# 输出：0 甲
# 输出：1 乙
```

### 3.4 `isinstance` 判断类型

```python
print(isinstance("文字", str), isinstance("文字", int))   # 输出：True False
```

## 4. 一步步实现

### 第 1 步：直接用 `update`，会丢失内容

```python
state = {"artifacts": []}
state.update({"artifacts": ["a.md"]})   # 工具 1 的更新
state.update({"artifacts": ["b.md"]})   # 工具 2 的更新
print(state["artifacts"])               # 输出：['b.md']
```

第二次更新替换了第一次的内容，`a.md` 不见了。

### 第 2 步：为文件清单写一个 reducer

```python
def merge_unique(old, new):
    return list(dict.fromkeys(old + new))

result = merge_unique(["a.md"], ["b.md", "a.md"])
print(result)                           # 输出：['a.md', 'b.md']
```

`old + new` 会得到一个新列表，不会改到传入的旧列表。reducer 都应该这样，因为别处可能还在使用旧的状态，例如正在保存。

### 第 3 步：为消息写一个 reducer

消息除了追加，还需要能修改。例如第 4 课要去掉某条回复里的工具请求。做法是给每条消息一个 `id`：`id` 没出现过就追加，已经存在就替换。

```python
def add_messages(old, new):
    merged = list(old)
    position = {message["id"]: i for i, message in enumerate(merged)}
    for message in new:
        if message["id"] in position:
            merged[position[message["id"]]] = message    # 已存在：替换
        else:
            position[message["id"]] = len(merged)
            merged.append(message)                       # 没有：追加
    return merged

old = [{"id": "1", "content": "甲"}, {"id": "2", "content": "乙"}]
new = add_messages(old, [{"id": "2", "content": "改"}, {"id": "3", "content": "丙"}])
print([message["content"] for message in new])           # 输出：['甲', '改', '丙']
print([message["content"] for message in old])           # 输出：['甲', '乙']
```

`position` 记录每个 `id` 在列表里的位置，查找时不用逐条比较。

### 第 4 步：按字段选择 reducer

```python
def keep_last(old, new):
    return new

REDUCERS = {"messages": add_messages, "artifacts": merge_unique, "todos": keep_last}

def apply_update(state, update):
    result = dict(state)
    for key, value in update.items():
        result[key] = REDUCERS[key](state[key], value)
    return result

state = {"messages": [], "artifacts": [], "todos": []}
state = apply_update(state, {"artifacts": ["a.md"], "todos": ["写报告"]})
state = apply_update(state, {"artifacts": ["b.md"], "todos": ["检查报告"]})
print(state["artifacts"], state["todos"])                # 输出：['a.md', 'b.md'] ['检查报告']
```

现在两个工具的更新都保留了。

### 第 5 步：允许直接替换

第 6 课要删除旧消息，只留最近几条，而 `add_messages` 只能追加和修改，不能删除。所以增加一个标记类 `Overwrite`，表示"跳过 reducer，直接使用新值"：

```python
class Overwrite:
    def __init__(self, value):
        self.value = value

def apply_update(state, update):
    result = dict(state)
    for key, value in update.items():
        if isinstance(value, Overwrite):
            result[key] = value.value
        else:
            result[key] = REDUCERS[key](state[key], value)
    return result

print(apply_update(state, {"artifacts": Overwrite([])})["artifacts"])   # 输出：[]
```

### 第 6 步：保存到文件

```python
import json
import os
from pathlib import Path

def save(folder, thread_id, state):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    temp = folder / f"{thread_id}.tmp"
    temp.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")
    os.replace(temp, folder / f"{thread_id}.json")

save("data", "t1", state)
print(json.loads(Path("data/t1.json").read_text(encoding="utf-8"))["todos"])   # 输出：['检查报告']
```

保存下来的内容就是普通的文字。下面是参考实现运行一次后，在浏览器里看到的完整状态（使用的是模拟的模型）：

![浏览器里显示的 JSON，包含 messages、artifacts、todos、summary、reminder 五个字段](../../images/web-state.png)

`messages` 是全部消息，后面的 `artifacts`、`todos`、`summary`、`reminder` 是其他字段。`\n` 是换行，`id` 是每条消息的编号，用来判断是新增还是替换。

这里先写临时文件，写完后再用 `os.replace` 改成正式的名字。如果直接写正式文件，中途断电会留下不完整的内容，下次就无法读取。

`thread_id` 用作文件名，所以完整代码里还限制了它只能包含字母、数字、下划线和短横线，防止第 2 课讲过的路径穿越。

完整代码在 [state.py](../../minideer/state.py)。

### 查看完整效果

```mermaid
flowchart LR
    T1[工具 1<br/>提交 a.md] --> R[reducer<br/>按字段合并]
    T2[工具 2<br/>提交 b.md] --> R
    O[(旧状态)] --> R
    R --> N[(新状态)]
    N --> C[(检查点文件)]
```

```powershell
cd lessons/05_state
```

```powershell
python demo.py
```

演示分三部分：比较 `update` 和 reducer 的结果；模拟程序在写完文件后崩溃；重新创建 agent，用同一个对话编号继续，可以看到之前的消息和文件清单都在。

## 5. 在 DeerFlow 中的对应

| 本课 | DeerFlow | 区别 |
|---|---|---|
| `REDUCERS` 字典 | [`ThreadState`](https://github.com/bytedance/deer-flow/blob/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/packages/harness/deerflow/agents/thread_state.py#L490-L517) | 写成 `artifacts: Annotated[list[str], merge_artifacts]`，由 LangGraph 找到后面的函数来合并 |
| `merge_unique` | [`merge_artifacts`](https://github.com/bytedance/deer-flow/blob/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/packages/harness/deerflow/agents/thread_state.py#L128-L142) | 同样用 `dict.fromkeys`，还会忽略格式不对的旧数据 |
| `Checkpointer` | [`get_checkpointer`](https://github.com/bytedance/deer-flow/blob/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/packages/harness/deerflow/runtime/checkpointer/provider.py#L200) | 使用 LangGraph 的存档组件，存在哪里由配置决定；都没配置时只放在内存里 |

`Annotated[类型, 附加信息]` 是 Python 的标准写法，用来给类型附加额外的信息。Python 本身不使用这个信息，由框架读取。

## 6. 填空练习

打开 [practice.py](practice.py)，填 3 个空，然后运行：

```powershell
python check.py
```

## 7. 课后练习

**基础**：给状态加一个字段 `tool_count`，记录一共执行了多少次工具。reducer 应该怎么写？

<details><summary>答案</summary>

```python
REDUCERS["tool_count"] = lambda old, new: old + new
```

`new_state()` 里也要加 `"tool_count": 0`。工具返回 `Command("结果", {"tool_count": 1})`，每次加 1。注意提交的是增量，不是总数：两个工具同时提交总数，会互相覆盖。

</details>

**进阶**：现在只保存最新状态。改成保存每一步，让用户能退回到之前的某一步。

<details><summary>答案</summary>

```python
class HistoryCheckpointer(Checkpointer):
    def save(self, thread_id, state):
        super().save(thread_id, state)
        folder = self.folder / "history" / thread_id
        folder.mkdir(parents=True, exist_ok=True)
        number = len(list(folder.iterdir())) + 1
        (folder / f"{number:04d}.json").write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")

    def rewind(self, thread_id, number):
        path = self.folder / "history" / check_thread_id(thread_id) / f"{number:04d}.json"
        super().save(thread_id, json.loads(path.read_text(encoding="utf-8")))
```

`{number:04d}` 表示补零到 4 位，这样文件名排序就是时间顺序。注意：退回的只是对话，写出去的文件不会跟着退回。

</details>

**读源码**：看 [`merge_sandbox`](https://github.com/bytedance/deer-flow/blob/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/packages/harness/deerflow/agents/thread_state.py#L104)。两个工具提交了不同的沙箱编号时，它为什么报错，而不是选一个？

<details><summary>答案</summary>

一个对话只应该有一个沙箱。出现两个不同的编号，说明别处已经出错。如果随便选一个，文件可能写进别人的沙箱，不如立刻报错。

</details>

## 8. 自测

1. 为什么工具不直接修改状态？
2. 为什么 reducer 不能修改旧值？
3. 为什么要先写临时文件再改名？

<details><summary>答案</summary>

1. 工具并行执行，直接修改会互相覆盖，结果不确定。
2. 别处可能还拿着旧状态，例如正在存盘或发送事件。
3. 避免中途断电留下写了一半的存档。

</details>

下一课：[上下文](../06_context/README.md)
