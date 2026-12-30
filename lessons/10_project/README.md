# 第 10 课：手写整个项目

本课顺序：背景 → 项目结构 → 准备工作 → 分步实现 → 运行 → 扩展。

## 1. 背景

前 9 课分别实现了 agent 的各个部分，每课只填写了关键的几行。本课从空文件夹开始，把这些部分全部写出来，并组合成一个完整的程序，放在 [mydeer](mydeer/) 里。

完成后，它具有以下功能：读写文件、按 skill 的步骤做事、使用子 agent、保存长期记忆、压缩长对话、停止重复的请求，并提供网页界面。只使用 Python 标准库。

本课没有新的基础知识，用到的内容都在前面讲过：

| 需要复习的内容 | 在哪一课 |
|---|---|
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

`factory.py`：`create_mini_deer(model, data_dir, skills_dir=..., summary_trigger=32000, memory_delay=30)`，返回的对象有：

- `sandbox(thread_id)`：这个对话的沙箱；
- `run(text, thread_id="default", cancel=None)` 和 `stream(...)`；
- `close()`：退出前处理完还没提取的记忆；
- `agent.checkpointer`：服务层读取对话状态时要用。

还要在 `mydeer/skills/weekly-report/SKILL.md` 放一个 skill。验收会用到它，正文里要包含"待补充"三个字，可以复制 [minideer 里的](../../minideer/skills/weekly-report/SKILL.md)。

关键是中间件的顺序。先自己排，写下每个位置的理由，再和 [factory.py](../../minideer/factory.py) 里的注释对照。

## 5. 运行

把 [`__main__.py`](../../minideer/__main__.py) 复制到 `mydeer`，它只负责读命令行参数。然后：

```powershell
python -m mydeer
```

网页版：

```powershell
python -m mydeer --serve
```

换成真实模型（会消耗你自己的额度）：

```powershell
python -m mydeer --serve --real
```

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
