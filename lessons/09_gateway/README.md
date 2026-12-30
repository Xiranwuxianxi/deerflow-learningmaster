# 第 9 课：服务层

本课顺序：背景 → 基础知识 → 相关语法 → 一步步实现 → 对照 DeerFlow → 练习。

第 3、4 节的代码可以依次复制到同一个文件里运行，例如在本课文件夹新建 `try.py`。

## 1. 背景

### 1.1 逐步显示的来历

使用聊天网页时，回答是一点一点出现的，不需要等全部写完。这不是动画效果，而是模型每生成一小段，服务器就马上发送一小段。准备课 2 的第 8 步就是这样接收云端模型的回复的。

它使用的技术叫 SSE（Server-Sent Events，服务器发送事件），是[网页标准的一部分](https://html.spec.whatwg.org/multipage/server-sent-events.html)，出现得比大语言模型早，原本用于新闻更新、消息提醒等场景。大语言模型的接口普遍使用它，因为它正好满足需要：由服务器不断向网页发送文字，而且格式简单。

本课为自己的 agent 实现同样的效果。

### 1.2 本课要解决的问题

前面的 agent 只能在命令行里使用。要让网页使用它，需要一个服务程序：接收网页发来的消息，运行 agent，把结果返回给网页。

普通的网页请求是"发送请求 → 等待 → 收到完整的结果"。agent 的一次运行可能需要几分钟，用这种方式有两个问题：

- 等待期间，用户看不到任何进展；
- 如果网络中断，结果就收不到了，只能重新运行。

本课要做到：运行过程中不断把进展发给网页；网络中断后，可以从中断的位置继续接收。

## 2. 基础知识

### 2.1 HTTP 请求和状态码

网页和服务器通过 HTTP 通信。`GET` 用来获取内容，`POST` 用来提交内容。服务器的回复带有一个状态码：

| 状态码 | 含义 |
|---|---|
| 200 | 成功 |
| 400 | 请求的内容不正确 |
| 403 | 不允许访问 |
| 404 | 地址不存在 |
| 409 | 和当前状态冲突 |

### 2.2 地址和端口

`127.0.0.1` 表示本机。端口用来区分同一台电脑上的不同服务，例如 `127.0.0.1:8000`。只监听 `127.0.0.1` 时，其他电脑不能访问。

### 2.3 SSE

SSE（Server-Sent Events）是一种由服务器持续发送消息的方式。它仍然是普通的 HTTP 回复，只是不会马上结束，服务器可以一直往里写内容。格式是纯文本：

```text
event: message
data: {"content": "你好"}
id: 1

```

每行一个字段，用一个空行表示一条消息结束。`id` 是编号，用于中断后继续接收。

SSE 是纯文本，所以用浏览器直接打开接口的地址，就能看到它的内容。下面是参考实现一次运行的全部消息（使用的是模拟的模型）：

![浏览器里显示的 SSE 文本，每条消息有 event、data、id 三行](../../images/web-sse.png)

从上到下依次是：用户的消息，状态的变化，模型请求工具，工具结果，模型的回答，最后的 `end` 表示运行结束。

### 2.4 生产者和消费者

运行 agent 的线程产生消息，叫生产者；向网页发送消息的线程取走消息，叫消费者。两者的速度不同，不应该互相等待，所以中间要有一个地方存放消息。本课的 `StreamBridge` 就是这个地方。

### 2.5 锁

两个线程同时修改同一份数据，结果可能出错。锁可以保证同一时间只有一个线程在操作，其他线程要等它释放锁。

## 3. 相关语法

### 3.1 `yield` 和生成器

```python
def count():
    print("开始")
    yield 1
    print("继续")
    yield 2

numbers = count()        # 这时函数还没有执行
print(next(numbers))
# 输出：开始
# 输出：1
print(next(numbers))
# 输出：继续
# 输出：2
```

带有 `yield` 的函数叫生成器。每次取值时，执行到 `yield` 就暂停，下次从暂停的位置继续。它适合"有一条就发一条"的情况。也可以用 `for` 逐个取值。

### 3.2 `with` 和锁

```python
import threading

lock = threading.Lock()
with lock:
    print("正在操作")     # 输出：正在操作
```

进入 `with` 时获得锁，离开时自动释放，即使中间报错也会释放。

### 3.3 `Condition`：锁加上通知

```python
condition = threading.Condition()
items = []

def producer():
    with condition:
        items.append("消息")
        condition.notify_all()        # 通知正在等待的线程

threading.Timer(0.1, producer).start()
with condition:
    while not items:
        condition.wait(timeout=1)     # 释放锁并等待，收到通知或超时后继续
print(items)                          # 输出：['消息']
```

如果不用通知，就要不断地检查有没有新消息，浪费资源。`wait` 收到通知时返回 `True`，超时返回 `False`。

## 4. 一步步实现

### 第 1 步：生成 SSE 文本

```python
import json

def format_sse(event, data, event_id):
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\nid: {event_id}\n\n"

print(format_sse("message", {"content": "第一行\n第二行"}, 1).splitlines())
# 输出：['event: message', 'data: {"content": "第一行\\n第二行"}', 'id: 1', '']
```

数据使用 JSON，它会把换行写成 `\n` 两个字符。如果直接写入真正的换行，会和字段之间的换行混淆。

### 第 2 步：存放消息

```python
class Bridge:
    def __init__(self):
        self.events = []
        self.ended = False
        self.condition = threading.Condition()

    def publish(self, data):
        with self.condition:
            self.events.append(data)
            self.condition.notify_all()

    def finish(self):
        with self.condition:
            self.ended = True
            self.condition.notify_all()
```

消息放进列表后不删除，这样中断后还能重新读取。

### 第 3 步：读取消息

```python
class Bridge(Bridge):                         # 在上面的类里增加一个方法
    def subscribe(self, after=0):
        position = after
        while True:
            with self.condition:
                if position < len(self.events):
                    data = self.events[position]
                    position += 1
                elif self.ended:
                    return                    # 没有新消息，而且已经结束
                else:
                    self.condition.wait(timeout=15)
                    continue                  # 重新检查
            yield position, data              # 在 with 外面

bridge = Bridge()
threading.Timer(0.1, bridge.publish, args=["第一条"]).start()
threading.Timer(0.2, bridge.publish, args=["第二条"]).start()
threading.Timer(0.3, bridge.finish).start()
for number, data in bridge.subscribe():
    print(number, data)
# 输出：1 第一条
# 输出：2 第二条
```

`yield` 必须写在 `with` 外面。`yield` 会让函数暂停，等网页接收完这一条。如果暂停时还占着锁，`publish` 就不能执行，一个网络很慢的网页会让 agent 停下来等它。

### 第 4 步：中断后继续

```python
print(list(bridge.subscribe(after=1)))        # 输出：[(2, '第二条')]
```

网页记录最后收到的编号，重新连接时告诉服务器，就能从下一条开始接收。

### 第 5 步：发送心跳

如果很长时间没有新消息，中间的网络设备可能会关闭连接。所以等待一段时间没有新消息时，发送一条没有实际内容的消息，叫心跳。`wait` 超时会返回 `False`，用它来判断：

```python
class Bridge(Bridge):
    def subscribe(self, after=0, heartbeat=15):
        position = after
        while True:
            with self.condition:
                if position < len(self.events):
                    item = (position + 1, self.events[position])
                    position += 1
                elif self.ended:
                    return
                elif self.condition.wait(timeout=heartbeat):
                    continue                  # 收到通知，重新检查
                else:
                    item = None               # 超时，产生一个心跳
            yield item

print(next(Bridge().subscribe(heartbeat=0.05)))   # 输出：None
```

SSE 规定冒号开头的行是注释，网页会忽略它。服务器收到 `None` 时发送 `: heartbeat`，连接就不会空闲。

### 第 6 步：在后台运行 agent

agent 在单独的线程里运行，不受网页连接的影响：关闭网页后它仍然继续，结果会保存。

同一个对话不能同时运行两次，否则两次运行会同时修改同一份状态。用一个集合记录正在运行的对话：

```python
import time

class Busy(Exception):
    pass

class RunManager:
    def __init__(self, agent):
        self.agent = agent                        # agent(text, cancel) 逐个产生进展
        self.busy = set()
        self.lock = threading.Lock()

    def start(self, thread_id, text):
        with self.lock:
            if thread_id in self.busy:
                raise Busy("这个对话正在运行")
            self.busy.add(thread_id)
        bridge, cancel = Bridge(), threading.Event()
        threading.Thread(target=self.work, args=(thread_id, text, bridge, cancel), daemon=True).start()
        return bridge, cancel                     # 马上返回，不等 agent 完成

    def work(self, thread_id, text, bridge, cancel):
        try:
            for item in self.agent(text, cancel):
                bridge.publish(item)
        except Exception as error:
            bridge.publish(f"出错：{error}")       # 出错也要告诉网页
        with self.lock:                           # 先允许下一次运行，再通知结束
            self.busy.discard(thread_id)
        bridge.finish()

def slow_agent(text, cancel):
    for i in range(1, 4):
        if cancel.is_set():
            yield "已取消"
            return
        yield f"{text} 第 {i} 步"
        time.sleep(0.1)

manager = RunManager(slow_agent)
bridge, cancel = manager.start("t1", "写报告")
try:
    manager.start("t1", "再写一份")
except Busy as error:
    print(error)                                  # 输出：这个对话正在运行
print([data for _, data in bridge.subscribe()])   # 输出：['写报告 第 1 步', '写报告 第 2 步', '写报告 第 3 步']
```

- `daemon=True`：主程序退出时，这个线程也随之结束。
- 需要停止时，网页发送取消请求，服务器调用 `cancel.set()`，agent 在下一步开始前检查到它，就会停止：

```python
bridge, cancel = manager.start("t1", "写报告")
cancel.set()
print([data for _, data in bridge.subscribe()][-1])   # 输出：已取消
```

### 第 7 步：接到 HTTP 服务上

Python 自带 `http.server`，可以写简单的 HTTP 服务。继承 `BaseHTTPRequestHandler`，定义 `do_GET`、`do_POST` 来处理两种请求：

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        size = int(self.headers["Content-Length"])
        text = json.loads(self.rfile.read(size))["message"]   # 读取网页发来的内容
        bridge, _ = manager.start("web", text)

        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.end_headers()
        for number, data in bridge.subscribe():
            self.wfile.write(format_sse("message", data, number).encode("utf-8"))
            self.wfile.flush()                                # 立即发送，不要等积累更多

    def log_message(self, *args):                             # 不打印访问记录
        pass

server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)       # 端口写 0，由系统选择空闲的端口
threading.Thread(target=server.serve_forever, daemon=True).start()
```

- `self.rfile` 用来读取请求的内容，`self.wfile` 用来写入回复。
- `text/event-stream` 告诉浏览器这是 SSE。
- `ThreadingHTTPServer` 为每个连接创建一个线程，所以多个网页可以同时使用。

发送一条消息测试：

```python
import urllib.request

