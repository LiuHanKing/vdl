"""运行环境自检与外部工具（yt-dlp / ffmpeg）管理。

启动时自动修复虚拟环境，首次运行自动下载内置 ffmpeg / ffprobe，
路径全部相对于项目目录，整个文件夹可以随意移动。
"""
import gzip
import os
import platform
import shutil
import subprocess
import sys
import urllib.parse
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

from config import BASE_DIR, BIN_DIR, VENV_DIR

YTDLP_FALLBACK = "yt-dlp==2025.10.14"
FFMPEG_URL = (
    "https://github.com/eugeneware/ffmpeg-static/releases/download/b6.1.1/"
    "%s-%s.gz"
)
YTDLP_RELEASE = "https://github.com/yt-dlp/yt-dlp/releases/latest/download/%s"


def exe_name(name):
    return name + ".exe" if platform.system() == "Windows" else name


def local_ytdlp():
    """内置的官方独立内核（自带 Python，版本最新，可自更新）。"""
    p = BIN_DIR / exe_name("yt-dlp")
    if p.exists() and os.access(p, os.X_OK):
        return p
    return None


def inproc_mode():
    """Android 没有可执行的 python 解释器，只能在本进程里调 yt-dlp。"""
    if (os.environ.get("VDL_INPROC") or "").strip() == "1":
        return True
    return sys.platform == "android"


def ytdlp_cmd():
    """优先用内置独立内核；没有才退回当前解释器里的 yt-dlp 模块。"""
    p = local_ytdlp()
    if p:
        return [str(p)]
    return [sys.executable, "-m", "yt_dlp"]


def ytdlp_asset():
    """当前系统对应的官方独立内核文件名。"""
    sysname = platform.system()
    machine = (platform.machine() or "").lower()
    if sysname == "Windows":
        return "yt-dlp.exe"
    if sysname == "Darwin":
        return "yt-dlp_macos"
    if sysname == "Linux":
        return "yt-dlp_linux_aarch64" if machine in ("arm64", "aarch64") else "yt-dlp_linux"
    return None


def install_ytdlp(force=False):
    """下载官方独立内核到 bin/，自带 Python，不受系统 Python 版本限制。"""
    asset = ytdlp_asset()
    if not asset:
        return None
    target = BIN_DIR / exe_name("yt-dlp")
    if target.exists() and not force:
        return str(target)
    tmp = BIN_DIR / (".yt-dlp.part")
    url = YTDLP_RELEASE % asset
    try:
        print("正在下载内置下载内核 yt-dlp（仅一次，请稍候）…", flush=True)
        req = urllib.request.Request(
            url, headers={"User-Agent": "Mozilla/5.0", "Accept": "*/*"}
        )
        with urllib.request.urlopen(req, timeout=600) as resp:
            raw = resp.read()
        with open(tmp, "wb") as fh:
            fh.write(raw)
        os.chmod(tmp, 0o755)
        probe = subprocess.run(
            [str(tmp), "--version"], capture_output=True, text=True, timeout=120
        )
        if probe.returncode != 0:
            tmp.unlink(missing_ok=True)
            return None
        os.replace(str(tmp), str(target))
        os.chmod(target, 0o755)
        return str(target)
    except Exception as exc:
        print("yt-dlp 内核下载失败：%s" % exc, flush=True)
        try:
            tmp.unlink(missing_ok=True)
        except Exception:
            pass
        return None


def venv_python():
    if platform.system() == "Windows":
        return VENV_DIR / "Scripts" / "python.exe"
    return VENV_DIR / "bin" / "python"


def _probe(python, args=("-c", "import yt_dlp")):
    try:
        r = subprocess.run(
            [str(python)] + list(args), capture_output=True, text=True, timeout=60
        )
        return r.returncode == 0
    except Exception:
        return False


def _pip_install(python, pkgs):
    cmd = [str(python), "-m", "pip", "install", "-U", "-q"] + list(pkgs)
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=900)
        return r.returncode == 0, ((r.stdout or "") + (r.stderr or "")).strip()
    except Exception as exc:
        return False, str(exc)


