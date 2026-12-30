"""Skills（第 7 课）：提示词里只放目录，需要时模型自己读全文。"""
from pathlib import Path


def parse_skill(text):
    """解析 SKILL.md 开头两行 --- 之间的信息。格式不对时返回 None。"""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None
    meta = {}
    for line in lines[1:]:
        if line.strip() == "---":
            return meta if meta.get("name") and meta.get("description") else None
        key, colon, value = line.partition(":")
        if colon:
            meta[key.strip()] = value.strip()
    return None  # 没有找到结尾的 ---


def load_skills(folder):
    """扫描 <folder>/<skill 名>/SKILL.md，返回目录信息。"""
    skills = []
    for path in sorted(Path(folder).glob("*/SKILL.md")):
        meta = parse_skill(path.read_text(encoding="utf-8"))
        if meta:
            skills.append({"name": meta["name"], "description": meta["description"], "path": f"/skills/{path.parent.name}/SKILL.md"})
    return skills


def skills_prompt(skills):
    if not skills:
        return ""
    items = "\n".join(f"- {s['name']}：{s['description']}（{s['path']}）" for s in skills)
    return f"<skills>\n任务和下面某项匹配时，先用 read_file 读取对应文件，再按里面的步骤做。\n{items}\n</skills>"
