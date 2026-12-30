"""第 7 课练习：skill 目录和记忆解析。写完运行 python check.py。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import json


def parse_skill(text):
    """解析 SKILL.md 开头两行 --- 之间的信息。

    输入：
        ---
        name: weekly-report
        description: 写周报时使用
        ---
        正文……
    输出：{"name": "weekly-report", "description": "写周报时使用"}

    第一行不是 ---、没有结尾的 ---、缺少 name 或 description 时，返回 None。
    """
    # 提示：line.partition(":") 只在第一个冒号处切开。
    raise NotImplementedError("空 1：解析 skill")


def skills_prompt(skills):
    """把 skill 列表变成提示词。skills 的每一项有 name、description、path。

    空列表返回 ""。否则要写清楚：什么时候用、用哪个工具读，以及每个 skill 的三项信息。
    """
    raise NotImplementedError("空 2：生成目录")


def parse_facts(text):
    """从模型回复里取出事实列表。

    期望的回复：{"facts": ["用户偏好简短的回答"]}
    但模型可能在前后加解释或代码块，也可能什么都不返回（text 是 None）。
    只要解析不出来，就返回 []。列表里不是文字的项要去掉。
    """
    # 提示：text.index("{") 是第一个 { 的位置，text.rindex("}") 是最后一个 } 的位置。
    raise NotImplementedError("空 3：解析记忆")
