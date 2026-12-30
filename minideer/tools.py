"""工具层（第 2 课）：把普通函数变成模型能看懂的工具。"""
import inspect
import typing
from dataclasses import dataclass, field

JSON_TYPES = {str: "string", int: "integer", float: "number", bool: "boolean"}


@dataclass
class Command:
    """工具除了返回文字，还可以更新状态（update），或结束本次运行（end）。"""

    content: str = ""
    update: dict = field(default_factory=dict)
    end: bool = False


@dataclass
class Tool:
    name: str
    description: str
    parameters: dict
    func: typing.Callable
    needs_ctx: bool = False

    @property
    def schema(self):
        function = {"name": self.name, "description": self.description, "parameters": self.parameters}
        return {"type": "function", "function": function}

    def invoke(self, args, ctx=None):
        return self.func(ctx=ctx, **args) if self.needs_ctx else self.func(**args)


def json_type(hint):
    """Python 类型 -> JSON Schema 类型。"""
    if typing.get_origin(hint) is typing.Union:  # 默认值为 None 的参数，类型是 Optional[X]，取出 X
        hint = typing.get_args(hint)[0]
    if hint is list or typing.get_origin(hint) is list:
        return {"type": "array", "items": {"type": "string"}}
    return {"type": JSON_TYPES.get(hint, "string")}


def tool(func):
    """装饰器：从函数签名和文档字符串生成工具说明。

    文档字符串第一段是工具描述，后面每行"参数名: 说明"描述一个参数。
    名为 ctx 的参数由框架传入，模型看不到它。
    """
    summary, _, rest = (inspect.getdoc(func) or "").partition("\n\n")
    notes = dict(line.split(":", 1) for line in rest.splitlines() if ":" in line)
    hints = typing.get_type_hints(func)
    params = inspect.signature(func).parameters

    properties, required = {}, []
    for name, param in params.items():
        if name == "ctx":
            continue
        properties[name] = {**json_type(hints.get(name, str)), "description": notes.get(name, "").strip()}
        if param.default is inspect.Parameter.empty:
            required.append(name)

    parameters = {"type": "object", "properties": properties, "required": required}
    return Tool(func.__name__, summary, parameters, func, "ctx" in params)


@tool
def write_todos(ctx, todos: list):
    """记录或更新任务清单。任务有三步以上时使用。

    todos: 完整清单，每项形如"[完成] 收集数据"或"[进行中] 写报告"
    """
    return Command(f"清单已更新，共 {len(todos)} 项", {"todos": todos})