def _switch_to(python):
    try:
        os.execv(str(python), [str(python), str(BASE_DIR / "app.py")] + sys.argv[1:])
    except Exception as exc:
        print("切换到项目环境失败：%s（继续使用当前环境）" % exc, flush=True)


def python_hint():
    sysname = platform.system()
    if sysname == "Windows":
        return "请到 https://www.python.org/downloads/windows/ 安装 Python 3.9+（安装时勾选 Add python.exe to PATH）"
    if sysname == "Darwin":
        return "终端执行 xcode-select --install，或从 https://www.python.org/downloads/macos/ 下载安装包"
    return "用包管理器安装，例如 sudo apt install python3 python3-venv"


def ensure_runtime():
    """移动目录 / 换机器 / 系统升级后自动修复环境，保证双击就能跑。

    优先使用内置官方独立内核（自带 Python，不受系统 Python 版本限制），
    这样连虚拟环境都不需要，Python 3.9 也能正常跑。
    """
    if not local_ytdlp():
        install_ytdlp()
    if local_ytdlp():
        ensure_tools()
        return

    vp = venv_python()
    try:
        in_venv = Path(sys.prefix).resolve() == VENV_DIR.resolve()
    except Exception:
        in_venv = False

    alive = vp.exists() and _probe(vp, ("-c", "import sys"))
    if alive and _probe(vp):
        ensure_tools()
        if in_venv:
            return
        print("已检测到项目虚拟环境，切换到其中运行…", flush=True)
        _switch_to(vp)

    print("正在自动准备运行环境（首次或目录移动后需要，请稍候）…", flush=True)
    if not alive:
        if VENV_DIR.exists():
            print("检测到旧虚拟环境已失效（目录移动或 Python 升级），正在重建…", flush=True)
        r = subprocess.run(
            [sys.executable, "-m", "venv", "--clear", str(VENV_DIR)],
            capture_output=True,
            text=True,
        )
        if r.returncode != 0:
            print("创建虚拟环境失败：", (r.stderr or r.stdout).strip()[-400:], flush=True)
            print(python_hint(), flush=True)
            sys.exit(1)
        vp = venv_python()

    if not _probe(vp):
        print("正在安装下载内核 yt-dlp…", flush=True)
        ok, out = _pip_install(vp, ["yt-dlp"])
        if not ok:
            print("最新版不兼容当前 Python，改装兼容版本…", flush=True)
            ok, out = _pip_install(vp, [YTDLP_FALLBACK])
        if not ok:
            print("yt-dlp 安装失败：", out[-400:], flush=True)
            sys.exit(1)

    if not in_venv:
        _switch_to(vp)

    ensure_tools()


def find_ffmpeg():
    env = (os.environ.get("VDL_FFMPEG") or "").strip()
    if env and os.access(env, os.X_OK):
        return env
    local = BIN_DIR / exe_name("ffmpeg")
    if local.exists() and os.access(local, os.X_OK):
        return str(local)
    return shutil.which("ffmpeg")


def find_ffprobe():
    env = (os.environ.get("VDL_FFPROBE") or "").strip()
    if env and os.access(env, os.X_OK):
        return env
    local = BIN_DIR / exe_name("ffprobe")
    if local.exists() and os.access(local, os.X_OK):
        return str(local)
    return shutil.which("ffprobe")


def bin_tag():
    """把当前系统映射到静态二进制的发布标签，用于自动下载。"""
    sysname = platform.system()
    machine = (platform.machine() or "").lower()
    if sysname == "Darwin":
        prefix = "darwin"
    elif sysname == "Linux":
        prefix = "linux"
    elif sysname == "Windows":
        prefix = "win32"
    else:
        return None
    if machine in ("arm64", "aarch64"):
        arch = "arm64"
    elif machine in ("x86_64", "amd64", "i386", "i686", "x86"):
        arch = "x64"
    else:
        arch = None
    if prefix == "win32":
        if machine in ("arm64", "aarch64", "x86_64", "amd64"):
            arch = "x64"
        elif machine in ("i386", "i686", "x86"):
            arch = "ia32"
        else:
            arch = None
    if not arch:
        return None
    return "%s-%s" % (prefix, arch)


