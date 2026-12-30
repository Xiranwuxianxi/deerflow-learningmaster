# 第 10 课：手写整个项目

本课顺序：背景 → 项目结构 → 准备工作 → 分步实现 → 运行 → 扩展。

## 1. 背景

前 9 课分别实现了 agent 的各个部分，每课只填写了关键的几行。本课从空文件夹开始，把这些部分全部写出来，并组合成一个完整的程序，放在 [mydeer](mydeer/) 里。

完成后，它具有以下功能：读写文件、按 skill 的步骤做事、使用子 agent、保存长期记忆、压缩长对话、停止重复的请求，并提供网页界面。只使用 Python 标准库。

本课没有新的基础知识，用到的内容都在前面讲过：

| 需要复习的内容 | 在哪一课 |
|---|---|
| Python 基础语法 | 准备课 1 |
| 调用云端的模型 | 准备课 2 |
| 消息格式、工具调用 | 第 1 课第 2 节 |
| 装饰器、`inspect`、路径 | 第 2 课第 3 节 |
| `partial`、类的继承 | 第 3 课第 3 节 |
| 字典的复制和推导式 | 第 4 课第 3 节 |
| 线程、线程池 | 第 8 课第 3 节 |
| 生成器、`Condition` | 第 9 课第 3 节 |

## 2. 项目结构

```mermaid
flowchart TD
    W[index.html] <-- SSE --> SV[server.py]
    SV --> FA[factory.py<br/>组装]
    FA --> AG[agent.py<br/>循环]
    AG --> LL[llm.py]
    AG --> TO[tools.py]
    AG --> MW[middleware.py]
    AG --> ST[state.py]
    TO --> SB[sandbox.py]
    TO --> SU[subagent.py]
    SU -. 再创建一个 .-> AG
    MW --> G[guards.py]
    MW --> CX[context.py]
    MW --> ME[memory.py]
    FA --> SK[skills.py]
```

连线表示两个部分有直接的联系。`factory.py` 负责创建各个部分并组合起来，`agent.py` 是中心。

### 相关语法：包和相对导入

一个包含 `__init__.py` 的文件夹叫包。`mydeer` 就是一个包，里面的文件互相使用时这样写：

```python
from .llm import user        # 从同一个包的 llm.py 导入 user
```

开头的点表示"当前这个包"。因此不能直接运行 `python agent.py`，要用 `python -m mydeer` 运行整个包，它会执行包里的 `__main__.py`。

## 3. 准备工作

一共 9 个里程碑，要按顺序写，因为后面的会用到前面的。每完成一个，就运行对应的验收，例如第 3 个：

```powershell
cd lessons/10_project
```

```powershell
python acceptance.py 3
```

不带编号会检查全部：

```powershell
python acceptance.py
```

建议的做法：

1. 先看这一步的接口，自己写。
2. 不会写时，回去看那一课的讲义，先不看代码。
3. 仍然不会，再看 [minideer](../../minideer/) 里的同名文件。看完关掉，自己重写，不要复制。
4. 内部怎么写都可以，只要接口一致、验收通过。

## 4. 分步实现

验收只检查下面列出的名字和行为。

### 里程碑 1：工具和沙箱（第 1、2 课）

| 文件 | 接口 | 说明 |
|---|---|---|
| `llm.py` | `user(text)`、`say(text)` | 拼出用户消息、模型回答 |
| | `ask_tool(name, call_id="call_1", /, **args)` | 拼出一次工具请求。`/` 前面的参数只按位置传 |
| | `ask_tools(*replies)` | 把多条工具请求合并成一条 |
| | `ScriptedModel(*replies)` | 按顺序返回预先写好的回复，用完后重复最后一条。`.seen` 记录每次收到的消息 |
| | `demo_model(messages, tools)` | 离线演示用的模型，启动程序时默认使用。有工具时，先请求 `write_file` 把用户的话写进 `/workspace/note.txt`，看到结果后回答；没有工具时（写摘要、提取记忆），返回 `{"facts": []}` |
| | `real_model(messages, tools)` | 读取 `LLM_BASE_URL`、`LLM_API_KEY`、`LLM_MODEL`，调用 `/chat/completions` |
| `tools.py` | `Command(content="", update={}, end=False)` | 工具的返回值：文字、状态更新、是否暂停 |
| | `tool(func)` | 装饰器，得到有 `name`、`description`、`parameters`、`schema`、`invoke(args, ctx)` 的对象 |
| | `write_todos(ctx, todos)` | 更新待办清单 |
| `sandbox.py` | `resolve_path(mounts, virtual, write=False)` | 越界或写只读位置时抛 `PermissionError` |
| | `Sandbox(workspace, skills_dir=None)` | 有 `read`、`write`、`replace`、`list` 四个方法 |
| | `FILE_TOOLS` | 列表：`ls`、`read_file`、`write_file`、`str_replace` |

