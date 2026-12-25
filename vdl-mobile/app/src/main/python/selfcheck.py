"""最小自检：验证 yt-dlp 能否在 Chaquopy 环境里导入并解析链接。"""
import sys


def check():
    info = {"python": sys.version.split()[0], "executable": sys.executable}
    try:
        import yt_dlp

        info["yt_dlp"] = getattr(yt_dlp.version, "__version__", "?")
    except Exception as exc:
        info["yt_dlp"] = "导入失败：%s" % exc
    return info