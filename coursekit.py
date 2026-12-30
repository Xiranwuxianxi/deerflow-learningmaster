"""课程公用的检查工具，不属于要学的内容。"""
import contextlib
import importlib
import io
import sys
import tempfile
import threading
from pathlib import Path

MODULES = ["llm", "tools", "state", "middleware", "sandbox", "agent", "guards", "context", "skills", "memory", "subagent", "server", "factory"]


class Names:
    """把一个包里所有模块的名字放到一起，用 m.名字 访问。找不到就当作还没写。"""

    def __init__(self, package):
        self.package = package
        self.table = {}
        for module in MODULES:
            full = f"{package}.{module}"
            try:
                self.table.update(vars(importlib.import_module(full)))
            except ModuleNotFoundError as error:
                if error.name != full:
                    raise

    def __getattr__(self, name):
        if name in self.table:
            return self.table[name]
        raise NotImplementedError(f"{self.package} 里还没有 {name}")


def load():
    """默认检查 practice.py；加参数 answer 时检查参考答案。"""
    names = Names("minideer")
    if "answer" not in sys.argv[1:]:
        names.table.update(vars(importlib.import_module("practice")))
    return names


def run_checks(checks, names):
    """逐项运行检查，返回通过的数量。"""
    passed = 0
    for title, check in checks:
        with tempfile.TemporaryDirectory() as folder:
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    call_with_timeout(check, names, Path(folder))
            except NotImplementedError as error:
                print(f"[还没写] {title}：{error}")
            except AssertionError as error:
                print(f"[未通过] {title}：{error}")
            except Exception as error:
                print(f"[出错了] {title}：{type(error).__name__}: {error}")
            else:
                passed += 1
                print(f"[通过]   {title}")
    print(f"\n{passed}/{len(checks)} 通过")
    return passed


def call_with_timeout(check, names, folder, seconds=20):
    """写错循环条件时可能永远不结束，所以限制时间。"""
    errors = []

    def work():
        try:
            check(names, folder)
        except BaseException as error:
            errors.append(error)

    thread = threading.Thread(target=work, daemon=True)
    thread.start()
    thread.join(seconds)
    if thread.is_alive():
        raise AssertionError(f"{seconds} 秒还没结束，检查一下循环的结束条件")
    if errors:
        raise errors[0]


def main(checks):
    sys.stdout.reconfigure(errors="replace")
    raise SystemExit(0 if run_checks(checks, load()) == len(checks) else 1)