提示：`Command` 的 `update` 默认值要用 `field(default_factory=dict)`，否则 dataclass 会报错。

### 里程碑 2：状态（第 5 课）

| 文件 | 接口 | 说明 |
|---|---|---|
| `state.py` | `new_state()` | 字段：`messages`、`artifacts`、`todos`、`summary`、`reminder` |
| | `add_messages`、`merge_unique` | 两个 reducer |
| | `Overwrite(value)`、`apply_update(state, update)` | 直接替换、合并更新 |
| | `Checkpointer(folder=None)` | `load(thread_id)`、`save(thread_id, state)`。没给文件夹时存在内存里。编号不合法时抛 `ValueError` |

### 里程碑 3：循环和中间件（第 1、3 课）

| 文件 | 接口 | 说明 |
|---|---|---|
| `middleware.py` | `Middleware` | 六个钩子，默认什么都不做 |
| | `wrap(middlewares, hook, core)` | 逐层包裹，列表的第一个在最外层 |
| | `ToolErrorMiddleware` | 错误变成以 `Error` 开头的消息 |
| `agent.py` | `Agent(model, tools=(), middlewares=(), system_prompt="", max_turns=20, checkpointer=None)` | |
| | `.stream(user_input, thread_id="default", sandbox=None, cancel=None)` | 逐个产出事件 |
| | `.run(...)` | 参数相同，返回最后一个事件 |

事件有三种：

```python
{"type": "message", "message": {...}}           # 多了一条消息
{"type": "state", "changed": {"todos": [...]}}  # 其他字段变了
{"type": "end", "reason": "completed", "state": {...}}
```

`reason` 有四种：`completed`（完成）、`waiting`（等用户回答）、`cancelled`（被取消）、`max_turns`（达到轮数上限）。

钩子收到的 `ctx` 至少有 `thread_id`、`state`、`sandbox`、`run`（本次运行专用的字典）、`cancel`（`threading.Event`）。

提示：这是最难的一步。先写不带中间件的循环，验收能过几项是几项；再加 `wrap`；最后加前后四个钩子。

### 里程碑 4：防护（第 4 课）

`guards.py`：`fingerprint(calls)`、`LoopDetectionMiddleware(warn=3, limit=5)`、`repair(messages)`、`DanglingToolCallMiddleware`、`ask_clarification`（工具）、`ClarificationMiddleware`。

### 里程碑 5：上下文（第 6 课）

`context.py`：`find_cutoff(messages, keep)`、`SummarizationMiddleware(model, trigger=32000, keep=10)`、`DynamicContextMiddleware(memory_store=None)`。

### 里程碑 6：Skills 和记忆（第 7 课）

| 文件 | 接口 |
|---|---|
| `skills.py` | `parse_skill(text)`、`load_skills(folder)`、`skills_prompt(skills)` |
| `memory.py` | `parse_facts(text)`、`MemoryStore(path)`（`load`、`add`）、`MemoryQueue(store, model, delay=30)`（`add(thread_id, messages)`、`flush`）、`MemoryMiddleware(queue)` |

### 里程碑 7：子 agent（第 8 课）

`subagent.py`：`pick_child_tools(tools)`、`run_child(ctx, model, tools, middlewares, prompt, max_turns=15)`、`make_task_tool(model, tools, make_middlewares, max_turns=15)`、`limit_calls(calls, allowed)`、`SubagentLimitMiddleware(max_concurrent=3, max_total=6)`。

### 里程碑 8：服务和网页（第 9 课）

`server.py`：`format_sse(event, data, event_id=None)`、`StreamBridge`（`open`、`publish`、`finish`、`subscribe`）、`ThreadBusy`、`RunManager(app, bridge)`（`start(thread_id, text)` 返回运行编号、`cancel(run_id)`）、`make_server(app, port=8000)`。

| HTTP 接口 | 作用 |
|---|---|
| `GET /` | 网页 |
| `GET /api/threads/<id>` | 读取对话状态 |
| `POST /api/threads/<id>/runs/stream` | 发消息 `{"message": "..."}`，返回 SSE，响应头 `X-Run-Id` 是运行编号 |
| `GET /api/runs/<id>/stream?after=N` | 断线后继续 |
| `POST /api/runs/<id>/cancel` | 取消 |

出错时的状态码：内容不对 400、不是本机或不是 JSON 403、没有这个地址 404、对话正在运行 409。

