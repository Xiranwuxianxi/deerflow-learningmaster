"""准备课 1 练习：Python 基础语法。

做法：把每一行 raise NotImplementedError(...) 换成你自己的代码，
然后运行 python check.py，按提示修改，直到全部通过。
"""


def make_message(role, content="你好"):
    # 空 1：返回一个字典，有 role 和 content 两个键，值是传进来的参数。
    raise NotImplementedError("空 1：返回字典")


def count_role(messages, role):
    # 空 2：messages 是字典组成的列表。数一数有几条消息的 role 等于参数 role。
    raise NotImplementedError("空 2：用循环计数")


def parse_line(line):
    # 空 3：把 "甲公司,320" 分成两部分，返回 ("甲公司", 320)。注意 320 是整数。
    raise NotImplementedError("空 3：分割文字并转换类型")


def to_int(text, default=0):
    # 空 4：把文字转换成整数。转换失败（ValueError）时返回 default，程序不能停止。
    raise NotImplementedError("空 4：处理错误")


def long_words(words, size):
    # 空 5：返回长度大于 size 的词，结果是列表。可以用循环，也可以用列表推导式。
    raise NotImplementedError("空 5：筛选")


class Counter:
    # 空 6：创建对象时 total 是 0；每次调用 add(n)，total 增加 n，并返回新的 total。
    def __init__(self):
        raise NotImplementedError("空 6：保存初始值")

    def add(self, n):
        raise NotImplementedError("空 6：更新并返回")


def area(width, height):
    # 空 7：在函数的第一行写文档字符串，说明这个函数返回什么（至少 5 个字），再返回面积。
    raise NotImplementedError("空 7：写文档字符串")
