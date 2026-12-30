"""课程干净版的保存、对比和导出。你写的内容不会被修改或删除。

python tools/clean_copy.py diff             看自己改了、加了、删了哪些文件
python tools/clean_copy.py export <文件夹>   把干净版导出到新文件夹，用来发布
python tools/clean_copy.py save --force     用现在的内容更新干净版（上一版会留作备份）
"""
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ZIP = ROOT / "tools" / "clean.zip"
BACKUP = ROOT / "tools" / "clean.previous.zip"
LOCAL_ONLY = {"tools", "发布说明.md", ".git", ".vscode", ".idea"}  # 只在本机用，不进入干净版
GENERATED = {"__pycache__", "data"}                                # 运行时产生的
GENERATED_FILES = {"lessons/01_agent_loop/workspace/report.txt"}


def current():
    """现在的课程文件：{相对路径: 内容}。"""
    files = {}
    for path in sorted(ROOT.rglob("*")):
        parts = path.relative_to(ROOT).parts
        name = "/".join(parts)
        if path.is_file() and parts[0] not in LOCAL_ONLY and not GENERATED & set(parts) and name not in GENERATED_FILES:
            files[name] = path.read_bytes()
    return files


def saved():
    if not ZIP.exists():
        raise SystemExit("还没有干净版，先运行：python tools/clean_copy.py save")
    with zipfile.ZipFile(ZIP) as archive:
        return {name: archive.read(name) for name in archive.namelist()}


def show_diff():
    now, clean = current(), saved()
    groups = {
        "修改": [name for name in now if name in clean and now[name] != clean[name]],
        "新增": [name for name in now if name not in clean],
        "删除": [name for name in clean if name not in now],
    }
    for title, names in groups.items():
        for name in names:
            print(f"[{title}] {name}")
    print(f"共 {sum(map(len, groups.values()))} 处和干净版不同")


def save(force):
    if ZIP.exists():
        show_diff()
        if not force:
            raise SystemExit("已经有干净版。确认上面的改动都要发布，再加 --force")
        ZIP.replace(BACKUP)
    files = current()
    with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    print(f"已保存干净版，共 {len(files)} 个文件")


def export(target):
    target = Path(target).resolve()
    if target.exists() and any(target.iterdir()):
        raise SystemExit(f"{target} 不是空文件夹，换一个新的")
    files = saved()
    for name, content in files.items():
        path = target / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    print(f"已导出 {len(files)} 个文件到 {target}，不包含你写的内容")


def main():
    sys.stdout.reconfigure(errors="replace")
    args = sys.argv[1:]
    if args == ["diff"]:
        show_diff()
    elif args in (["save"], ["save", "--force"]):
        save("--force" in args)
    elif len(args) == 2 and args[0] == "export":
        export(args[1])
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
