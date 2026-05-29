import datetime
import faulthandler
import os
import platform
import sys
import threading
import traceback
from pathlib import Path


PACKAGE_ROOT = Path(__file__).resolve().parents[3]
LOG_PATH = PACKAGE_ROOT / "运行日志.md"


def _timestamp() -> str:
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]


def write_log(message: str, level: str = "INFO") -> None:
    try:
        with LOG_PATH.open("a", encoding="utf-8") as f:
            f.write(f"- `{_timestamp()}` **{level}** {message}\n")
    except Exception:
        pass


def write_exception(title: str, exc: BaseException | None = None) -> None:
    write_log(title, "ERROR")
    if exc is not None:
        write_log(f"{type(exc).__name__}: {exc}", "ERROR")
    try:
        with LOG_PATH.open("a", encoding="utf-8") as f:
            f.write("\n```text\n")
            f.write(traceback.format_exc())
            f.write("\n```\n")
    except Exception:
        pass


def start_log() -> None:
    try:
        with LOG_PATH.open("w", encoding="utf-8") as f:
            f.write("# PosePro 运行日志\n\n")
            f.write(f"- 启动时间: `{_timestamp()}`\n")
            f.write(f"- 程序目录: `{PACKAGE_ROOT}`\n")
            f.write(f"- 当前目录: `{os.getcwd()}`\n")
            f.write(f"- Python: `{sys.version.split()[0]}`\n")
            f.write(f"- 系统: `{platform.platform()}`\n\n")
            f.write("## 事件\n\n")
        write_log("运行日志已初始化")
    except Exception:
        pass

    try:
        fault_file = LOG_PATH.open("a", encoding="utf-8")
        faulthandler.enable(file=fault_file, all_threads=True)
    except Exception:
        pass


def install_exception_hooks() -> None:
    def excepthook(exc_type, exc_value, exc_tb):
        write_log("捕获到未处理异常", "ERROR")
        try:
            with LOG_PATH.open("a", encoding="utf-8") as f:
                f.write("\n```text\n")
                traceback.print_exception(exc_type, exc_value, exc_tb, file=f)
                f.write("\n```\n")
        except Exception:
            pass
        sys.__excepthook__(exc_type, exc_value, exc_tb)

    sys.excepthook = excepthook

    if hasattr(threading, "excepthook"):
        def thread_hook(args):
            write_log(f"线程异常: {args.thread.name}", "ERROR")
            try:
                with LOG_PATH.open("a", encoding="utf-8") as f:
                    f.write("\n```text\n")
                    traceback.print_exception(args.exc_type, args.exc_value, args.exc_traceback, file=f)
                    f.write("\n```\n")
            except Exception:
                pass

        threading.excepthook = thread_hook


def install_qt_message_handler(QtCore) -> None:
    def handler(mode, context, message):
        try:
            level = "QT"
            if int(mode) >= 2:
                level = "QT-WARN"
            write_log(message, level)
        except Exception:
            pass

    try:
        QtCore.qInstallMessageHandler(handler)
        write_log("Qt日志钩子已安装")
    except Exception as exc:
        write_log(f"Qt日志钩子安装失败: {exc}", "WARN")
