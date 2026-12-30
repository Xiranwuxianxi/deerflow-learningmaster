"""中间件（第 3 课）：在不改循环的前提下，给每一步加上额外行为。"""
import json
from dataclasses import dataclass, replace
from functools import partial

from .tools import Command


@dataclass
class ModelRequest:
    messages: list
    tools: list
    system_prompt: str
    ctx: object

    def override(self, **changes):
        """返回修改后的副本。只影响这一次请求，不会改到已保存的状态。"""
        return replace(self, **changes)


@dataclass
class ToolRequest:
    call: dict
    ctx: object

    @property
    def name(self):
        return self.call["function"]["name"]

    @property
    def args(self):
        return json.loads(self.call["function"]["arguments"] or "{}")


class Middleware:
    """六个钩子。前四个返回状态更新（dict）或 None。"""

    def before_agent(self, ctx):
        """一次运行开始时，执行一次。"""

    def before_model(self, ctx):
        """每次调用模型之前。"""

    def after_model(self, ctx):
        """每次模型回复之后，执行工具之前。按相反顺序执行。"""

    def after_agent(self, ctx):
        """一次运行结束时，执行一次。按相反顺序执行。"""

    def wrap_model_call(self, request, handler):
        return handler(request)

    def wrap_tool_call(self, request, handler):
        return handler(request)


def wrap(middlewares, hook, core):
    """把 core 一层层包起来，列表里的第一个在最外层。"""
    handler = core
    for middleware in reversed(middlewares):
        handler = partial(getattr(middleware, hook), handler=handler)
    return handler


class ToolErrorMiddleware(Middleware):
    """工具报错时不崩溃，而是把错误告诉模型，让它自己改正。"""

    def wrap_tool_call(self, request, handler):
        try:
            return handler(request)
        except Exception as error:
            detail = str(error)[:500]
            return Command(f"Error: 工具 {request.name} 失败，{type(error).__name__}: {detail}。请检查参数，或换一种做法。")
