"""演示：函数怎样变成工具说明，以及沙箱怎样拦住越界路径。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import json
import tempfile

from minideer.sandbox import Sandbox, write_file

print("write_file 的工具说明（模型看到的全部内容，注意没有 ctx）：")
print(json.dumps(write_file.schema, ensure_ascii=False, indent=2))

with tempfile.TemporaryDirectory() as folder:
    box = Sandbox(Path(folder) / "workspace", Path(folder))
    box.write("/workspace/a.txt", "你好")
    print("\n正常读取：", box.read("/workspace/a.txt"))
    attempts = [("read", ["/workspace/../../secret.txt"]), ("read", ["C:/Windows/win.ini"]), ("write", ["/skills/x.md", "改掉"])]
    for action, args in attempts:
        try:
            getattr(box, action)(*args)
            print("没有拦住！", args)
        except PermissionError as error:
            print("已拦截：", error)
