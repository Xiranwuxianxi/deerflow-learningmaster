"""启动入口。

python -m minideer                 终端聊天，离线演示模型
python -m minideer --serve         网页版 http://127.0.0.1:8000
python -m minideer --serve --real  网页版，真实模型（消耗额度）
"""
import argparse
import sys

from .factory import create_mini_deer
from .llm import demo_model, real_model
from .server import make_server


def chat(app, thread_id):
    print("输入内容开始对话，直接回车退出。")
    while True:
        try:
            text = input("\n你> ").strip()
        except (EOFError, KeyboardInterrupt):
            return
        if not text:
            return
        try:
            for event in app.stream(text, thread_id):
                if event["type"] == "message":
                    show(event["message"])
        except RuntimeError as error:
            print(f"出错了：{error}")


def show(message):
    for call in message.get("tool_calls") or []:
        print(f"  [调用] {call['function']['name']} {call['function']['arguments']}")
    if message["role"] == "tool":
        print(f"  [结果] {message['content'][:300]}")
    elif message["role"] == "assistant" and message.get("content"):
        print(f"助手> {message['content']}")


def main():
    parser = argparse.ArgumentParser(prog="python -m minideer")
    parser.add_argument("--real", action="store_true", help="使用真实大模型")
    parser.add_argument("--serve", action="store_true", help="启动网页")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--data", default="data", help="对话、文件和记忆保存在哪里")
    parser.add_argument("--thread", default="default", help="对话编号，同一个编号会接着上次聊")
    options = parser.parse_args()
    sys.stdout.reconfigure(errors="replace")

    app = create_mini_deer(real_model if options.real else demo_model, options.data)
    try:
        if options.serve:
            try:
                server = make_server(app, options.port)
            except OSError as error:
                raise SystemExit(f"端口 {options.port} 不能用（{error}），换一个试试：--port {options.port + 1}")
            print(f"打开 http://127.0.0.1:{server.server_port} ，按 Ctrl+C 停止")
            server.serve_forever()
        else:
            chat(app, options.thread)
    except KeyboardInterrupt:
        pass
    finally:
        app.close()


if __name__ == "__main__":
    main()
