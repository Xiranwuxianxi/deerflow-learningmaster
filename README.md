# 从 DeerFlow 学 agent

本课程从最小的 agent 循环开始，每课增加一项功能，最后手写出一个小型的 DeerFlow。

- 参考项目：[bytedance/deer-flow](https://github.com/bytedance/deer-flow)，版本固定在 [`4f63a1b`](https://github.com/bytedance/deer-flow/tree/4f63a1bd0eebdb6979c511b545584e6ba1ec71cf)。这里不存放它的源码，需要时用链接指过去。
- 环境：Python 3.9 以上，不用安装任何库。默认使用模拟的模型，不联网，也不产生费用。

## 课程

| 课 | 解决什么问题 | 练什么 |
|---|---|---|
| [1. agent 的基本概念与循环](lessons/01_agent_loop/README.md) | 什么是 agent，它怎样工作 | 循环 |
| [2. 工具与沙箱](lessons/02_tools_sandbox/README.md) | 模型怎样使用工具，怎样限制访问范围 | 生成工具说明、检查路径 |
| [3. 中间件](lessons/03_middleware/README.md) | 怎样增加功能而不改循环 | 多层嵌套、错误处理 |
| [4. 防护](lessons/04_guards/README.md) | 重复请求、运行中断、信息不足 | 重复检测、修复历史 |
| [5. 状态](lessons/05_state/README.md) | 并行更新、重启后继续 | reducer |
| [6. 上下文](lessons/06_context/README.md) | 对话太长 | 切分、写摘要 |
| [7. Skills 与记忆](lessons/07_skills_memory/README.md) | 按固定步骤做事，记住用户 | 解析文本、处理错误 |
| [8. 子 agent](lessons/08_subagent/README.md) | 分工和并行 | 上下文隔离、数量限制 |
| [9. 服务层](lessons/09_gateway/README.md) | 网页、实时进展、断线续传 | SSE、线程协作 |
| [10. 手写整个项目](lessons/10_project/README.md) | 把前面的内容组合起来 | 9 个里程碑 |

## 每课怎么学

每课的讲义 `README.md` 都按同样的顺序：背景、基础知识、相关语法、一步步实现、和 DeerFlow 对照、练习。

1. 读背景和基础知识，了解要解决什么问题、有哪些概念。
2. 读相关语法和一步步实现，把代码复制到自己的文件里运行，和注释里的输出对比。
3. 运行 `demo.py` 看完整效果（第 1 课是 `agent.py`）。
4. 在 `practice.py` 里填空，运行 `check.py` 检查。
5. 做讲义最后的课后练习，答案折叠在题目下面。

从第 1 课开始：

```powershell
cd lessons/01_agent_loop
```

```powershell
python agent.py
```

检查自己写的练习：

```powershell
python check.py
```

检查结果有四种：`[通过]`、`[未通过]`（结果不对）、`[出错了]`（代码报错）、`[还没写]`。加上 `answer` 可以检查参考答案，用来确认环境没问题：

```powershell
python check.py answer
```

## 文件夹

```text
lessons/       每课的讲义、演示、练习、检查
minideer/      参考实现，也就是第 10 课要写出来的东西
coursekit.py   检查脚本共用的工具，不用看
```

想先了解最终的效果，可以运行参考实现的网页版，然后打开 http://127.0.0.1:8000 ：

```powershell
python -m minideer --serve
```
