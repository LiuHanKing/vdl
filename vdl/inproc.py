"""在进程内直接调用 yt-dlp，供 Android 这类无法启动子进程的环境使用。

桌面版仍然走独立内核子进程。这里的关键是复用 yt-dlp 自带的
parse_options()，把和命令行完全一样的参数转成进程内配置，
这样下载业务逻辑一行都不用重写，两边的参数也永远保持一致。
"""
import contextlib
import io
import threading

from yt_dlp import YoutubeDL, parse_options
from yt_dlp.utils import DownloadCancelled

_LOCK = threading.Lock()


class _Logger:
    """把 yt-dlp 的输出转成逐行回调，供上层复用原有的进度解析。"""

    def __init__(self, on_line):
        self._on_line = on_line

    def _emit(self, msg):
        if not msg or not self._on_line:
            return
        for line in str(msg).splitlines():
            line = line.strip()
            if line and not line.startswith("[debug] "):
                self._on_line(line)

    def debug(self, msg):
        self._emit(msg)

    def info(self, msg):
        self._emit(msg)

    def warning(self, msg):
        self._emit("[warning] " + str(msg))

    def error(self, msg):
        self._emit(str(msg))


def build_opts(argv, on_line=None):
    """把命令行参数转成进程内配置，返回 (ydl_opts, urls)。"""
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
        parsed = parse_options(list(argv))
    noise = buf.getvalue().strip()
    if noise and on_line:
        for line in noise.splitlines():
            if line.strip():
                on_line(line.strip())
    opts = dict(parsed.ydl_opts)
    opts["logger"] = _Logger(on_line)
    opts.setdefault("quiet", False)
    opts["noprogress"] = False
    return opts, parsed.urls


def run(argv, on_line=None, on_tick=None, should_stop=None):
    """执行一次下载，返回退出码。

    被暂停/取消时抛出 DownloadCancelled，由上层区分是暂停还是取消。
    """
    opts, urls = build_opts(argv, on_line)
    if not urls:
        return 1

    def _hook(status):
        if should_stop and should_stop():
            raise DownloadCancelled("已中断")
        if on_tick:
            on_tick(status)

    opts["progress_hooks"] = list(opts.get("progress_hooks") or []) + [_hook]

    try:
        with _LOCK:
            with YoutubeDL(opts) as ydl:
                return ydl.download(urls)
    except DownloadCancelled:
        raise
    except SystemExit:
        return 1
    except Exception as exc:
        if on_line:
            on_line(str(exc) or exc.__class__.__name__)
        return 1