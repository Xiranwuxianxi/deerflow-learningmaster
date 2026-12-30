# 第 2 课：工具与沙箱

本课顺序：背景 → 基础知识 → 相关语法 → 一步步实现 → 对照 DeerFlow → 练习。

第 3、4 节的代码可以依次复制到同一个文件里运行，例如在本课文件夹新建 `try.py`。

## 1. 背景

### 1.1 工具说明和沙箱的来历

**工具说明。** 模型看不到函数的代码，只能通过文字说明了解有哪些工具。各家厂商的接口都用 [JSON Schema](https://json-schema.org/) 描述工具的参数。它是一种已有的标准，原本用来说明"一份 JSON 数据应该有哪些字段、是什么类型"，正好适合描述参数。

2024 年 11 月 25 日，Anthropic 公布了 [MCP](https://www.anthropic.com/news/model-context-protocol)，规定了程序怎样向 agent 提供工具。这样，别人写好的工具也可以直接接入。DeerFlow 支持 MCP。本课只写自己的工具，但两者使用的说明格式是一样的。

**沙箱。** 英文是 sandbox，原意是给孩子玩沙的沙池：

![沙滩上的绿色小桶和两把塑料铲子](https://live.staticflickr.com/1043/1032687817_65b4625ac6_b.jpg)

*照片：[Jon Evans](https://www.flickr.com/photos/37996584074@N01/1032687817)，[CC BY 2.0](https://creativecommons.org/licenses/by/2.0/)。*

在沙池里怎么玩都可以，沙子不会弄到外面。计算机领域借用了这个词：让程序在一个限定的范围里运行，做错了也不会影响外面。手机上的应用不能随意读取其他应用的数据，用的也是沙箱。

### 1.2 本课要解决的问题

第 1 课留下两个问题。

**工具说明要手写。** 加一个工具要改三处：函数、`TOOLS`、`TOOL_SCHEMAS`。如果改了函数却忘记改说明，模型会按旧的说明调用，结果出错。

**路径检查太简单。** 模型给出的路径不一定可靠：它可能记错，也可能受到网页内容的影响，去读不该读的文件。另外，以后会有多个对话，每个对话需要自己的文件夹。

本课解决这两个问题：从函数自动生成工具说明，并实现一个限制文件访问范围的沙箱。

## 2. 基础知识

### 2.1 工具说明的格式

模型看不到函数的代码，只能看到一份说明：

```json
{
  "type": "function",
  "function": {
    "name": "read_file",
    "description": "读取一个文本文件的全部内容",
    "parameters": {
      "type": "object",
      "properties": {"path": {"type": "string", "description": "文件路径"}},
      "required": ["path"]
    }
  }
}
```

- `name`、`description`：工具的名字和用途，模型根据它们选择工具。
- `parameters`：参数的说明，使用 JSON Schema 格式。
- `properties`：每个参数的类型和含义。
- `required`：必须填写的参数。

JSON Schema 是一种描述 JSON 数据结构的标准。常用类型有 `string`（文字）、`integer`（整数）、`number`（小数）、`boolean`（真假）、`array`（列表）。

### 2.2 绝对路径、相对路径和 `..`

- 绝对路径从根目录写起，例如 `C:/work/a.txt`。
- 相对路径从当前位置写起，例如 `a.txt`。
- `..` 表示上一级文件夹。`work/../secret.txt` 实际指向和 `work` 同级的 `secret.txt`。

利用 `..` 访问允许范围以外的文件，叫路径穿越，是一种常见的安全问题。

### 2.3 沙箱和虚拟路径

沙箱是一个受限制的环境，程序只能在里面活动。本课的沙箱只限制文件访问。

模型看到的路径是虚拟的，例如 `/workspace/a.txt`，由沙箱换算成真实路径，例如 `data/threads/t1/workspace/a.txt`。这样做有两个作用：

- 每个对话对应不同的真实文件夹，互不影响；
- 模型不知道电脑上的真实目录。

## 3. 相关语法

### 3.1 类型注解和文档字符串

```python
def read_file(path: str, limit: int = 100):
    """读取一个文本文件。

    path: 文件路径
    limit: 最多读多少行
    """
```

- `path: str` 表示 `path` 应该是字符串。Python 运行时不检查，但程序可以读到这个信息。
- 三个引号的字符串写在函数开头，叫文档字符串，用来说明函数的用途。

### 3.2 用 `inspect` 和 `typing` 查看函数

```python
import inspect
import typing

params = inspect.signature(read_file).parameters
print(list(params))                                   # 输出：['path', 'limit']
print(params["limit"].default)                        # 输出：100
print(params["path"].default is inspect.Parameter.empty)  # 输出：True
print(typing.get_type_hints(read_file)["limit"])      # 输出：<class 'int'>
print(inspect.getdoc(read_file).splitlines()[0])      # 输出：读取一个文本文件。
```

`inspect.Parameter.empty` 表示没有默认值，也就是必填参数。

### 3.3 装饰器

```python
def shout(func):
    print("正在处理", func.__name__)
    return func

@shout                       # 输出：正在处理 hello
def hello():
    return "你好"
```

`@shout` 写在函数上面，等于在定义之后执行 `hello = shout(hello)`。装饰器可以返回原来的函数，也可以返回别的对象。

### 3.4 `pathlib` 处理路径

```python
from pathlib import Path

Path("work").mkdir(exist_ok=True)      # 新建文件夹，已经存在也不报错
base = Path("work").resolve()          # resolve 得到完整的绝对路径，并算清 ..
inside = (base / "sub/a.txt").resolve()
outside = (base / "../secret.txt").resolve()

print(base in inside.parents)          # 输出：True
print(base in outside.parents)         # 输出：False
```

- `parents` 是这个路径的所有上级文件夹。
- 要先建好 `work` 再调用 `resolve()`。在 Windows 的 Python 3.9 上，文件夹不存在时得不到完整路径。

## 4. 一步步实现

### 第一部分：从函数生成工具说明

**第 1 步：取出名字、描述和参数名**

```python
def make_schema(func):
    description = inspect.getdoc(func).split("\n\n")[0]
    properties = {name: {} for name in inspect.signature(func).parameters}
    return {"name": func.__name__, "description": description, "parameters": {"type": "object", "properties": properties}}

print(make_schema(read_file)["description"])          # 输出：读取一个文本文件。
print(make_schema(read_file)["parameters"]["properties"])  # 输出：{'path': {}, 'limit': {}}
```

文档字符串用空行分成两部分，第一部分是工具的用途。

**第 2 步：加上类型和必填参数**

```python
JSON_TYPES = {str: "string", int: "integer", float: "number", bool: "boolean"}

def make_schema(func):
    hints = typing.get_type_hints(func)
    properties, required = {}, []
    for name, param in inspect.signature(func).parameters.items():
        properties[name] = {"type": JSON_TYPES[hints[name]]}
        if param.default is inspect.Parameter.empty:
            required.append(name)
    return {"name": func.__name__, "parameters": {"type": "object", "properties": properties, "required": required}}

print(make_schema(read_file)["parameters"]["properties"])  # 输出：{'path': {'type': 'string'}, 'limit': {'type': 'integer'}}
print(make_schema(read_file)["parameters"]["required"])    # 输出：['path']
```

`JSON_TYPES` 把 Python 类型换成 JSON Schema 的类型名。

**第 3 步：加上每个参数的说明**

```python
rest = inspect.getdoc(read_file).split("\n\n")[1]
notes = dict(line.split(":", 1) for line in rest.splitlines() if ":" in line)
print(notes)                 # 输出：{'path': ' 文件路径', 'limit': ' 最多读多少行'}
```

`split(":", 1)` 只在第一个冒号处分开，得到参数名和说明两部分，再由 `dict` 组成字典。

**第 4 步：处理 `ctx`**

有些工具需要用到沙箱。我们约定用名为 `ctx` 的参数传入，它由程序提供，不应该由模型填写，所以生成说明时要跳过它。把前面几步合起来：

```python
def make_schema(func):
    summary, _, rest = inspect.getdoc(func).partition("\n\n")
    notes = dict(line.split(":", 1) for line in rest.splitlines() if ":" in line)
    hints = typing.get_type_hints(func)
    properties, required = {}, []
    for name, param in inspect.signature(func).parameters.items():
        if name == "ctx":
            continue
        properties[name] = {"type": JSON_TYPES[hints[name]], "description": notes.get(name, "").strip()}
        if param.default is inspect.Parameter.empty:
            required.append(name)
    parameters = {"type": "object", "properties": properties, "required": required}
    return {"type": "function", "function": {"name": func.__name__, "description": summary, "parameters": parameters}}
```

`partition("\n\n")` 在第一个空行处把文档字符串分成三部分：空行前、空行本身、空行后。中间一部分用不到，所以变量名写成 `_`。

**第 5 步：把函数和说明放进一个对象**

工具的函数和说明总是一起使用，所以定义一个类来保存它们：

```python
from dataclasses import dataclass

@dataclass
class Tool:
    name: str
    schema: dict
    func: object
    needs_ctx: bool

    def invoke(self, args, ctx=None):
        if self.needs_ctx:
            return self.func(ctx=ctx, **args)
        return self.func(**args)
```

`@dataclass` 是 Python 自带的装饰器。写出字段名和类型，它会自动生成 `__init__`，所以可以直接写 `Tool(名字, 说明, 函数, 是否需要 ctx)`。

**第 6 步：写成装饰器**

```python
def tool(func):
    needs_ctx = "ctx" in inspect.signature(func).parameters
    return Tool(func.__name__, make_schema(func), func, needs_ctx)

@tool
def count_text(ctx, text: str):
    """统计文字的长度。

    text: 要统计的文字
    """
    return f"{ctx}：{len(text)} 个字"

print(count_text.name)                                                       # 输出：count_text
print(count_text.schema["function"]["parameters"]["properties"])             # 输出：{'text': {'type': 'string', 'description': '要统计的文字'}}
print(count_text.invoke({"text": "你好"}, ctx="测试"))                        # 输出：测试：2 个字
```

现在加一个工具只需要写一个函数。模型看到的说明里没有 `ctx`，执行时由程序传入。

[tools.py](../../minideer/tools.py) 是这几步的完整版本，另外支持列表类型的参数，以及默认值为 `None` 的参数。

### 第二部分：检查路径

**第 1 步：直接拼接**

```python
base = Path("work").resolve()

def resolve_path(name):
    return (base / name).resolve()

print(resolve_path("../secret.txt").parent == base.parent)  # 输出：True
```

结果跑到了 `work` 外面，没有起到限制作用。

**第 2 步：检查开头是否相同（不正确）**

```python
def resolve_path(name):
    real = (base / name).resolve()
    if not str(real).startswith(str(base)):
        raise PermissionError(f"路径越界：{name}")
    return real

print(resolve_path("../work-secret/a.txt").parent.name)     # 输出：work-secret
```

`work-secret` 也以 `work` 开头，所以没有被拦住。不能用文字的开头来判断路径。

**第 3 步：检查上级文件夹**

```python
def resolve_path(name):
    real = (base / name).resolve()
    if real != base and base not in real.parents:
        raise PermissionError(f"路径越界：{name}")
    return real

for name in ["a.txt", "../secret.txt", "../work-secret/a.txt"]:
    try:
        resolve_path(name)
        print("允许", name)
    except PermissionError as error:
        print(error)
# 输出：允许 a.txt
# 输出：路径越界：../secret.txt
# 输出：路径越界：../work-secret/a.txt
```

必须先用 `resolve()` 算出最终位置，再检查。

**第 4 步：支持多个文件夹和只读**

沙箱里有两个文件夹：`/workspace` 可以读写，`/skills` 只能读。用一个字典记录每个虚拟文件夹对应的真实位置，以及是否可写：

```python
Path("skills").mkdir(exist_ok=True)
mounts = {"/workspace": (Path("work"), True), "/skills": (Path("skills"), False)}

def resolve_path(mounts, virtual, write=False):
    for prefix, (folder, writable) in mounts.items():
        if virtual != prefix and not virtual.startswith(prefix + "/"):
            continue                                        # 不是这个文件夹，看下一个
        base = folder.resolve()
        real = (base / virtual[len(prefix) + 1:]).resolve()  # 去掉开头的 /workspace/
        if real != base and base not in real.parents:
            raise PermissionError(f"路径越界：{virtual}")
        if write and not writable:
            raise PermissionError(f"只读路径：{virtual}")
        return real
    raise PermissionError(f"没有这个文件夹：{virtual}")

print(resolve_path(mounts, "/workspace/a.txt") == Path("work").resolve() / "a.txt")  # 输出：True
for path in ["/workspace/../secret.txt", "/skills/a.md", "/etc/passwd"]:
    try:
        resolve_path(mounts, path, write=True)
    except PermissionError as error:
        print(error)
# 输出：路径越界：/workspace/../secret.txt
# 输出：只读路径：/skills/a.md
# 输出：没有这个文件夹：/etc/passwd
```

这里可以用 `startswith`，因为比较的是虚拟路径，而且末尾带有 `/`，`/workspace-other` 不会被误认为 `/workspace`。真实路径仍然用 `parents` 检查。

**第 5 步：写成沙箱和文件工具**

把路径检查放进一个类，所有文件操作都通过它：

```python
class Sandbox:
    def __init__(self, mounts):
        self.mounts = mounts

    def read(self, path):
        return resolve_path(self.mounts, path).read_text(encoding="utf-8")

    def write(self, path, content):
        resolve_path(self.mounts, path, write=True).write_text(content, encoding="utf-8")

class Context:
    def __init__(self, sandbox):
        self.sandbox = sandbox

@tool
def write_file(ctx, path: str, content: str):
    """写入文件。"""
    ctx.sandbox.write(path, content)
    return f"已写入 {path}"

ctx = Context(Sandbox(mounts))
print(write_file.invoke({"path": "/workspace/a.txt", "content": "你好"}, ctx))   # 输出：已写入 /workspace/a.txt
print(ctx.sandbox.read("/workspace/a.txt"))                                     # 输出：你好
```

工具函数里没有检查路径的代码，因为检查在沙箱里，以后增加新的文件工具也不会遗漏。

[sandbox.py](../../minideer/sandbox.py) 是完整版本，提供四个工具：`ls`（列出文件）、`read_file`、`write_file`、`str_replace`（替换一段文字，原文必须恰好出现一次，避免改错位置）。写文件时还加了锁，防止多个工具同时写同一个文件。

### 查看完整效果

```mermaid
flowchart LR
    F[Python 函数] -- "@tool" --> S[工具说明]
    S --> M[模型]
    M -- 工具名和路径 --> R[resolve_path<br/>检查路径]
    R -- 在范围内 --> D[(真实文件夹)]
    R -- 越界 --> E[报错]
```

```powershell
cd lessons/02_tools_sandbox
```

```powershell
python demo.py
```

程序会打印 `write_file` 的说明，然后演示一次正常读取和三次被拦住的访问。

### 为什么没有执行命令的工具

限制路径只对文件工具有效。如果允许执行命令，命令可以访问整台电脑，不经过我们的检查。要安全地执行命令，需要容器这类真正的隔离环境，所以本课程不提供这个工具。

## 5. 在 DeerFlow 中的对应

| 本课 | DeerFlow | 区别 |
|---|---|---|
| `/workspace` | [`replace_virtual_path`](https://github.com/bytedance/deer-flow/blob/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/packages/harness/deerflow/sandbox/tools.py#L851) | 分成 workspace、uploads、outputs 三个文件夹，都在 `/mnt/user-data` 下 |
| `resolve_path` | [`validate_local_tool_path`](https://github.com/bytedance/deer-flow/blob/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/packages/harness/deerflow/sandbox/tools.py#L1133) | 同样先拦路径穿越，再区分可写和只读；skills 只能读 |
| 四个文件工具 | [ls](https://github.com/bytedance/deer-flow/blob/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/packages/harness/deerflow/sandbox/tools.py#L3258)、[read_file](https://github.com/bytedance/deer-flow/blob/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/packages/harness/deerflow/sandbox/tools.py#L3661)、[write_file](https://github.com/bytedance/deer-flow/blob/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/packages/harness/deerflow/sandbox/tools.py#L3844)、[str_replace](https://github.com/bytedance/deer-flow/blob/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/packages/harness/deerflow/sandbox/tools.py#L4274) | 名字相同，另外还有 [bash](https://github.com/bytedance/deer-flow/blob/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/packages/harness/deerflow/sandbox/tools.py#L3164) 等 |
| `Sandbox` 类 | [`Sandbox`](https://github.com/bytedance/deer-flow/blob/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/packages/harness/deerflow/sandbox/sandbox.py#L64) | 是抽象接口，背后可以换成不同的实现 |

DeerFlow 有执行命令的 bash 工具，但直接在本机运行时，[bash 默认不可用](https://github.com/bytedance/deer-flow/blob/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/packages/harness/deerflow/sandbox/security.py#L9)，需要改用隔离的沙箱。

## 6. 填空练习

打开 [practice.py](practice.py)，填 6 个空，然后运行：

```powershell
python check.py
```

## 7. 课后练习

**基础**：写一个工具 `count_words`，返回某个文件有多少字符、多少行。

<details><summary>答案</summary>

```python
@tool
def count_words(ctx, path: str):
    """统计文件的字符数和行数。

    path: 文件路径
    """
    text = ctx.sandbox.read(path)
    return f"{len(text)} 个字符，{len(text.splitlines())} 行"
```

只写这一处，工具说明会自动生成。路径检查在 `ctx.sandbox.read` 里，工具本身不用再管。

</details>

**进阶**：文件有一万行时，`read_file` 会一次返回全部内容，消息列表会变得很长。写一个能分段读取的工具。

<details><summary>答案</summary>

```python
@tool
def read_lines(ctx, path: str, start: int = 1, count: int = 100):
    """读取文件的一部分，适合很长的文件。

    path: 文件路径
    start: 从第几行开始，从 1 数起
    count: 最多读多少行
    """
    lines = ctx.sandbox.read(path).splitlines()
    part = lines[start - 1:start - 1 + count]
    return "\n".join(part) + f"\n（共 {len(lines)} 行，当前是第 {start} 到 {start - 1 + len(part)} 行）"
```

最后一句很重要：模型要知道后面还有内容，才会继续读。

</details>

**读源码**：看 [`validate_local_tool_path`](https://github.com/bytedance/deer-flow/blob/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf/backend/packages/harness/deerflow/sandbox/tools.py#L1133) 的说明，列出哪些路径可写、哪些只读。和本课相比多了什么？

<details><summary>答案</summary>

`/mnt/user-data/*` 可读可写，`/mnt/skills/*` 和 `/mnt/acp-workspace/*` 只读，配置里自定义的挂载各自决定是否只读。多出来的主要是自定义挂载，可以把别的文件夹接进来。

</details>

## 8. 自测

1. 为什么要从函数生成工具说明？
2. 为什么不能用 `startswith` 判断路径？
3. 只限制路径，为什么不够支持 bash？

<details><summary>答案</summary>

1. 只维护一份，工具说明不会和代码对不上。
2. 名字相近的文件夹会被误放行，例如 `/work` 和 `/work-secret`。
3. 命令不经过路径检查，可以访问整台电脑。

</details>

下一课：[中间件](../03_middleware/README.md)
