"""第 3 课练习：多层嵌套和错误处理。写完运行 python check.py。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from functools import partial

from minideer.middleware import Middleware
from minideer.tools import Command


def wrap(middlewares, hook, core):
    """返回一个函数 f(request)。列表里的第一个中间件在最外层，core 在最里层。

    hook 是方法名，例如 "wrap_tool_call"。
    """
    # 空 1：从 core 开始，由内向外一层层包。
    #       提示：getattr(对象, "方法名") 取出方法；partial(f, handler=h) 提前填好 handler 参数。
    #       想一想：为什么要从后往前遍历？
    raise NotImplementedError("空 1：把 core 包起来")


class ToolErrorMiddleware(Middleware):
    def wrap_tool_call(self, request, handler):
        # 空 2：正常时返回 handler(request) 的结果。
        #       出错时返回 Command("Error: ...")，内容要包含工具名（request.name）和错误信息。
        raise NotImplementedError("空 2：处理工具错误")
