"""准备课 1 参考答案。先自己写，写完再看。"""


def make_message(role, content="你好"):
    return {"role": role, "content": content}


def count_role(messages, role):
    count = 0
    for message in messages:
        if message["role"] == role:
            count += 1
    return count


def parse_line(line):
    company, revenue = line.split(",")
    return company, int(revenue)


def to_int(text, default=0):
    try:
        return int(text)
    except ValueError:
        return default


def long_words(words, size):
    return [word for word in words if len(word) > size]


class Counter:
    def __init__(self):
        self.total = 0

    def add(self, n):
        self.total += n
        return self.total


def area(width, height):
    """返回长方形的面积。"""
    return width * height
