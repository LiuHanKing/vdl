"""程序入口：准备运行环境 → 恢复上次任务 → 启动本地服务 → 打开浏览器。"""
import atexit
import signal
import threading
import webbrowser

from config import get_download_dir
from download import recover_tasks, shutdown_tasks
from runtime import ensure_runtime, ytdlp_version
from server import serve
from version import APP_NAME, VERSION


def _install_exit_guards():
    """无论怎么退出（Ctrl+C、关终端、被 kill），都收尾子进程，绝不留孤儿。"""
    atexit.register(shutdown_tasks)

    def on_signal(signum, frame):
        shutdown_tasks()
        raise SystemExit(0)

    for name in ("SIGTERM", "SIGHUP", "SIGINT"):
        sig = getattr(signal, name, None)
        if sig is None:
            continue
        try:
            signal.signal(sig, on_signal)
        except Exception:
            pass


def main():
    ensure_runtime()
    if ytdlp_version() is None:
        print("yt-dlp 不可用，请检查网络后重试。", flush=True)
        raise SystemExit(1)
    _install_exit_guards()
    count = recover_tasks()
    try:
        server, url = serve()
    except RuntimeError as exc:
        print(exc, flush=True)
        raise SystemExit(1)
    print("%s v%s 已启动：" % (APP_NAME, VERSION), url, flush=True)
    print("下载目录：", get_download_dir(), flush=True)
    if count:
        print("已恢复 %d 条历史任务，未完成的可以点「继续下载」。" % count, flush=True)
    print("按 Ctrl+C 停止", flush=True)
    threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止")
    finally:
        shutdown_tasks()
        server.server_close()


if __name__ == "__main__":
    main()