request = urllib.request.Request(
    f"http://127.0.0.1:{server.server_port}/", json.dumps({"message": "写报告"}).encode("utf-8")
)
with urllib.request.urlopen(request) as response:
    text = response.read().decode("utf-8")
server.shutdown()
print(text.split("\n\n")[0].splitlines())   # 输出：['event: message', 'data: "写报告 第 1 步"', 'id: 1']
print(text.count("event:"))                 # 输出：3
```

### 第 8 步：完整的接口和安全措施

[server.py](../../minideer/server.py) 是完整版本，提供 5 个接口：

| 接口 | 作用 |
|---|---|
| `GET /` | 返回网页 |
| `POST /api/threads/<对话编号>/runs/stream` | 发送消息，返回 SSE，也就是第 7 步的内容 |
| `GET /api/runs/<运行编号>/stream?after=N` | 中断后继续接收，也就是第 4 步的内容 |
| `POST /api/runs/<运行编号>/cancel` | 取消，也就是第 6 步的内容 |
| `GET /api/threads/<对话编号>` | 读取保存的状态，刷新网页时用来显示历史 |

它还加上了几项安全措施：

- 只监听 `127.0.0.1`，其他电脑不能访问；
- 检查请求头里的 `Host` 是不是本机地址，并且发送消息时只接受 JSON 格式，防止其他网站通过浏览器向本机发送请求；
- 网页用 `textContent` 显示文字，模型输出的 HTML 代码不会被执行。

这个服务没有登录功能，不能直接放到公网上。

### 第 9 步：网页怎样接收

[index.html](../../minideer/index.html) 做三件事：

1. 打开时读取保存的状态，显示历史消息；
2. 用户点击发送后，用 `fetch` 提交消息，然后不断读取回复的内容；
3. 每读到一段文字，按空行分成一条条消息，根据 `event` 决定怎样显示。

第 3 件事要注意：网络每次送来的内容不一定正好是一条完整的消息，可能只有半条。所以要把最后不完整的部分留下来，和下一次的内容拼在一起：

```text
buffer += value;                       // 加上新收到的内容
const frames = buffer.split("\n\n");   // 按空行分开
buffer = frames.pop();                 // 最后一段可能不完整，留到下次
frames.forEach(handle);                // 处理完整的消息
```

### 查看完整效果

```mermaid
sequenceDiagram
    participant W as 网页
    participant S as 服务器
    participant B as StreamBridge
    participant A as agent 线程
    W->>S: 发送消息
    S->>A: 在后台运行
    A->>B: 消息 1、2
    B-->>W: 发送 1、2
    Note over W: 网络中断
    A->>B: 消息 3、4
    W->>S: 重新连接，已收到 2
    B-->>W: 发送 3、4