def install_bin(name):
    """把静态 ffmpeg / ffprobe 下载到 bin/，随目录移动，无需系统安装。"""
    tag = bin_tag()
    if not tag:
        return None
    target = BIN_DIR / exe_name(name)
    tmp = BIN_DIR / (".%s.part" % name)
    url = FFMPEG_URL % (name, tag)
    try:
        print("正在下载内置 %s（仅一次，请稍候）…" % name, flush=True)
        req = urllib.request.Request(
            url, headers={"User-Agent": "Mozilla/5.0", "Accept": "*/*"}
        )
        with urllib.request.urlopen(req, timeout=300) as resp:
            raw = resp.read()
        with open(tmp, "wb") as fh:
            fh.write(gzip.decompress(raw))
        os.chmod(tmp, 0o755)
        probe = subprocess.run(
            [str(tmp), "-version"], capture_output=True, text=True, timeout=30
        )
        if probe.returncode != 0:
            tmp.unlink(missing_ok=True)
            return None
        os.replace(str(tmp), str(target))
        os.chmod(target, 0o755)
        return str(target)
    except Exception as exc:
        print("%s 下载失败：%s（可稍后在界面点「安装 ffmpeg」重试）" % (name, exc), flush=True)
        try:
            tmp.unlink(missing_ok=True)
        except Exception:
            pass
        return None


def ensure_tools():
    """手机版的 ffmpeg 随 APK 打包，不需要联网下载。"""
    if inproc_mode():
        return
    if not find_ffmpeg():
        install_bin("ffmpeg")
    if not find_ffprobe():
        install_bin("ffprobe")


def ytdlp_version():
    if inproc_mode():
        try:
            from yt_dlp.version import __version__

            return __version__
        except Exception:
            return None
    try:
        out = subprocess.run(
            ytdlp_cmd() + ["--version"], capture_output=True, text=True, timeout=30
        )
        if out.returncode == 0:
            return out.stdout.strip().splitlines()[-1].strip()
    except Exception:
        pass
    return None


_IMPERSONATE_CACHE = {}


def impersonate_supported():
    """内置独立内核自带 curl_cffi，可用浏览器指纹伪装绕过部分反爬。"""
    if inproc_mode():
        import importlib.util

        try:
            return importlib.util.find_spec("curl_cffi") is not None
        except Exception:
            return False
    p = local_ytdlp()
    if not p:
        return False
    key = str(p)
    if key in _IMPERSONATE_CACHE:
        return _IMPERSONATE_CACHE[key]
    try:
        r = subprocess.run(
            [str(p), "--list-impersonate-targets"],
            capture_output=True,
            text=True,
            timeout=30,
        )
        ok = r.returncode == 0 and "curl_cffi" in (r.stdout or "")
    except Exception:
        ok = False
    _IMPERSONATE_CACHE[key] = ok
    return ok


def common_opts(payload):
    opts = ["--socket-timeout", "20", "--retries", "3"]
    proxy = (payload.get("proxy") or "").strip()
    if proxy:
        opts += ["--proxy", proxy]
    browser = (payload.get("cookies") or "").strip()
    if browser:
        opts += ["--cookies-from-browser", browser]
    referer = (payload.get("referer") or "").strip()
    if referer:
        opts += ["--referer", referer]
    if payload.get("stealth") and impersonate_supported():
        opts += ["--impersonate", "chrome"]
    return opts


def ffmpeg_opts():
    path = find_ffmpeg()
    if not path:
        return []
    # 手机版的文件名是 libffmpeg.so，yt-dlp 按目录找不到 ffmpeg，
    # 这时必须直接给文件路径，它才能认出这是 ffmpeg。
    if Path(path).name.lower() in ("ffmpeg", "ffmpeg.exe"):
        return ["--ffmpeg-location", str(Path(path).parent)]
    return ["--ffmpeg-location", str(path)]


