"""读取销售数据，找出营收最高的公司。

运行：python sales.py
"""
from pathlib import Path

# 数据文件和这个程序放在同一个文件夹里，这样写，在哪里运行都能找到它。
DATA = Path(__file__).resolve().parent / "sales.txt"


def load_sales(path):
    """读取文件，返回字典：{公司名: 营收}。"""
    sales = {}
    lines = path.read_text(encoding="utf-8").splitlines()
    for line in lines[1:]:                 # 第一行是标题，不是数据，所以跳过
        company, revenue = line.split(",")
        sales[company] = int(revenue)      # 从文件读到的都是文字，要转换成整数才能比较大小
    return sales


def find_best(sales):
    """返回营收最高的公司名。没有数据时返回 None。"""
    best = None
    for company in sales:
        if best is None or sales[company] > sales[best]:
            best = company
    return best


if __name__ == "__main__":
    sales = load_sales(DATA)
    best = find_best(sales)
    print(f"共 {len(sales)} 家公司")
    print(f"营收最高的是{best}，为 {sales[best]} 万元")