```

```powershell
cd lessons/09_gateway
```

```powershell
python demo.py
```

演示先接收 2 条消息，主动断开，再从第 3 条继续接收。

网页版要在课程根目录启动，然后打开 http://127.0.0.1:8000 ：

```powershell
python -m minideer --serve
```

默认使用模拟的模型，不联网。它只会把你说的话写进文件。按照[准备课 2](../00b_cloud_model/README.md) 设置好 API Key 后，加上 `--real` 就会调用云端的模型，消耗你自己的额度。

agent 执行任务时，网页是这样的（截图使用的是按固定规则回复的模拟模型）：

![网页里依次显示用户的要求、读取文件、写入文件和最后的结论](../../images/web-sales.png)

蓝色的是用户的消息，等宽字体的是工具请求和工具结果，最后一条是模型的回答。每一条都是产生后立即显示的，不需要等全部完成。

## 5. 在 DeerFlow 中的对应

| 本课 | DeerFlow | 区别 |
|---|---|---|
| `POST …/runs/stream` | [`stream_run`](https://github.com/bytedance/deer-flow/blob/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/app/gateway/routers/thread_runs.py#L1496) | 使用 FastAPI |
| `RunManager._work` | [`run_agent`](https://github.com/bytedance/deer-flow/blob/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/packages/harness/deerflow/runtime/runs/worker.py#L1268) | 在后台任务里运行，[逐个取出事件](https://github.com/bytedance/deer-flow/blob/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/packages/harness/deerflow/runtime/runs/worker.py#L2175)再[发布](https://github.com/bytedance/deer-flow/blob/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/packages/harness/deerflow/runtime/runs/worker.py#L2203) |
| `StreamBridge` | [内存版](https://github.com/bytedance/deer-flow/blob/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/packages/harness/deerflow/runtime/stream_bridge/memory.py#L31)、[订阅](https://github.com/bytedance/deer-flow/blob/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/packages/harness/deerflow/runtime/stream_bridge/memory.py#L166) | 只保留最近的事件。重连太晚、内容已经删掉时，会明确告诉对方中间有缺失 |
| `format_sse` | [`format_sse`](https://github.com/bytedance/deer-flow/blob/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/app/gateway/services.py#L268) | 格式相同：event、data、id、空行 |
| `?after=N` | [`sse_consumer`](https://github.com/bytedance/deer-flow/blob/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/app/gateway/services.py#L3886) | 用 SSE 标准的 `Last-Event-ID` 请求头说明收到了哪里 |
| 关闭网页后继续运行 | [`sse_consumer`](https://github.com/bytedance/deer-flow/blob/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/app/gateway/services.py#L3886) | 可以设置成继续运行，或取消运行 |

## 6. 填空练习

打开 [practice.py](practice.py)，填 2 个空，然后运行：

```powershell
python check.py
```

## 7. 课后练习

**基础**：启动网页版，按 F12 打开开发者工具，切到"网络"，发一条消息，点开 `stream` 请求看原始内容。一共有几种 `event`？

<details><summary>答案</summary>

三种：`message`（一条新消息）、`state`（其他状态变化，例如产物清单）和 `end`（结束）。出错时最后一个会是 `error`。

</details>

**进阶 1**：事件一直留在内存里，服务跑久了会越占越多。改成只保留最近 100 次已结束的运行。

<details><summary>答案</summary>

```python
class TidyBridge(StreamBridge):
    def __init__(self, keep=100):
        super().__init__()
        self.keep = keep

    def finish(self, run_id):
        super().finish(run_id)
        with self.condition:
            ended = [key for key in self.events if key in self.ended]
            for key in ended[:-self.keep]:
                del self.events[key]
                self.ended.discard(key)