def safe_format(fmt):
    """没有 ffmpeg 时不能合并音视频，尽量退到「已含音视频」的整段格式。"""
    if find_ffmpeg():
        return fmt
    for part in fmt.split("/"):
        if "+" not in part:
            return part
    return "b"


def human_size(num):
    if not num or num < 1024:
        return ""
    for unit in ["B", "KB", "MB", "GB"]:
        if num < 1024:
            return "%.1f %s" % (num, unit)
        num /= 1024.0
    return "%.1f TB" % num


def fetch_image(url):
    """代理取图：B站图床会拒绝本地 Referer，这里带上正确的 Referer。"""
    if not url or not url.lower().startswith("http"):
        return None, None
    if url.lower().startswith("http://"):
        url = url.replace("http://", "https://", 1)
    host = urlparse(url).netloc
    referer = "https://www.bilibili.com" if "hdslb" in host or "bilibili" in host else url
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36",
            "Referer": referer,
            "Accept": "image/*,*/*",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return resp.read(), resp.headers.get("Content-Type") or "image/jpeg"
    except Exception:
        return None, None


def popen_kwargs():
    """新进程组，便于取消时连子进程一起结束（Windows 用 creationflags）。"""
    if platform.system() == "Windows":
        return {"creationflags": getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)}
    return {"start_new_session": True}


def kill_tree(proc):
    if not proc:
        return
    try:
        if platform.system() == "Windows":
            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                capture_output=True,
            )
            return
        import signal

        os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
    except Exception:
        try:
            proc.terminate()
        except Exception:
            pass


def proxy_opener(proxy):
    proxy = (proxy or "").strip()
    if proxy:
        return urllib.request.build_opener(
            urllib.request.ProxyHandler({"http": proxy, "https": proxy})
        )
    return urllib.request.build_opener()


_ANDROID_CACHE = {}


def _android():
    """是否运行在 Android（Chaquopy 内嵌环境）。

    判定依据：Chaquopy 会注入一个名为 java 的内置模块，桌面 CPython 没有。
    不能用 sys.platform：Chaquopy 17 起内嵌的是标准 CPython，platform 报 linux；
    也不能用 VDL_INPROC：桌面端调试时同样会设这个变量。
    """
    if "v" in _ANDROID_CACHE:
        return _ANDROID_CACHE["v"]
    result = False
    try:
        if sys.platform == "android":
            result = True
        else:
            import importlib.util

            result = importlib.util.find_spec("java") is not None
    except Exception:
        result = False
    _ANDROID_CACHE["v"] = result
    return result


def _dbg(msg):
    """Android 上把诊断信息写进数据目录，便于 adb 拉取排查（桌面端忽略）。"""
    if not _android():
        return
    try:
        import os as _os

        d = _os.environ.get("VDL_DATA_DIR") or "."
        with open(_os.path.join(d, "vdl_debug.log"), "a", encoding="utf-8") as f:
            f.write(str(msg) + "\n")
    except Exception:
        pass


def _file_bridge():
    """取 Android 侧的 FileBridge，失败返回 None。"""
    try:
        from java import jclass  # type: ignore[import-not-found]

        return jclass("com.vdl.mobile.FileBridge")
    except Exception as exc:
        import traceback

        _dbg("FileBridge 获取失败: %r\n%s" % (exc, traceback.format_exc()))
        return None


def open_file(target):
    """用系统默认程序打开一个具体文件（视频/音频）。返回是否成功。

    Android 必须走 FileProvider 转 content:// 才能把文件交给别的应用，
    桌面端直接用系统 open / startfile / xdg-open。
    """
    if not target:
        return False
    p = Path(str(target))
    if not p.is_file():
        _dbg("open_file: 文件不存在 %s" % (p,))
        return False
    if _android():
        bridge = _file_bridge()
        if bridge is None:
            return False
        try:
            r = bool(bridge.openFile(str(p)))
            _dbg("open_file: openFile(%s) -> %s" % (p, r))
            return r
        except Exception as exc:
            _dbg("open_file: 调用异常 %r" % (exc,))
            return False
    sysname = platform.system()
    try:
        if sysname == "Darwin":
            subprocess.run(["open", str(p)])
        elif sysname == "Windows":
            # os.startfile 只在 Windows 存在，用 getattr 取以免静态检查报未知属性
            getattr(os, "startfile")(str(p))
        else:
            subprocess.run(["xdg-open", str(p)])
        return True
    except Exception:
        return False