网页不是本课的重点，可以把 [index.html](../../minideer/index.html) 直接复制过来用。

### 里程碑 9：组装

前面 8 个里程碑写好了各个部分，但它们还没有连在一起。这一步写一个函数，把它们创建出来并组合好，以后只要调用这个函数，就能得到完整的 agent。

**接口**

`factory.py`：`create_mini_deer(model, data_dir, skills_dir=..., summary_trigger=32000, memory_delay=30)`，返回的对象有：

- `sandbox(thread_id)`：这个对话的沙箱；
- `run(text, thread_id="default", cancel=None)` 和 `stream(...)`；
- `close()`：退出前处理完还没提取的记忆；
- `agent.checkpointer`：服务层读取对话状态时要用。

还要在 `mydeer/skills/weekly-report/SKILL.md` 放一个 skill。验收会用到它，正文里要包含"待补充"三个字，可以复制 [minideer 里的](../../minideer/skills/weekly-report/SKILL.md)。

**第 1 步：按依赖关系创建**

一个部分需要用到另一个部分时，被用到的要先创建：

| 顺序 | 创建什么 | 需要用到 |
|---|---|---|
| 1 | `MemoryStore`、`MemoryQueue` | 保存记忆的文件、模型 |
| 2 | 基础工具的列表：文件工具、`write_todos`、`ask_clarification` | |
| 3 | `task` 工具 | 模型、基础工具、子 agent 的中间件 |
| 4 | 主 agent 的工具：基础工具加上 `task` | 第 2、3 项 |
| 5 | 中间件的列表 | 第 1 项 |
| 6 | 提示词：基本要求加上 skill 目录 | `skills_dir` |
| 7 | `Agent` | 模型、第 4 到 6 项、`Checkpointer` |

**第 2 步：每个对话使用自己的沙箱**

`Agent` 只创建一次，所有对话共用。沙箱不能共用，否则不同对话的文件会混在一起。所以返回的对象在每次运行时，根据 `thread_id` 创建对应的沙箱，再传给 `agent.run`：

```text
data/
  memory.json                     长期记忆，所有对话共用
  checkpoints/                    每个对话的状态
  threads/<对话编号>/workspace/    每个对话的文件
```

**第 3 步：确定中间件的顺序**

中间件的顺序会影响结果。判断时使用第 3 课的两条规则：

- `wrap_` 开头的钩子，列表里靠前的在外层，先处理请求，最后得到结果；
- `after_` 开头的钩子倒序执行，列表里靠后的先执行。

一共有 8 个中间件：`ToolErrorMiddleware`、`DanglingToolCallMiddleware`、`LoopDetectionMiddleware`、`SummarizationMiddleware`、`DynamicContextMiddleware`、`MemoryMiddleware`、`SubagentLimitMiddleware`、`ClarificationMiddleware`。先自己排好，写下每个位置的理由，再看下面的说明。

<details>
<summary>顺序和理由</summary>

| 位置 | 中间件 | 使用的钩子 | 为什么在这里 |
|---|---|---|---|
| 1 | `ToolError` | `wrap_tool_call` | 在最外层，工具和里面的中间件出错时，它都能处理 |
| 2 | `DanglingToolCall` | `wrap_model_call` | 先修复历史，后面的中间件再加入其他内容 |
| 3 | `LoopDetection` | `after_model`、`wrap_model_call` | `after_model` 倒序执行，所以它在提问和子任务数量处理完之后才计数，计入的是真正要执行的请求 |
| 4 | `Summarization` | `before_model`、`wrap_model_call` | 在 `DynamicContext` 外层，先把摘要加到消息的开头 |
| 5 | `DynamicContext` | `before_agent`、`wrap_model_call` | 后加到开头，所以日期和记忆排在摘要前面。它们在一个对话里不变，而摘要会变。不变的放在前面，才能使用缓存 |
| 6 | `Memory` | `after_agent` | 只在运行结束时执行，和其他中间件没有先后关系 |
| 7 | `SubagentLimit` | `after_model` | 在处理提问之后执行：如果模型要提问，同时发出的子任务已经去掉，不应该占用数量 |
| 8 | `Clarification` | `after_model`、`wrap_tool_call` | `after_model` 最先执行，先判断是否要提问 |

按这个顺序，最后发给模型的内容是：

```text
system 消息（基本要求 + skill 目录）
日期和长期记忆
更早对话的摘要（压缩之后才有）
最近的消息
重复请求的提醒（需要时才有）
```

</details>

写完后可以和 [factory.py](../../minideer/factory.py) 对照。

