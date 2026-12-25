"""vdl 手机版（Android）入口。

由 Kotlin 通过 Chaquopy 调用 start()，在本进程内启动本地 HTTP 服务，
Kotlin 侧用 WebView 打开 http://127.0.0.1:<port>/?t=<token> 显示同一套页面。

安全要点：手机版强制要求访问令牌，避免同机其他 App 直接调用本地接口。
"""
import os
import secrets
import socket
import threading


_state = {"server": None, "port": 0, "thread": None, "token": ""}


def _pick_port(start_port=8765, end_port=8800):
    for p in range(start_port, end_port):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                s.bind(("127.0.0.1", p))
            except OSError:
                continue
            return p
    return 0


def start(data_dir, download_dir="", ffmpeg=""):
    """启动本地服务，返回访问地址（含令牌）；重复调用返回已有地址。"""
    if _state["port"]:
        return _url()

    os.environ["VDL_DATA_DIR"] = str(data_dir)
    os.environ["VDL_TOKEN"] = secrets.token_urlsafe(24)
    os.environ["VDL_INPROC"] = "1"
    if ffmpeg:
        os.environ["VDL_FFMPEG"] = str(ffmpeg)

    import sys as _sys

    try:
        with open(os.path.join(str(data_dir), "vdl_debug.log"), "w", encoding="utf-8") as f:
            f.write("start: sys.platform=%s\n" % _sys.platform)
            f.write("start: VDL_DATA_DIR=%s\n" % data_dir)
    except Exception:
        pass

    from config import load_settings, set_download_dir

    # 只在用户还没设置过下载目录时写入默认值，保证用户改过的目录重启后不丢失
    if download_dir and not (load_settings().get("download_dir") or "").strip():
        try:
            set_download_dir(download_dir)
        except Exception:
            pass

    # 恢复上次的任务记录，保证重启后任务列表还在、已完成的可点开文件。
    # 桌面版由 app.py 调用，手机版没有 app.py，必须在这里补上。
    try:
        from download import recover_tasks

        recover_tasks()
    except Exception as exc:
        print("[VDL] 恢复任务失败:", exc, flush=True)

    from server import serve

    port = _pick_port()
    if not port:
        raise RuntimeError("找不到可用端口")

    server, _unused = serve(host="127.0.0.1", start_port=port, end_port=port + 1)
    thread = threading.Thread(target=server.serve_forever, daemon=True, name="vdl-http")
    thread.start()

    _state["server"] = server
    _state["port"] = port
    _state["thread"] = thread
    _state["token"] = os.environ["VDL_TOKEN"]
    return _url()


def _url():
    return "http://127.0.0.1:%d/?t=%s" % (_state["port"], _state["token"])


def stop():
    """停止本地服务，收尾所有下载任务。"""
    try:
        from download import shutdown_tasks

        shutdown_tasks()
    except Exception:
        pass
    server = _state.get("server")
    if server:
        try:
            server.shutdown()
            server.server_close()
        except Exception:
            pass
    _state["server"] = None
    _state["port"] = 0
    _state["thread"] = None
    _state["token"] = ""


def status():
    """给 Kotlin 侧的健康检查用。"""
    return {"port": _state["port"], "running": bool(_state["port"])}