"""检查练习：python check.py。检查参考答案：python check.py answer。"""
import importlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1])]

from coursekit import run_checks


def check_message(m, folder):
    assert m.make_message("user", "在吗") == {"role": "user", "content": "在吗"}, "字典的键或值不对"
    assert m.make_message("user") == {"role": "user", "content": "你好"}, "不传 content 时，应该使用默认值"


def check_count(m, folder):
    messages = [{"role": "user"}, {"role": "tool"}, {"role": "user"}]
    assert m.count_role(messages, "user") == 2, "user 应该有 2 条"
    assert m.count_role([], "user") == 0, "空列表应该返回 0"


def check_parse(m, folder):
    assert m.parse_line("甲公司,320") == ("甲公司", 320), "应该返回公司名和整数，例如 ('甲公司', 320)"


def check_to_int(m, folder):
    assert m.to_int("12") == 12, "能转换时返回整数"
    assert m.to_int("十二") == 0, "不能转换时返回默认值 0"
    assert m.to_int("", default=-1) == -1, "不能转换时返回传进来的默认值"


def check_words(m, folder):
    assert m.long_words(["a", "abc", "ab"], 1) == ["abc", "ab"], "只保留长度大于 size 的词，顺序不变"


def check_counter(m, folder):
    first, second = m.Counter(), m.Counter()
    assert first.total == 0, "刚创建时 total 是 0"
    assert first.add(3) == 3 and first.add(4) == 7, "add 应该累加并返回新的 total"
    assert second.total == 0, "两个对象的数据应该互相独立"


def check_doc(m, folder):
    assert m.area(3, 4) == 12, "面积等于宽乘以高"
    assert len((m.area.__doc__ or "").strip()) >= 5, "函数的第一行要有文档字符串"


CHECKS = [
    ("空 1 字典和默认值", check_message),
    ("空 2 循环计数", check_count),
    ("空 3 分割和转换", check_parse),
    ("空 4 处理错误", check_to_int),
    ("空 5 筛选列表", check_words),
    ("空 6 类", check_counter),
    ("空 7 文档字符串", check_doc),
]

if __name__ == "__main__":
    sys.stdout.reconfigure(errors="replace")
    module = importlib.import_module("answer" if "answer" in sys.argv[1:] else "practice")
    raise SystemExit(0 if run_checks(CHECKS, module) == len(CHECKS) else 1)