```

字典按放入的顺序保存，所以排在前面的是最早的。删掉后，再有人重连这次运行，`subscribe` 会出错，所以接口也要改成返回 404，提示历史已清理。

</details>

**进阶 2**：现在网页断线后只显示"连接中断"。让它自动重连。

<details><summary>提示</summary>

1. 在 `handle` 里记下最后一个 `id`。
2. 循环结束，但没收到 `end` 或 `error` 时，等 1 秒，再请求 `/api/runs/<runId>/stream?after=<最后的 id>`。
3. 限制次数，每次等久一点，避免服务器停了还一直重试。

</details>

**读源码**：看 DeerFlow 的[订阅代码](https://github.com/bytedance/deer-flow/blob/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/packages/harness/deerflow/runtime/stream_bridge/memory.py#L166)，找到 `StreamGap`。什么时候会产生它？

<details><summary>答案</summary>

要接着读的位置已经不在缓存里时，例如断线太久，旧事件已被删掉。它明确告诉对方"中间有缺失"，而不是假装内容是完整的。

</details>

## 8. 自测

1. 网页关掉后，agent 会停吗？
2. 为什么 `yield` 不能放在锁里面？
3. 心跳有什么用？

<details><summary>答案</summary>

1. 不会。它在自己的线程里运行，结果会存盘。要停止需要主动取消。
2. 接收很慢的网页会一直占着锁，agent 无法存入新消息，只能等待。
3. 避免长时间没有数据时，连接被中途断开。

</details>

下一课：[结课项目](../10_project/README.md)
