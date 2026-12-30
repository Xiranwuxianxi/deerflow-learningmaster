"""沙箱（第 2 课）：模型只能看到虚拟路径，每个对话有自己的文件夹。

注意：这里只限制文件路径，不是真正的隔离，所以故意不提供执行命令的工具。
"""
import threading
from pathlib import Path

from .tools import Command, tool


def resolve_path(mounts, virtual, write=False):
    """虚拟路径 -> 真实路径。mounts 形如 {"/workspace": (真实文件夹, 是否可写)}。"""
    virtual = virtual.replace("\\", "/")
    if not virtual.startswith("/"):
        virtual = "/workspace/" + virtual
    for prefix, (folder, writable) in mounts.items():
        if virtual != prefix and not virtual.startswith(prefix + "/"):
            continue
        base = Path(folder).resolve()
        # resolve() 会算清 .. 和符号链接，之后再检查有没有跑出去。
        real = (base / virtual[len(prefix) + 1:]).resolve()
        if real != base and base not in real.parents:
            raise PermissionError(f"路径越界：{virtual}")
        if write and not writable:
            raise PermissionError(f"只读路径：{virtual}")
        return real
    raise PermissionError(f"只能访问 {'、'.join(mounts)}：{virtual}")


class Sandbox:
    def __init__(self, workspace, skills_dir=None):
        Path(workspace).mkdir(parents=True, exist_ok=True)
        self.mounts = {"/workspace": (workspace, True)}
        if skills_dir:
            self.mounts["/skills"] = (skills_dir, False)
        self.lock = threading.Lock()  # 工具会并行执行，写文件时要排队

    def read(self, path):
        return resolve_path(self.mounts, path).read_text(encoding="utf-8")

    def write(self, path, content):
        real = resolve_path(self.mounts, path, write=True)
        with self.lock:
            real.parent.mkdir(parents=True, exist_ok=True)
            real.write_text(content, encoding="utf-8")

    def replace(self, path, old, new):
        real = resolve_path(self.mounts, path, write=True)
        with self.lock:
            text = real.read_text(encoding="utf-8")
            if text.count(old) != 1:
                raise ValueError(f"原文出现了 {text.count(old)} 次，必须恰好 1 次，请提供更长的片段")
            real.write_text(text.replace(old, new), encoding="utf-8")

    def list(self, path):
        folder = resolve_path(self.mounts, path)
        return sorted(p.name + ("/" if p.is_dir() else "") for p in folder.iterdir())


@tool
def ls(ctx, path: str = "/workspace"):
    """列出文件夹里的内容。

    path: 文件夹路径
    """
    return "\n".join(ctx.sandbox.list(path)) or "（空文件夹）"


@tool
def read_file(ctx, path: str):
    """读取一个文本文件的全部内容。

    path: 文件路径，例如 /workspace/sales.txt
    """
    return ctx.sandbox.read(path)


@tool
def write_file(ctx, path: str, content: str):
    """新建文件或覆盖整个文件。只改一小段时用 str_replace。

    path: 文件路径，必须在 /workspace 下
    content: 完整的文件内容
    """
    ctx.sandbox.write(path, content)
    return Command(f"已写入 {path}，共 {len(content)} 个字符", {"artifacts": [path]})


@tool
def str_replace(ctx, path: str, old: str, new: str):
    """替换文件里的一段文字，原文必须恰好出现一次。

    path: 文件路径
    old: 要被替换的原文
    new: 新内容
    """
    ctx.sandbox.replace(path, old, new)
    return Command(f"已修改 {path}", {"artifacts": [path]})


FILE_TOOLS = [ls, read_file, write_file, str_replace]
