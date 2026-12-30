"""第 2 课练习：工具说明和路径检查。写完运行 python check.py。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import inspect
import typing

from minideer.tools import Tool, json_type


def tool(func):
    summary, _, rest = (inspect.getdoc(func) or "").partition("\n\n")
    # notes 形如 {"path": " 文件路径"}
    notes = dict(line.split(":", 1) for line in rest.splitlines() if ":" in line)
    hints = typing.get_type_hints(func)          # {"path": str, ...}
    params = inspect.signature(func).parameters  # 参数名 -> 参数信息

    properties, required = {}, []
    for name, param in params.items():
        # 空 1：ctx 由框架传入，不能出现在工具说明里，跳过它。
        # 空 2：填 properties[name]，包含 json_type(...) 的结果和 description。
        # 空 3：没有默认值的参数，加进 required。
        #       提示：param.default is inspect.Parameter.empty 表示没有默认值。
        raise NotImplementedError("空 1 到空 3：生成参数说明")

    parameters = {"type": "object", "properties": properties, "required": required}
    return Tool(func.__name__, summary, parameters, func, "ctx" in params)


def resolve_path(mounts, virtual, write=False):
    """mounts 形如 {"/workspace": (真实文件夹, 是否可写)}。"""
    virtual = virtual.replace("\\", "/")
    if not virtual.startswith("/"):
        virtual = "/workspace/" + virtual
    for prefix, (folder, writable) in mounts.items():
        if virtual != prefix and not virtual.startswith(prefix + "/"):
            continue
        base = Path(folder).resolve()
        # 空 4：算出真实路径 real。
        # 空 5：real 不在 base 里面时，抛 PermissionError。
        #       提示：real.parents 是它所有的上级文件夹。
        # 空 6：要写入但这里只读时，抛 PermissionError。最后返回 real。
        raise NotImplementedError("空 4 到空 6：检查路径")
    raise PermissionError(f"只能访问 {'、'.join(mounts)}：{virtual}")