**第 4 步：核对一条消息的完整过程**

组装好之后，回到第 1 课的例子："看看 sales.txt，哪家公司营收最高？把结论写进 report.txt。" 先自己说出这条消息依次经过哪些文件，再看答案。

<details>
<summary>一条消息经过哪些文件</summary>

| 步骤 | 文件 | 做什么 |
|---|---|---|
| 1 | `index.html` | 把消息发给 `POST /api/threads/<id>/runs/stream` |
| 2 | `server.py` | 检查请求，`RunManager` 确认这个对话没有在运行，创建后台线程 |
| 3 | `factory.py` | 根据对话编号创建沙箱，调用 `agent.stream` |
| 4 | `state.py` | 读取这个对话的状态，加上新消息并保存 |
| 5 | `context.py` | 第一次对话时生成日期和记忆的提醒；消息太长时压缩 |
| 6 | `guards.py`、`context.py` | 调用模型前，修复历史，加上摘要和提醒 |
| 7 | `llm.py` | 调用模型，得到读取文件的请求 |
| 8 | `guards.py`、`subagent.py` | 检查回复：是否在提问，子任务是否太多，是否重复 |
| 9 | `middleware.py`、`tools.py`、`sandbox.py` | 执行 `read_file`：处理可能的错误，检查路径，读取文件 |
| 10 | `state.py` | 把工具结果加进状态并保存 |
| 11 | `agent.py` | 回到第 5 步，直到模型的回复里没有工具请求 |
| 12 | `memory.py` | 把对话放进队列，等待提取记忆 |

第 4 步之后，每增加一条消息，`agent.py` 都会产生一个事件，`server.py` 把它发给 `index.html` 显示。

</details>

## 5. 运行

把 [`__main__.py`](../../minideer/__main__.py) 复制到 `mydeer`，它只负责读命令行参数。然后：

```powershell
python -m mydeer
```

网页版：

```powershell
python -m mydeer --serve
```

换成云端的模型。先按照[准备课 2](../00b_cloud_model/README.md) 设置好 API Key，会消耗你自己的额度：

```powershell
python -m mydeer --serve --real
```

完成后的网页是这样的（截图使用的是按固定规则回复的模拟模型）：

![网页里依次显示用户的要求、读取文件、写入文件和最后的结论](../../images/web-sales.png)

对话、文件和记忆默认保存在当前文件夹的 `data` 里。

## 6. 完成标准

- [ ] `python acceptance.py` 全部通过
- [ ] 能在网页里聊天，刷新后历史还在
- [ ] 不看资料，能画出第 2 节的结构图，并说清楚一条消息经过了哪些文件
- [ ] 能说出每个中间件的位置为什么不能随便换

## 7. 继续扩展

按兴趣选，每个都对应 DeerFlow 的一项真实功能：

| 方向 | 做什么 | 参考 |
|---|---|---|
| 长输出 | 工具结果太长时存进文件（第 6 课进阶 1） | [tool_output_budget](https://github.com/bytedance/deer-flow/blob/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/packages/harness/deerflow/agents/middlewares/tool_output_budget_middleware.py) |
| 标题 | 第一轮对话后，自动生成对话标题 | [title](https://github.com/bytedance/deer-flow/blob/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/packages/harness/deerflow/agents/middlewares/title_middleware.py) |
| 预算 | 一次运行超过一定 token 数时停下 | [token_budget](https://github.com/bytedance/deer-flow/blob/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/packages/harness/deerflow/agents/middlewares/token_budget_middleware.py) |
| 收尾 | 子任务用完后，让模型用已有结果回答（第 8 课进阶） | [subagent_limit](https://github.com/bytedance/deer-flow/blob/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/packages/harness/deerflow/agents/middlewares/subagent_limit_middleware.py#L272) |
| 重连 | 网页断线后自动接上（第 9 课进阶 2） | [stream_bridge](https://github.com/bytedance/deer-flow/blob/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/packages/harness/deerflow/runtime/stream_bridge/memory.py#L166) |
| 组装方式 | 用开关决定启用哪些功能 | [factory](https://github.com/bytedance/deer-flow/blob/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/packages/harness/deerflow/agents/factory.py#L211-L250) |

## 8. 这个版本没有实现的功能

完成本课后，可以继续阅读 DeerFlow 的源码。和 DeerFlow 相比，这个版本没有：

- 真正隔离的沙箱，所以不能执行命令；
- 登录和多用户；
- 联网搜索、MCP 工具、上传文件、识别图片；
- 模型逐字输出，现在是一条消息完整后才显示；
- 多个服务进程，对话和事件都只在一个进程里。
