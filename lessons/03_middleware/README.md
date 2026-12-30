# 第 3 课：中间件

本课顺序：背景 → 基础知识 → 相关语法 → 一步步实现 → 对照 DeerFlow → 练习。

第 3、4 节的代码可以依次复制到同一个文件里运行，例如在本课文件夹新建 `try.py`。

## 1. 背景

### 1.1 中间件的来历

中间件不是 agent 专有的概念，网站程序早就在使用。网站每收到一个请求，都要做一些相同的事，例如检查是否登录、记录日志。这些事和具体的页面无关，所以单独写成中间件，放在请求和页面之间。例如 Python 的网站框架 Django，就有[专门的中间件功能](https://docs.djangoproject.com/en/5.2/topics/http/middleware/)。

agent 也有类似的需要：每次调用模型、每次执行工具，前后都有一些相同的事要做。LangChain 把[中间件](https://docs.langchain.com/oss/python/langchain/middleware/overview)加进了 agent，DeerFlow 的很多功能就是用它实现的。

下面是 DeerFlow 的真实代码，来自 [`build_middlewares`](https://github.com/bytedance/deer-flow/blob/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/packages/harness/deerflow/agents/lead_agent/agent.py#L757-L786)：

![DeerFlow 的源码，用 append 把一个个中间件加进列表](../../images/deerflow-middlewares.png)

现在不需要看懂每一行，只要注意两点：

- 每个中间件都是用 `middlewares.append(...)` 加进列表的。这个函数所在的文件里，这样的代码有 32 处。
- 第 772 行的 `if` 表示可以在配置里开启或关闭某个中间件，不需要修改循环。

### 1.2 本课要解决的问题

第 1 课的循环只做两件事：调用模型，执行工具。实际使用时还需要很多额外处理，例如：

- 工具报错时，不能让程序停止；
- 记录每个工具用了多少时间；
- 对话太长时，压缩旧消息；
- 模型一直重复同一个请求时，让它停下来。

如果都写进循环，循环会越来越长，改其中一项容易影响其他项。所以需要一种方法，把这些处理和循环分开写。中间件就是这种方法。

## 2. 基础知识

### 2.1 什么是中间件

中间件是插在"调用者"和"真正的操作"之间的一段代码。它可以在操作之前、之后做处理，也可以决定不执行操作。网站后端框架里也常用这种结构，例如在处理请求之前检查是否登录。

### 2.2 两类位置

循环里有两类可以插入代码的位置，也叫钩子（hook）：

| 类型 | 名字 | 时间 | 用途举例 |
|---|---|---|---|
| 前后 | `before_agent` | 一次运行开始时 | 准备日期 |
| | `before_model` | 每次调用模型前 | 压缩旧消息 |
| | `after_model` | 模型回复后、执行工具前 | 检查工具请求 |
| | `after_agent` | 一次运行结束时 | 保存记忆 |
| 包裹 | `wrap_model_call` | 包住模型调用 | 临时修改发送的内容 |
| | `wrap_tool_call` | 包住工具执行 | 处理报错 |

"前后"类只能在操作之前或之后执行。"包裹"类可以控制操作本身，例如捕获错误、重试、不执行。

### 2.3 多个中间件的顺序

多个中间件一层包着一层。假设列表是 `[A, B]`，执行顺序是：

```text
进入 A → 进入 B → 执行工具 → 离开 B → 离开 A
```

第一个在最外层。所以 `before_` 按 A、B 的顺序执行，`after_` 按 B、A 的顺序执行。

## 3. 相关语法

### 3.1 捕获错误

```python
try:
    int("abc")
except ValueError as error:
    print("出错：", error)        # 输出：出错： invalid literal for int() with base 10: 'abc'
```

`try` 里的代码报错时，程序不停止，而是执行 `except` 里的代码。`Exception` 可以匹配绝大多数错误。

### 3.2 把函数当作参数

```python
def run_twice(func):
    func()
    func()

def hello():
    print("你好")

run_twice(hello)
# 输出：你好
# 输出：你好
```

### 3.3 用 `partial` 提前填好参数

```python
from functools import partial

def power(number, exponent):
    return number ** exponent

square = partial(power, exponent=2)   # 得到一个新函数，exponent 固定为 2
print(square(5))                      # 输出：25
```

### 3.4 用 `getattr` 按名字取方法

```python
text = "abc"
method = getattr(text, "upper")       # 等于 text.upper
print(method())                       # 输出：ABC
```

当方法名保存在变量里时，需要这样写。

### 3.5 类的继承

```python
class Animal:
    def sound(self):
        return "没有声音"

class Dog(Animal):          # Dog 继承 Animal
    def sound(self):        # 重新定义，覆盖原来的方法
        return "汪"

print(Animal().sound(), Dog().sound())  # 输出：没有声音 汪
```

基类提供默认的行为，子类只改需要改的部分。

## 4. 一步步实现

### 第 1 步：直接在调用处处理错误

```python
PRICES = {"苹果": "5 元"}

def read_price(name):
    return PRICES[name]               # 名字不存在时报 KeyError

try:
    result = read_price("平果")
except Exception as error:
    result = f"Error: {type(error).__name__}: {error}"
print(result)                         # 输出：Error: KeyError: '平果'
```

错误变成了一段文字，可以作为工具结果交给模型，由它改正。但这段代码写在循环里，再加计时、日志，循环就会变得很长。

### 第 2 步：把额外的处理写成函数

```python
def handle_error(request, handler):
    try:
        return handler(request)
    except Exception as error:
        return f"Error: {type(error).__name__}: {error}"

print(handle_error("苹果", read_price))   # 输出：5 元
print(handle_error("平果", read_price))   # 输出：Error: KeyError: '平果'
```

`request` 是请求内容，`handler` 是真正要执行的操作。`handle_error` 不关心具体是什么操作，所以可以用于任何工具。

### 第 3 步：再加一个，手动嵌套

```python
def add_log(request, handler):
    print("开始", request)
    result = handler(request)
    print("结束", request)
    return result

inner = partial(add_log, handler=read_price)
outer = partial(handle_error, handler=inner)

print(outer("苹果"))
# 输出：开始 苹果
# 输出：结束 苹果
# 输出：5 元
```

`outer` 的 `handler` 是 `inner`，`inner` 的 `handler` 是 `read_price`，这样就嵌套了两层。

### 第 4 步：用循环完成嵌套

```python
def wrap(functions, core):
    handler = core
    for function in reversed(functions):
        handler = partial(function, handler=handler)
    return handler

run = wrap([handle_error, add_log], read_price)
print(run("平果"))
# 输出：开始 平果
# 输出：Error: KeyError: '平果'
```

从最里面的 `core` 开始，一层层向外包。最后包上的在最外层，所以要用 `reversed` 从后往前遍历，这样列表的第一个就在最外层。

注意这次没有打印"结束"：`read_price` 报错后，`add_log` 里后面的代码没有执行，错误一直传到最外层的 `handle_error`，在那里被捕获。所以错误处理要放在最外层，里面任何一层报错都能处理。

### 第 5 步：改成类

一个中间件可能同时需要多个钩子，也可能需要保存自己的设置，所以改用类：

```python
class Middleware:
    def wrap_tool_call(self, request, handler):
        return handler(request)       # 默认：直接执行，不做额外处理

class ToolErrorMiddleware(Middleware):
    def wrap_tool_call(self, request, handler):
        try:
            return handler(request)
        except Exception as error:
            return f"Error: {type(error).__name__}: {error}"

def wrap(middlewares, hook, core):
    handler = core
    for middleware in reversed(middlewares):
        handler = partial(getattr(middleware, hook), handler=handler)
    return handler

run = wrap([ToolErrorMiddleware()], "wrap_tool_call", read_price)
print(run("平果"))                    # 输出：Error: KeyError: '平果'
```

`hook` 是方法的名字，所以同一个 `wrap` 既能处理 `wrap_tool_call`，也能处理 `wrap_model_call`。

### 第 6 步：把六个钩子放进循环

先补全基类。每个钩子默认什么都不做，子类只写自己需要的：

```python
class Middleware:
    def before_agent(self, state): pass
    def before_model(self, state): pass
    def after_model(self, state): pass
    def after_agent(self, state): pass

    def wrap_model_call(self, request, handler):
        return handler(request)

    def wrap_tool_call(self, request, handler):
        return handler(request)
```

`pass` 表示什么都不做。然后在第 1 课的循环里，在对应的位置调用这些钩子：

```python
def run_agent(model, tools, middlewares, user_input, max_turns=10):
    state = {"messages": [{"role": "user", "content": user_input}]}

    def execute(call):                                   # 真正执行工具的函数
        return tools[call["name"]](**call["args"])

    call_model = wrap(middlewares, "wrap_model_call", model)
    call_tool = wrap(middlewares, "wrap_tool_call", execute)

    for middleware in middlewares:
        middleware.before_agent(state)

    for _ in range(max_turns):
        for middleware in middlewares:
            middleware.before_model(state)

        state["messages"].append(call_model(state["messages"]))

        for middleware in reversed(middlewares):         # after 开头的倒序执行
            middleware.after_model(state)

        calls = state["messages"][-1].get("tool_calls")  # 重新读取，因为 after_model 可能修改了回复
        if not calls:
            break
        for call in calls:
            state["messages"].append({"role": "tool", "content": call_tool(call)})

    for middleware in reversed(middlewares):
        middleware.after_agent(state)
    return state["messages"]
```

和第 1 课相比，循环的结构没有变，只有两处不同：调用模型和执行工具改成了包裹后的版本；在四个位置依次调用"前后"类的钩子。为了简短，这里的工具请求直接写成 `{"name": ..., "args": ...}`。

用一个会写错名字的模型测试：

```python
class LogMiddleware(Middleware):
    def before_model(self, state):
        print("准备调用模型，已有", len(state["messages"]), "条消息")

def model(messages):
    if len(messages) == 1:
        return {"role": "assistant", "tool_calls": [{"name": "read_price", "args": {"name": "平果"}}]}
    if messages[-1]["content"].startswith("Error"):      # 看到错误后改正
        return {"role": "assistant", "tool_calls": [{"name": "read_price", "args": {"name": "苹果"}}]}
    return {"role": "assistant", "content": "苹果 " + messages[-1]["content"]}

class ToolErrorMiddleware(Middleware):                   # 改为继承新的基类
    def wrap_tool_call(self, request, handler):
        try:
            return handler(request)
        except Exception as error:
            return f"Error: 工具 {request['name']} 失败，{type(error).__name__}: {error}"

messages = run_agent(model, {"read_price": read_price}, [ToolErrorMiddleware(), LogMiddleware()], "苹果多少钱？")
# 输出：准备调用模型，已有 1 条消息
# 输出：准备调用模型，已有 3 条消息
# 输出：准备调用模型，已有 5 条消息
print(messages[2]["content"])                            # 输出：Error: 工具 read_price 失败，KeyError: '平果'
print(messages[-1]["content"])                           # 输出：苹果 5 元
```

### 第 7 步：阅读完整的代码

[middleware.py](../../minideer/middleware.py) 和 [agent.py](../../minideer/agent.py) 是完整版本。`agent.py` 里的 `Agent` 类和上面的 `run_agent` 对应如下：

| `Agent` 的方法 | 对应上面的代码 | 增加了什么 |
|---|---|---|
| `stream` | 整个循环 | 每有一条新内容就用 `yield` 交出去，供网页显示（第 9 课）；每轮开始前检查是否已取消 |
| `run` | 调用 `run_agent` | 执行完 `stream`，只返回最后的结果 |
| `_hooks` | 四处 `for middleware in ...` | 钩子可以返回要更新的内容，由 `_update` 合并 |
| `_call_model` | `call_model` | 加上 system 消息和工具说明 |
| `_call_tools` | `for call in calls` | 用线程池同时执行多个工具（第 8 课），结果仍按请求的顺序排列 |
| `_update` | `state["messages"].append(...)` | 按字段合并状态，并保存到文件（第 5 课） |

表里注明了课次的内容，在对应的课里会从头讲解。

还有三点说明：

- **请求对象。** 完整版本里，`request` 是 `ModelRequest` 或 `ToolRequest` 对象。`ModelRequest` 包含消息、工具说明和提示词，`request.override(messages=...)` 返回修改后的副本，只影响这一次调用，不会改到保存的历史。
- **工具的返回值。** 完整版本里，工具结果统一放进一个 `Command` 对象。除了文字，它还能更新状态或结束运行，第 4、5 课会用到。现在把它看成一段文字即可。
- **错误消息的内容。** 要写明哪个工具、什么原因、可以怎么做，模型才知道如何改正。

### 查看完整效果

```mermaid
flowchart LR
    L[循环] --> A1
    subgraph A[中间件 A]
        A1[进入 A] --> B1
        subgraph B[中间件 B]
            B1[进入 B] --> C[执行工具] --> B2[离开 B]
        end
        B2 --> A2[离开 A]
    end
    A2 --> L
```

```powershell
cd lessons/03_middleware
```

```powershell
python demo.py
```

演示中，模型先把"苹果"写成"平果"。不加中间件时程序停止；加上 `ToolErrorMiddleware` 后，模型看到错误消息，改用正确的名字，完成了任务。两次使用的是同一个循环。

## 5. 在 DeerFlow 中的对应

- 它使用 LangChain 的中间件接口，钩子名字和本课基本相同，循环由 [`create_agent`](https://github.com/bytedance/deer-flow/blob/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/packages/harness/deerflow/agents/factory.py#L195-L203) 提供。
- [这段说明](https://github.com/bytedance/deer-flow/blob/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/packages/harness/deerflow/agents/factory.py#L211-L250)列出了内置中间件的顺序。顺序固定在代码里，因为改变位置会改变行为。
- [错误处理中间件](https://github.com/bytedance/deer-flow/blob/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/packages/harness/deerflow/agents/middlewares/tool_error_handling_middleware.py#L191-L210)的消息格式和本课一样：工具名、错误类型、原因、恢复建议。详情同样限制在 500 个字符以内。
- 区别：DeerFlow 的错误处理会原样抛出 `GraphBubbleUp`，那是 LangGraph 用来暂停和恢复的信号，不是错误。本课用 `Command(end=True)` 表示暂停，所以不需要。

## 6. 填空练习

打开 [practice.py](practice.py)，填 2 个空，然后运行：

```powershell
python check.py
```

## 7. 课后练习

**基础**：写一个中间件，打印每个工具用了多少秒。工具报错时也要打印。

<details><summary>答案</summary>

```python
import time

class TimingMiddleware(Middleware):
    def wrap_tool_call(self, request, handler):
        started = time.time()
        try:
            return handler(request)
        finally:
            print(f"{request.name} 用了 {time.time() - started:.2f} 秒")
```

`finally` 里的代码无论是否出错都会执行。

</details>

**进阶**：模型接口偶尔会断网。写一个中间件，失败后等一会儿再试，最多试 3 次。哪些错误不应该重试？

<details><summary>答案</summary>

```python
import time

class RetryMiddleware(Middleware):
    def __init__(self, times=3, wait=1):
        self.times, self.wait = times, wait

    def wrap_model_call(self, request, handler):
        for attempt in range(1, self.times + 1):
            try:
                return handler(request)
            except OSError:
                if attempt == self.times:
                    raise
                time.sleep(self.wait * 2 ** (attempt - 1))  # 等 1 秒、2 秒、4 秒……
```

网络断开、超时都属于 `OSError`，重试可能成功。密钥错误、参数错误重试多少次都一样，应该直接报错。

</details>

**读源码**：在[中间件顺序说明](https://github.com/bytedance/deer-flow/blob/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/packages/harness/deerflow/agents/factory.py#L211-L250)里找到 `ClarificationMiddleware`。为什么它总在最后？

<details><summary>答案</summary>

`after_model` 倒序执行，最后一个反而最先处理模型的回复。它要先判断"是不是在向用户提问"，是的话去掉同时请求的其他工具，后面的中间件再处理剩下的内容。

</details>

## 8. 自测

1. 列表是 `[A, B]`，谁在最外层？为什么代码要从后往前遍历？
2. `wrap_model_call` 里的修改会存盘吗？
3. 为什么错误处理要放在最外层？

<details><summary>答案</summary>

1. A 在最外层。后包上的在外面，所以 A 要最后包。
2. 不会，它修改的是这次请求的副本。
3. 这样里面任何一层出错都能接住。

</details>

下一课：[防护](../04_guards/README.md)