def reveal_in_explorer(target, fallback_dir=None):
    """在文件管理器里定位下载文件，跨平台。返回是否成功。"""
    sysname = platform.system()
    folder = str(fallback_dir or BASE_DIR / "downloads")
    if _android():
        _dbg("reveal: platform=%s android=True folder=%s" % (sys.platform, folder))
        bridge = _file_bridge()
        if bridge is None:
            _dbg("reveal: bridge 为 None")
            return False
        try:
            if target and Path(target).exists():
                folder = str(Path(target).parent)
            r = bool(bridge.openFolder(folder))
            _dbg("reveal: openFolder(%s) -> %s" % (folder, r))
            return r
        except Exception as exc:
            _dbg("reveal: 调用异常 %r" % (exc,))
            return False
    try:
        if sysname == "Darwin":
            if target and Path(target).exists():
                subprocess.run(["open", "-R", str(target)])
            else:
                subprocess.run(["open", folder])
        elif sysname == "Windows":
            if target and Path(target).exists():
                subprocess.run(["explorer", "/select,", str(target)])
            else:
                # os.startfile 只在 Windows 存在，用 getattr 取以免静态检查报未知属性
                getattr(os, "startfile")(folder)
        else:
            if target and Path(target).exists():
                folder = str(Path(target).parent)
            subprocess.run(["xdg-open", folder])
        return True
    except Exception:
        return False


def pick_folder(title="选择下载目录", initial=None):
    """弹出系统原生文件夹选择框，跨平台，返回选中的绝对路径或 None。"""
    if _android():
        bridge = _file_bridge()
        if bridge is None:
            return None
        try:
            path = bridge.pickFolderBlocking(120)
            return str(path) if path else None
        except Exception as exc:
            print("[VDL] 目录选择失败:", exc)
            return None
    sysname = platform.system()
    try:
        if sysname == "Darwin":
            script = 'POSIX path of (choose folder with prompt "%s")' % title
            if initial:
                script = 'POSIX path of (choose folder with prompt "%s" default location (POSIX file "%s"))' % (
                    title,
                    initial,
                )
            r = subprocess.run(
                ["osascript", "-e", script], capture_output=True, text=True, timeout=120
            )
            path = (r.stdout or "").strip()
            return path or None
        if sysname == "Windows":
            ps = (
                "Add-Type -AssemblyName System.Windows.Forms;"
                "$f=New-Object System.Windows.Forms.FolderBrowserDialog;"
                "$f.Description='%s';" % title
            )
            if initial:
                ps += "$f.SelectedPath='%s';" % initial
            ps += "if($f.ShowDialog() -eq 'OK'){Write-Output $f.SelectedPath}"
            r = subprocess.run(
                ["powershell", "-NoProfile", "-Command", ps],
                capture_output=True,
                text=True,
                timeout=120,
            )
            path = (r.stdout or "").strip()
            return path or None
        # Linux：优先 zenity，其次 kdialog
        if shutil.which("zenity"):
            r = subprocess.run(
                ["zenity", "--file-selection", "--directory", "--title", title],
                capture_output=True,
                text=True,
                timeout=120,
            )
            path = (r.stdout or "").strip()
            return path or None
        if shutil.which("kdialog"):
            r = subprocess.run(
                ["kdialog", "--getexistingdirectory", initial or str(Path.home()), "--title", title],
                capture_output=True,
                text=True,
                timeout=120,
            )
            path = (r.stdout or "").strip()
            return path or None
    except Exception:
        return None
    return None