# 准备课 1：Python 基础语法

本课顺序：背景 → 怎样运行程序 → 注释 → 基础语法 → 紧凑写法 → 看懂报错 → 练习。

本课讲后面会用到的 Python 语法。不需要有编程经验。如果你学过 Python，先做最后的[自测](#10-自测)，都能答出来就可以跳过。

## 1. 背景

### 1.1 程序和编程语言

程序是写给计算机的一系列指令。计算机的处理器只认识由 0 和 1 组成的机器指令，人很难直接写，所以有了编程语言：人用接近英语的文字写代码，再由另一个程序翻译给计算机执行。Python 就是一种编程语言。

负责翻译并执行 Python 代码的程序叫**解释器**。它从上到下一行一行地执行。

### 1.2 为什么用 Python

Python 由 Guido van Rossum 设计，[1991 年 2 月公开发布](https://docs.python.org/3/faq/general.html#why-was-python-created-in-the-first-place)。名字来自英国的喜剧节目《Monty Python's Flying Circus》，和蟒蛇没有关系。

AI 相关的程序大多用 Python 写，主要有两个原因：

- 写法简洁，同样的功能需要的代码较少；
- 已经有很多现成的工具可以直接使用。DeerFlow 的后端也是用 Python 写的。

### 1.3 为什么显示内容叫 print

20 世纪 70 年代，很多计算机没有屏幕。人在打字机上输入命令，计算机把结果打印在纸上。print 的意思就是"打印"，现在结果显示在屏幕上，这个名字保留了下来。

![桌上是一台蓝色机箱的早期计算机，旁边是一台带键盘和纸卷的打字机](https://upload.wikimedia.org/wikipedia/commons/thumb/9/9b/Altair_8800_and_Model_33_ASR_Teletype.jpg/960px-Altair_8800_and_Model_33_ASR_Teletype.jpg)

*左边是 1975 年的 Altair 8800 计算机，右边是 ASR-33 电传打字机。照片：[Tim Colegrove](https://commons.wikimedia.org/wiki/File:Altair_8800_and_Model_33_ASR_Teletype.jpg)，[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)。*

今天输入命令的窗口叫**终端**，它的用法和这台打字机一样：输入一行命令，按回车，下面显示结果。

## 2. 怎样运行程序

### 2.1 安装 Python

打开终端：在 Windows 上按 `Win` 键，输入 `PowerShell`，按回车。然后输入：

```powershell
python --version
```

显示 `Python 3.9` 或更高的版本就可以。如果提示找不到命令，到 [python.org](https://www.python.org/downloads/) 下载安装。在 Windows 上安装时，要勾选 **Add python.exe to PATH**，这样在任何文件夹里都能使用 `python` 命令。

### 2.2 运行第一个程序

[hello.py](hello.py) 的内容是：

```python
# 这是第一个 Python 程序。
# 井号后面的文字叫注释，写给人看，Python 会跳过它们。

name = "小明"                # 把文字存进变量 name
print("你好，" + name)       # 把结果显示在屏幕上
# 输出：你好，小明
```

代码保存在以 `.py` 结尾的文本文件里。可以用记事本编辑，更方便的是 [VS Code](https://code.visualstudio.com/)，它会用颜色区分代码的各个部分。

运行程序需要两步。先用 `cd` 进入程序所在的文件夹：

```powershell
cd lessons/00a_python
```

再让 Python 运行这个文件：

```powershell
python hello.py
```

在终端里看到的是这样：

![终端里运行 python hello.py，显示：你好，小明](../../images/terminal-hello.png)

`PS` 后面是当前所在的文件夹，`>` 后面是输入的命令，下一行是程序显示的结果。你的文件夹位置和图里不同，这没有关系。

建议现在就改一下：把"小明"换成你的名字，保存，再运行一次。学习代码时，修改后看结果有什么变化，比只看更有用。

## 3. 注释

### 3.1 注释是什么

`#` 后面到这一行结束的文字是注释。Python 执行时会跳过它，所以写或不写，程序的结果都一样。

```python
print("第一行")
# print("第二行")
print("第三行")      # 这里也是注释
# 输出：第一行
# 输出：第三行
```

"第二行"没有显示，因为它前面有 `#`，整行变成了注释。

### 3.2 为什么要写注释

既然不影响结果，为什么要写？因为代码不只给计算机执行，还要给人看：和你合作的人，以及几个月后已经忘记细节的你自己。

代码能说明"做了什么"，但说明不了"为什么这样做"。比较下面两种注释：

```text
sales[company] = int(revenue)   # 把 revenue 转换成 int

sales[company] = int(revenue)   # 从文件读到的都是文字，要转换成整数才能比较大小
```

第一种只是重复代码，没有用。第二种说明了原因：如果有人觉得 `int` 多余而删掉它，程序不会报错，但结果可能不对，因为按文字比较时，`"1000"` 小于 `"580"`。

注释通常用在这几种情况：

| 用途 | 例子 |
|---|---|
| 说明原因 | `# 第一行是标题，不是数据，所以跳过` |
| 提醒容易出错的地方 | `# arguments 是 JSON 字符串，不是字典` |
| 给一大段代码加标题 | `# ---------- 1. 工具 ----------` |
| 暂时停用一行代码 | `# print("调试用")` |

下面是 DeerFlow 的真实代码。灰色的、以 `#` 开头的就是注释：

![DeerFlow 的源码，第 769 行和第 770 行是注释，说明为什么这样排列顺序](../../images/deerflow-middlewares.png)

看第 769、770 行，大意是："`after_model` 倒序执行，要先限制子任务的数量，这样重复检测看到的，才是真正要执行的那一批请求。"只看代码，只能知道先加了 A 再加了 B，看不出顺序很重要。有了这两行，后来的人就不会随便调换。这就是注释的作用。

修改代码时，注释也要一起修改。Python 官方的代码规范 [PEP 8](https://peps.python.org/pep-0008/#comments) 特别提醒：和代码矛盾的注释，比没有注释更糟，因为它会误导看的人。

### 3.3 文档字符串

写在函数、类或文件的第一行，用三个双引号包围的文字，叫文档字符串：

```python
def add(a, b):
    """返回两个数的和。"""
    return a + b

print(add.__doc__)      # 输出：返回两个数的和。
```

它也是写给人看的说明，但和 `#` 注释有一个重要的区别：Python 会跳过 `#` 注释，却会把文档字符串**保存下来**，程序可以用 `函数名.__doc__` 读取。

| | `#` 注释 | `"""` 文档字符串 |
|---|---|---|
| 写在哪里 | 任何位置 | 函数、类、文件的第一行 |
| 说明什么 | 这几行代码为什么这样写 | 这个函数做什么、怎样使用 |
| 程序能不能读取 | 不能 | 能 |

这个区别在本课程里很重要。第 2 课会读取函数的文档字符串，把它发给模型，模型根据它决定什么时候使用这个函数。所以那里的文档字符串不只是说明，写得不清楚，模型就会用错工具。

### 3.4 本课程里的注释

讲义的代码里，`# 输出：` 后面是这一行运行后显示的内容。你可以把代码复制到自己的文件里运行，和注释比较。

## 4. 基础语法：数据

### 4.1 变量

变量是数据的名字。`=` 的意思是"把右边的数据保存到左边的名字里"，不是数学里的"等于"。

```python
price = 5
price = price + 1       # 先算右边得到 6，再保存到 price
print(price)            # 输出：6
```

名字里有多个单词时，用下划线连接，例如 `max_turns`。全部大写的名字，例如 `MAX_TURNS`，表示"这是固定的设置，运行时不会改变"。这是大家的习惯，Python 不会阻止你修改它。

### 4.2 数据的类型

| 类型 | 说明 | 例子 |
|---|---|---|
| `str` | 文字，也叫字符串，要用引号包围 | `"你好"` |
| `int` | 整数 | `580` |
| `float` | 小数 | `0.8` |
| `bool` | 只有两个值：真和假 | `True`、`False` |
| `None` | 表示"没有" | `None` |

类型不同，结果可能不同：

```python
print(1 + 2)            # 输出：3
print("1" + "2")        # 输出：12
print(int("1") + 2)     # 输出：3
print(type("1").__name__)   # 输出：str
```

`"1"` 是文字，两段文字相加是连接在一起。`int("1")` 把文字转换成整数。从文件和网络得到的内容通常都是文字，计算之前要先转换。

### 4.3 在文字里放入变量

在引号前面加 `f`，就可以用 `{}` 放入变量或计算：

```python
company = "乙公司"
revenue = 580
print(f"{company}的营收是 {revenue} 万元，一半是 {revenue / 2} 万元")
# 输出：乙公司的营收是 580 万元，一半是 290.0 万元
```

`\n` 在文字里表示换行：

```python
print("第一行\n第二行")
# 输出：第一行
# 输出：第二行
```

### 4.4 列表

列表按顺序保存多个数据，用方括号：

```python
names = ["甲", "乙", "丙"]
print(names[0])         # 输出：甲
print(names[-1])        # 输出：丙
print(names[1:])        # 输出：['乙', '丙']
names.append("丁")
print(len(names))       # 输出：4
```

- 位置从 **0** 开始，第一个是 `names[0]`。
- `-1` 表示最后一个。
- `names[1:]` 表示从位置 1 到最后，这种写法叫切片。`names[:2]` 表示前两个。
- `append` 在末尾加一个，`len` 得到数量。

还有两种和列表相似的类型：

- **元组**：用圆括号，例如 `("甲", 320)`。创建后不能修改，常用来把几个数据放在一起返回。
- **集合**：用花括号，例如 `{"甲", "乙"}`。里面没有重复的数据，也没有顺序，常用来判断"在不在里面"。

### 4.5 字典

字典保存成对的数据：用一个**键**，找到对应的**值**。

```python
message = {"role": "user", "content": "你好"}
print(message["content"])          # 输出：你好
message["content"] = "再见"         # 修改
message["time"] = "10:30"          # 键不存在时，会新增
print(message)                     # 输出：{'role': 'user', 'content': '再见', 'time': '10:30'}
print(message.get("name"))         # 输出：None
print("role" in message)           # 输出：True
```

键不存在时，`message["name"]` 会报错，`message.get("name")` 返回 `None`。

列表和字典可以互相包含。发给模型的对话就是一个列表，里面的每条消息是一个字典：

```python
messages = [
    {"role": "user", "content": "你好"},
    {"role": "assistant", "content": "你好，有什么可以帮你？"},
]
print(messages[1]["content"])      # 输出：你好，有什么可以帮你？
```

`messages[1]["content"]` 从左向右读：先取列表里位置为 1 的消息，再取它的 `content`。

## 5. 基础语法：流程

### 5.1 判断

```python
score = 75
if score >= 90:
    print("优秀")
elif score >= 60:
    print("合格")
else:
    print("不合格")
# 输出：合格
```

从上到下检查，执行第一个成立的部分，其余的跳过。

**缩进有实际作用。** 每行开头的 4 个空格说明这一行属于上面的 `if`。缩进不对，程序会报错，或者执行的结果不同。以冒号 `:` 结尾的行，下一行都要缩进。

常用的条件：

| 写法 | 意思 |
|---|---|
| `a == b`、`a != b` | 相等、不相等。判断相等用两个等号，一个等号是保存 |
| `a > b`、`a >= b` | 大于、大于或等于 |
| `a in b`、`a not in b` | a 在 b 里、不在 b 里 |
| `a is None`、`a is not None` | a 是 `None`、不是 `None` |
| `条件1 and 条件2` | 两个都成立 |
| `条件1 or 条件2` | 至少一个成立 |
| `not 条件` | 条件不成立 |

`0`、空文字 `""`、空列表 `[]`、空字典 `{}` 和 `None` 都会当作"假"。所以 `if not calls:` 的意思是"如果 `calls` 是空的，或者没有"：

```python
calls = []
if not calls:
    print("没有工具请求")            # 输出：没有工具请求
```

### 5.2 `for` 循环

`for` 依次取出每一项，对每一项执行缩进的代码：

```python
for name in ["甲", "乙"]:
    print("公司：" + name)
# 输出：公司：甲
# 输出：公司：乙

for i in range(3):       # range(3) 依次得到 0、1、2
    print(i, end=" ")    # end=" " 表示显示后不换行，加一个空格
print()
# 输出：0 1 2
```

如果只需要重复几次，不使用取出的数据，习惯把变量写成 `_`，例如 `for _ in range(10):`。

### 5.3 `while` 循环

`while` 在条件成立时一直重复：

```python
count = 0
while True:              # 条件一直成立，要靠 break 结束
    count += 1           # 等于 count = count + 1
    if count == 2:
        continue         # 跳过这一轮剩下的代码，进入下一轮
    if count > 3:
        break            # 结束整个循环
    print("第", count, "轮")
# 输出：第 1 轮
# 输出：第 3 轮
```

第 1 课的 agent 循环就是这样：一直重复，直到模型不再请求工具。

## 6. 基础语法：组织代码

### 6.1 函数

函数是一段有名字的代码。写一次，可以多次使用：

```python
def greet(name, word="你好"):
    """返回一句问候。"""
    return f"{word}，{name}"

print(greet("小明"))               # 输出：你好，小明
print(greet("小明", word="再见"))   # 输出：再见，小明
```

- `def` 表示定义函数。这时里面的代码不会执行，写 `greet(...)` 时才执行，这叫**调用**。
- 括号里的是**参数**，也就是调用时传进去的数据。`word="你好"` 设置了默认值，不传时使用它。
- `return` 把结果交给调用它的地方，函数也在这里结束。没有 `return` 时，结果是 `None`。

`return` 和 `print` 容易混淆：`print` 只是显示给人看，程序拿不到这个结果；`return` 才能让其他代码继续使用。

```python
def show(a, b):
    print(a + b)

result = show(1, 2)      # 输出：3
print(result)            # 输出：None
```

### 6.2 类和对象

需要把数据和处理它的函数放在一起时，使用类：

```python
class Cart:
    """购物车。"""

    def __init__(self, owner):
        self.owner = owner
        self.items = []

    def add(self, item):
        self.items.append(item)
        return len(self.items)

cart = Cart("小明")
print(cart.add("苹果"))    # 输出：1
print(cart.add("梨"))      # 输出：2
print(cart.owner, cart.items)   # 输出：小明 ['苹果', '梨']
```

- `class` 定义一个类，可以理解为设计图。`Cart("小明")` 按照设计图创建一个对象。
- `__init__` 在创建对象时自动执行，用来保存初始的数据。
- `self` 表示这个对象自己。`self.items` 是保存在这个对象里的数据。调用 `cart.add("苹果")` 时，Python 会自动把 `cart` 传给 `self`，不用自己写。
- 类里的函数叫**方法**。

### 6.3 使用其他文件里的代码

```python
import json                          # 导入整个模块
from pathlib import Path             # 只导入其中的一个名字

print(json.dumps({"a": 1}))          # 输出：{"a": 1}
print(Path("sales.txt").suffix)      # 输出：.txt
```

一个 `.py` 文件叫一个**模块**。`json`、`pathlib` 是 Python 自带的模块，安装 Python 后就能使用。也可以导入自己写的文件：同一个文件夹里有 `sales.py`，就可以写 `from sales import find_best`。

### 6.4 读写文件

```python
path = Path("note.txt")
path.write_text("第一行\n第二行", encoding="utf-8")
print(path.read_text(encoding="utf-8").splitlines())   # 输出：['第一行', '第二行']
```

`encoding="utf-8"` 说明用哪种方式把文字保存成文件。Windows 默认的方式可能不同，不写时中文可能变成乱码，所以本课程都会写上。

### 6.5 `if __name__ == "__main__":`

很多文件的最后都有这一行。它的意思是：**直接运行这个文件时，才执行下面的代码；被其他文件导入时，不执行。**

```python
from sales import find_best           # 只使用函数，不会显示 sales.py 的运行结果

print(find_best({"甲": 3, "乙": 5}))   # 输出：乙
print(__name__)                       # 输出：__main__
```

`__name__` 是 Python 自动设置的变量。直接运行的文件里，它的值是 `"__main__"`；被导入的文件里，它是文件的名字，例如 `"sales"`。

## 7. 紧凑写法

下面这些写法可以用前面的语法代替，但在实际代码里很常见，所以要能看懂。

**列表推导式**：用一行生成新的列表。

```python
numbers = [1, 2, 3, 4]

result = []                                   # 普通写法
for n in numbers:
    if n > 2:
        result.append(n * 10)
print(result)                                 # 输出：[30, 40]

print([n * 10 for n in numbers if n > 2])     # 输出：[30, 40]
```

先看中间的 `for n in numbers`，再看右边的条件，最后看左边：每一项变成什么。换成花括号可以生成字典：`{name: len(name) for name in names}`。

**同时保存多个数据**：右边有几个，左边就写几个名字。

```python
company, revenue = "甲公司,320".split(",")
print(company, revenue)                       # 输出：甲公司 320

for key, value in {"a": 1, "b": 2}.items():   # items() 依次给出键和值
    print(key, value)
# 输出：a 1
# 输出：b 2
```

**一行的判断**：`A if 条件 else B`，条件成立时取 A，否则取 B。

```python
count = 0
print("有数据" if count else "没有数据")         # 输出：没有数据
```

**用 `or` 设置备用值**：左边是空的或 `None` 时，使用右边的。

```python
print(None or "默认")                          # 输出：默认
```

**`lambda`**：没有名字的小函数，用在只需要一次的地方。

```python
rows = [("甲", 320), ("乙", 580)]
print(max(rows, key=lambda row: row[1]))      # 输出：('乙', 580)
```

`lambda row: row[1]` 表示"给我一行，返回它的第二项"。`max` 用这个结果来比较大小。

## 8. 看懂报错

程序出错时，会显示一段英文。它不是在说你做得不好，而是在说明问题在哪里。例如这段代码：

```text
def total(prices):
    return sum(prices.values())

prices = {"苹果": 5, "梨": "3"}
print(total(prices))
```

运行后显示：

```text
Traceback (most recent call last):
  File "bug.py", line 5, in <module>
    print(total(prices))
  File "bug.py", line 2, in total
    return sum(prices.values())
TypeError: unsupported operand type(s) for +: 'int' and 'str'
```

**从最后一行开始看**：

1. 最后一行是错误的类型和原因：`TypeError`，整数和文字不能相加。
2. 上面一行是出错的位置：第 2 行，在 `total` 函数里。
3. 再往上是谁调用了它：第 5 行。

原因是 `"3"` 多了引号，它是文字，不是整数。

常见的错误：

| 错误 | 意思 | 常见原因 |
|---|---|---|
| `SyntaxError` | 语法不对 | 少了括号、引号或冒号，用了中文标点 |
| `IndentationError` | 缩进不对 | 少了空格，或者空格数量不一致 |
| `NameError` | 没有这个名字 | 拼写错误，或者使用前没有定义 |
| `KeyError` | 字典里没有这个键 | 键写错了，或者数据里没有 |
| `IndexError` | 超出了列表的范围 | 位置是从 0 开始的 |
| `TypeError` | 类型不对 | 文字和数字混在一起计算 |
| `ModuleNotFoundError` | 找不到模块 | 没有安装，或者在错误的文件夹里运行 |

可以用 `try` 处理预料到的错误，让程序继续运行：

```python
try:
    age = int("十八")
except ValueError as error:
    print("不是数字，使用默认值")       # 输出：不是数字，使用默认值
    age = 0
```

`except` 后面写明只处理哪种错误。`as error` 把错误保存到变量里，需要时可以显示它的内容。

## 9. 练习

### 9.1 逐行读懂一个完整的程序

[sales.py](sales.py) 读取销售数据，找出营收最高的公司，第 1 课会让 agent 完成同样的任务。运行它：

```powershell
python sales.py
```

```text
共 3 家公司
营收最高的是乙公司，为 580 万元
```

然后打开文件，从 `if __name__ == "__main__":` 开始读，顺着调用看每个函数。试着说出每一行做了什么，再展开核对。

<details><summary>核心部分的解释</summary>

| 代码 | 意思 |
|---|---|
| `DATA = Path(__file__).resolve().parent / "sales.txt"` | `__file__` 是当前程序的位置，`parent` 是它所在的文件夹，`/` 用来连接路径 |
| `sales = {}` | 创建空字典，用来保存结果 |
| `path.read_text(...).splitlines()` | 读取全部文字，按行分成列表 |
| `for line in lines[1:]:` | 从第二行开始，逐行处理 |
| `company, revenue = line.split(",")` | 按逗号分成两部分，分别保存 |
| `sales[company] = int(revenue)` | 转换成整数，存进字典 |
| `if best is None or sales[company] > sales[best]:` | 还没有最高的，或者当前这家更高 |
| `best = company` | 更新最高的公司 |

`find_best` 里的条件要先写 `best is None`。`or` 的左边成立时，右边不会执行。如果反过来，第一次循环时 `sales[None]` 会报错。

</details>

### 9.2 填空练习

打开 [practice.py](practice.py)，完成 7 个空，每个空对应本课的一个语法。写完后检查：

```powershell
python check.py
```

参考答案在 [answer.py](answer.py)。先自己写，实在不会再看。

### 9.3 课后练习

**基础 1**：在 `sales.txt` 最后加一行 `丁公司,900`，再运行 `sales.py`。结果有什么变化？代码需要修改吗？

<details><summary>答案</summary>

显示 4 家公司，最高的是丁公司。代码不用修改，因为它处理的是文件里的所有行。

</details>

**基础 2**：在 `sales.txt` 里加一行 `戊公司,未公布`，再运行。根据报错找出问题在哪一行，再修改代码，让它跳过不是数字的行。做完后把这一行删掉。

<details><summary>答案</summary>

最后一行是 `ValueError: invalid literal for int() with base 10: '未公布'`，出错的是 `sales[company] = int(revenue)`。可以改成：

```text
try:
    sales[company] = int(revenue)
except ValueError:
    continue          # 不是数字，跳过这一行
```

</details>

**进阶**：给 `sales.py` 加一个函数 `average(sales)`，返回平均营收，并写上文档字符串。没有数据时返回 0。

<details><summary>答案</summary>

```text
def average(sales):
    """返回平均营收。没有数据时返回 0。"""
    if not sales:
        return 0                               # 不处理的话，除以 0 会报错
    return sum(sales.values()) / len(sales)
```

</details>

## 10. 自测

1. `#` 注释和文档字符串有什么区别？
2. `print` 和 `return` 有什么区别？
3. `message["name"]` 和 `message.get("name")` 有什么区别？
4. `if __name__ == "__main__":` 有什么用？
5. 看报错信息时，应该从哪里开始看？

<details><summary>答案</summary>

1. `#` 注释会被跳过，程序读不到。文档字符串写在函数、类或文件的第一行，会保存下来，程序可以读取。
2. `print` 只显示在屏幕上。`return` 把结果交给调用函数的代码，可以继续使用。
3. 键不存在时，前者报错，后者返回 `None`。
4. 下面的代码只在直接运行这个文件时执行，被导入时不执行。
5. 最后一行，它说明错误的类型和原因。再往上看是哪一行出错。

</details>

下一课：[准备课 2：调用云端的模型](../00b_cloud_model/README.md)
