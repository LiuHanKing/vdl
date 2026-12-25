"""下载任务：调用 yt-dlp 子进程，逐行解析输出并实时回报进度。

任务记录会写入项目目录的 tasks.json，程序重启后可以接着下未完成的部分。
"""
import json
import os
import platform
import re
import signal
import subprocess
import threading
import time
import uuid
from pathlib import Path

from config import BASE_DIR, BIN_DIR, TASKS_FILE, explain_error, get_download_dir
from links import bili_bvid, url_without_page
from runtime import (
    common_opts,
    ffmpeg_opts,
    inproc_mode,
    kill_tree,
    popen_kwargs,
    safe_format,
    ytdlp_cmd,
)
from sniff import SniffError, episode_stream

TASKS = {}
TASKS_LOCK = threading.Lock()
SAVE_LOCK = threading.Lock()
MAX_RECORDS = 60
SAVE_INTERVAL = 2.0

PERCENT_RE = re.compile(r"\[download\]\s+(\d+(?:\.\d+)?)%")
SPEED_RE = re.compile(r"at\s+(\S+(?:\s*/\s*s)?)\s+ETA\s+(\S+)")
DEST_RE = re.compile(r'^\[download\]\s+Destination:\s+(.+)$')
MERGE_RE = re.compile(r'\[Merger\]\s+Merging formats into\s+"(.+)"')
EXIST_RE = re.compile(r'^\[download\]\s+(.+)\s+has already been downloaded$')
ITEM_RE = re.compile(r"\[download\]\s+Downloading item\s+(\d+)\s+of\s+(\d+)")
PL_PREFIX_RE = re.compile(r"^\[download\]\s+Downloading playlist:\s*(.+)$")

RECORD_FIELDS = (
    "id",
    "title",
    "url",
    "fmt",
    "mode",
    "items",
    "opts",
    "status",
    "percent",
    "speed",
    "eta",
    "stage",
    "file",
    "error",
    "hint",
    "item_index",
    "item_total",
    "playlist_title",
    "pid",
    "command",
    "created",
)

RESUMABLE = ("interrupted", "error", "canceled", "paused")


def _record(task):
    return {k: task.get(k) for k in RECORD_FIELDS if k in task}


def save_tasks():
    """把任务列表落到 tasks.json，写临时文件再替换，避免写坏。"""
    with TASKS_LOCK:
        rows = [_record(t) for t in TASKS.values()]
    rows = rows[-MAX_RECORDS:]
    tmp = TASKS_FILE.parent / (TASKS_FILE.name + ".tmp")
    with SAVE_LOCK:
        try:
            tmp.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
            os.replace(str(tmp), str(TASKS_FILE))
        except Exception:
            try:
                tmp.unlink(missing_ok=True)
            except Exception:
                pass


def _pid_alive(pid):
    try:
        pid = int(pid)
    except (TypeError, ValueError):
        return False
    if pid <= 0:
        return False
    if platform.system() == "Windows":
        try:
            r = subprocess.run(
                ["tasklist", "/FI", "PID eq %d" % pid],
                capture_output=True,
                text=True,
                timeout=15,
            )
            return str(pid) in (r.stdout or "")
        except Exception:
            return False
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except Exception:
        return False


def _kill_pid(pid):
    """按 pid 结束进程（连同子进程），用于清理上次遗留的下载进程。"""
    try:
        pid = int(pid)
    except (TypeError, ValueError):
        return
    if pid <= 0:
        return
    if platform.system() == "Windows":
        try:
            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(pid)],
                capture_output=True,
                timeout=20,
            )
        except Exception:
            pass
        return
    try:
        os.killpg(os.getpgid(pid), signal.SIGTERM)
        return
    except Exception:
        pass
    try:
        os.kill(pid, signal.SIGTERM)
    except Exception:
        pass


def _ps_rows():
    """列出 (pid, ppid, command)，非 POSIX 系统返回空。"""
    if platform.system() == "Windows":
        return []
    try:
        r = subprocess.run(
            ["ps", "-ax", "-o", "pid=,ppid=,command="],
            capture_output=True,
            text=True,
            timeout=20,
        )
    except Exception:
        return []
    rows = []
    for line in (r.stdout or "").splitlines():
        parts = line.strip().split(None, 2)
        if len(parts) < 3:
            continue
        pid, ppid, cmd = parts
        if not pid.isdigit():
            continue
        rows.append((int(pid), int(ppid) if ppid.isdigit() else -1, cmd))
    return rows


def _orphan_ytdlp_pids():
    """找出本项目遗留的 yt-dlp 进程：父进程是 1，或者父进程已不存在。

    只认命令里带本项目路径的，避免误杀用户在别处跑的 yt-dlp。
    """
    rows = _ps_rows()
    alive = {pid for pid, _ppid, _cmd in rows}
    marks = (str(BIN_DIR), str(BASE_DIR))
    out = []
    for pid, ppid, cmd in rows:
        if "yt-dlp" not in cmd and "yt_dlp" not in cmd:
            continue
        if not any(m in cmd for m in marks):
            continue
        if ppid == 1 or ppid not in alive:
            out.append((pid, cmd))
    return out


def _kill_app(pid):
    """只结束这个程序实例本身，不碰它的进程组（否则会连带杀掉启动它的终端）。"""
    try:
        pid = int(pid)
    except (TypeError, ValueError):
        return
    if pid <= 0 or pid == os.getpid():
        return
    if platform.system() == "Windows":
        try:
            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(pid)],
                capture_output=True,
                timeout=20,
            )
        except Exception:
            pass
        return
    try:
        os.kill(pid, signal.SIGTERM)
    except Exception:
        pass


def _other_app_pids():
    """找出还在跑的其他实例（旧程序没关就再开一个，会双写任务文件）。"""
    me = os.getpid()
    marks = (str(BASE_DIR / "app.py"),)
    out = []
    for pid, _ppid, cmd in _ps_rows():
        if pid == me:
            continue
        if any(m in cmd for m in marks):
            out.append(pid)
    return out


def _arg_after(argv, flag):
    for i, a in enumerate(argv):
        if a == flag and i + 1 < len(argv):
            return argv[i + 1]
    return ""


def _adopt_orphans(known_urls):
    """把遗留进程的命令行反推成任务记录，让用户能一键接着下。

    旧版程序没有持久化，正在跑的下载在 tasks.json 里查不到；直接杀掉就丢任务，
    所以先按命令行还原出链接、格式、目录，再登记成「已中断」。
    """
    adopted = []
    for pid, cmd in _orphan_ytdlp_pids():
        argv = cmd.split()
        url = ""
        for a in argv:
            if a.startswith("http://") or a.startswith("https://"):
                url = a
        if not url or url in known_urls:
            _kill_pid(pid)
            continue
        fmt = _arg_after(argv, "-f") or "bv*+ba/b"
        mode = "playlist" if "--yes-playlist" in argv else "single"
        items = _arg_after(argv, "--playlist-items")
        cookies = _arg_after(argv, "--cookies-from-browser")
        stealth = "--impersonate" in argv
        proxy = _arg_after(argv, "--proxy")
        referer = _arg_after(argv, "--referer")
        out_dir = _arg_after(argv, "-P")
        _kill_pid(pid)
        time.sleep(0.3)
        title = url
        if mode == "playlist" and out_dir:
            try:
                subs = [d for d in Path(out_dir).iterdir() if d.is_dir()]
                if len(subs) == 1:
                    title = subs[0].name
            except Exception:
                pass
        task = {
            "id": uuid.uuid4().hex[:10],
            "title": title,
            "url": url,
            "fmt": fmt,
            "mode": mode,
            "items": [int(x) for x in items.split(",") if x.strip().isdigit()] if items else [],
            "opts": {
                "cookies": cookies,
                "stealth": stealth,
                "proxy": proxy,
                "referer": referer,
            },
            "status": "interrupted",
            "percent": 0.0,
            "speed": "",
            "eta": "",
            "stage": "已中断（上次运行遗留）",
            "file": "",
            "error": "",
            "hint": None,
            "item_index": 0,
            "item_total": 0,
            "playlist_title": title if mode == "playlist" else "",
            "pid": 0,
            "command": "",
            "created": time.strftime("%Y-%m-%d %H:%M:%S"),
        }
        adopted.append(task)
        known_urls.add(url)
    return adopted


def _pid_is_ytdlp(pid, url=""):
    for p, _ppid, cmd in _ps_rows():
        if p != int(pid):
            continue
        if "yt-dlp" not in cmd and "yt_dlp" not in cmd:
            return False
        if url and bili_bvid(url) and bili_bvid(url) not in cmd:
            return False
        return True
    return False


def recover_tasks():
    """启动时恢复任务：结束上次遗留的下载进程，把未完成的任务标成可继续。

    按「新程序统一接管」的策略：遗留进程一律清掉，用户点「继续下载」后
    由新程序用原参数重跑，靠 .part 断点续、已完成的集自动跳过。
    旧版程序遗留、没有记录的那批，按命令行反推成一条可续记录。
    """
    for pid in _other_app_pids():
        _kill_app(pid)
        time.sleep(0.2)
    try:
        raw = json.loads(TASKS_FILE.read_text(encoding="utf-8"))
    except Exception:
        raw = []
    loaded = []
    for r in raw if isinstance(raw, list) else []:
        if not isinstance(r, dict) or not r.get("id"):
            continue
        t = dict(r)
        t["proc"] = None
        t["canceled"] = False
        t["paused"] = False
        t["log"] = ""
        if t.get("status") in ("running", "pending", "background"):
            pid = t.get("pid")
            if pid:
                _kill_pid(pid)
            t["status"] = "interrupted"
            t["stage"] = "已中断"
            t["speed"] = ""
            t["eta"] = ""
            t["pid"] = 0
        loaded.append(t)
    known = {t.get("url") for t in loaded if t.get("url")}
    loaded.extend(_adopt_orphans(known))
    with TASKS_LOCK:
        for t in loaded:
            TASKS[t["id"]] = t
    if loaded:
        save_tasks()
    return len(loaded)


def shutdown_tasks():
    """程序正常退出：结束子进程，把正在跑的任务记成可继续。"""
    procs = []
    with TASKS_LOCK:
        for t in TASKS.values():
            if t.get("status") in ("running", "pending"):
                t["canceled"] = True
                t["status"] = "interrupted"
                t["stage"] = "已中断"
                if t.get("proc"):
                    procs.append(t["proc"])
                t["proc"] = None
    for p in procs:
        kill_tree(p)
    save_tasks()


def parse_progress(line, task):
    m = ITEM_RE.search(line)
    if m:
        task["item_index"] = int(m.group(1))
        task["item_total"] = int(m.group(2))
        task["percent"] = 0.0
    mp = PL_PREFIX_RE.search(line)
    if mp:
        task["playlist_title"] = mp.group(1).strip()
    p = PERCENT_RE.search(line)
    if p:
        cur = float(p.group(1))
        total = task.get("item_total") or 0
        if total:
            idx = task.get("item_index") or 1
            task["percent"] = ((idx - 1) + cur / 100.0) / total * 100.0
            task["item_percent"] = cur
        else:
            task["percent"] = cur
    sp = SPEED_RE.search(line)
    if sp:
        task["speed"] = sp.group(1).strip()
        task["eta"] = sp.group(2).strip()
    if "[ExtractAudio]" in line:
        task["stage"] = "提取音频"
    elif "[Merger]" in line:
        task["stage"] = "合并音视频"
    elif "[Fixup" in line:
        task["stage"] = "修复容器"


def new_task(title, url, fmt="", payload=None):
    """登记一个新任务，返回任务对象（实际下载由线程跑 run_download）。"""
    tid = uuid.uuid4().hex[:10]
    payload = payload or {}
    task = {
        "id": tid,
        "title": title or url,
        "url": url,
        "fmt": fmt,
        "mode": payload.get("mode") or "single",
        "items": list(payload.get("items") or []),
        "opts": {
            "cookies": payload.get("cookies") or "",
            "stealth": bool(payload.get("stealth")),
            "proxy": (payload.get("proxy") or "").strip(),
            "referer": (payload.get("referer") or "").strip(),
            "origin": payload.get("origin") or "",
            "vod_id": payload.get("vod_id") or "",
            "episodes": list(payload.get("episodes") or []),
        },
        "status": "pending",
        "percent": 0.0,
        "speed": "",
        "eta": "",
        "stage": "准备中",
        "file": "",
        "error": "",
        "proc": None,
        "canceled": False,
        "paused": False,
        "command": "",
        "item_index": 0,
        "item_total": 0,
        "playlist_title": "",
        "pid": 0,
        "created": time.strftime("%Y-%m-%d %H:%M:%S"),
    }
    with TASKS_LOCK:
        TASKS[tid] = task
    save_tasks()
    return task


def start_task(task, url, fmt, payload):
    th = threading.Thread(
        target=run_download, args=(task["id"], url, fmt, payload), daemon=True
    )
    th.start()


def cancel_task(tid):
    proc = None
    with TASKS_LOCK:
        t = TASKS.get(tid)
        if t:
            t["canceled"] = True
            proc = t.get("proc")
    kill_tree(proc)
    if proc is None:
        with TASKS_LOCK:
            t = TASKS.get(tid)
            pid = t.get("pid") if t else None
        _kill_pid(pid)
    save_tasks()


def pause_task(tid):
    """暂停下载：结束进程但保留 .part 断点，任务标成可继续。

    和「取消」的区别只是状态不同——取消是主动放弃，暂停是随时能接上。
    """
    proc = None
    with TASKS_LOCK:
        t = TASKS.get(tid)
        if not t:
            return False, "任务不存在"
        if t.get("status") not in ("running", "pending"):
            return False, "这条任务不在下载中"
        t["paused"] = True
        t["canceled"] = False
        proc = t.get("proc")
    kill_tree(proc)
    if proc is None:
        with TASKS_LOCK:
            t = TASKS.get(tid)
            pid = t.get("pid") if t else None
        _kill_pid(pid)
    with TASKS_LOCK:
        t = TASKS.get(tid)
        if t and t.get("status") == "running":
            t["status"] = "paused"
            t["stage"] = "已暂停"
            t["speed"] = ""
            t["eta"] = ""
            t["proc"] = None
            t["pid"] = 0
    save_tasks()
    return True, ""


def stop_task(tid):
    """结束一条已中断记录可能残留的下载进程（用于手动兜底清理）。"""
    with TASKS_LOCK:
        t = TASKS.get(tid)
        if not t:
            return False, "任务不存在"
        pid = t.get("pid")
    _kill_pid(pid)
    with TASKS_LOCK:
        t = TASKS.get(tid)
        if t:
            t["pid"] = 0
    save_tasks()
    return True, ""


def resume_task(tid):
    """用原来的参数重新拉起下载，靠 .part 断点续、已完成集自动跳过。"""
    with TASKS_LOCK:
        t = TASKS.get(tid)
        if not t:
            return False, "任务不存在"
        if t.get("status") in ("running", "pending"):
            return False, "这条任务正在下载中"
        url = t.get("url") or ""
        fmt = t.get("fmt") or ""
        mode = t.get("mode") or "single"
        if mode == "sniff":
            opts = t.get("opts") or {}
            if not opts.get("origin") or not opts.get("episodes"):
                return False, "这条嗅探记录缺少取流信息，请重新解析后再下载"
        elif not url or not fmt:
            return False, "这条记录缺少链接或格式，无法继续"
        pid = t.get("pid")
    if pid and _pid_alive(pid) and _pid_is_ytdlp(pid, url):
        _kill_pid(pid)
        time.sleep(0.4)
    with TASKS_LOCK:
        t = TASKS.get(tid)
        if not t:
            return False, "任务不存在"
        t.update(
            {
                "status": "pending",
                "percent": 0.0,
                "speed": "",
                "eta": "",
                "stage": "准备中",
                "error": "",
                "hint": None,
                "canceled": False,
                "paused": False,
                "proc": None,
                "pid": 0,
                "item_index": 0,
                "item_total": 0,
            }
        )
    payload = dict(t.get("opts") or {})
    payload["mode"] = t.get("mode") or "single"
    payload["items"] = t.get("items") or []
    start_task(t, url, fmt, payload)
    save_tasks()
    return True, ""


def task_file(tid):
    with TASKS_LOCK:
        t = TASKS.get(tid)
        return t.get("file") if t else None


def snapshot():
    with TASKS_LOCK:
        rows = [
            {
                "id": t["id"],
                "title": t["title"],
                "status": t["status"],
                "percent": t.get("percent", 0.0),
                "speed": t.get("speed", ""),
                "eta": t.get("eta", ""),
                "stage": t.get("stage", ""),
                "file": t.get("file", ""),
                "error": t.get("error", ""),
                "hint": t.get("hint") or None,
                "item_index": t.get("item_index", 0),
                "item_total": t.get("item_total", 0),
                "created": t.get("created", ""),
                "can_resume": t.get("status") in RESUMABLE
                and bool(t.get("url"))
                and bool(t.get("fmt")),
            }
            for t in TASKS.values()
        ]
    rows.sort(key=lambda x: x["created"] or x["id"], reverse=True)
    return rows


def _safe_name(name):
    """把标题里不能做文件名的字符换掉，避免建目录失败。"""
    clean = re.sub(r'[\\/:*?"<>|\r\n\t]', " ", name or "").strip()
    clean = re.sub(r"\s+", " ", clean)
    return clean[:120] or "video"


def _run_ytdlp(task, cmd, on_line=None):
    """跑一次 yt-dlp，实时解析输出；返回退出码。

    桌面版走子进程（可随时杀掉）；手机版走进程内调用，靠回调中断。
    """
    if inproc_mode():
        return _run_ytdlp_inproc(task, cmd, on_line)
    try:
        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
            **popen_kwargs(),
        )
    except Exception as exc:
        with TASKS_LOCK:
            task["error"] = str(exc)
        return -1, []
    with TASKS_LOCK:
        task["proc"] = proc
        task["pid"] = proc.pid
    last_lines = []
    last_save = time.monotonic()
    for raw in proc.stdout:
        line = raw.rstrip()
        if not line:
            continue
        last_lines.append(line)
        if len(last_lines) > 200:
            last_lines.pop(0)
        if on_line:
            on_line(line)
        with TASKS_LOCK:
            task["log"] = "\n".join(last_lines[-6:])
        if time.monotonic() - last_save >= SAVE_INTERVAL:
            save_tasks()
            last_save = time.monotonic()
    code = proc.wait()
    with TASKS_LOCK:
        task["proc"] = None
        task["pid"] = 0
    return code, last_lines


def _run_ytdlp_inproc(task, cmd, on_line=None):
    """进程内执行：cmd 里的可执行前缀去掉，其余参数原样交给 yt-dlp 解析。"""
    import inproc
    from yt_dlp.utils import DownloadCancelled

    argv = _strip_exe(cmd)
    last_lines = []
    last_save = time.monotonic()

    def handle_line(line):
        last_lines.append(line)
        if len(last_lines) > 200:
            last_lines.pop(0)
        if on_line:
            on_line(line)
        with TASKS_LOCK:
            task["log"] = "\n".join(last_lines[-6:])

    def should_stop():
        return bool(task.get("paused") or task.get("canceled"))

    def tick(_status):
        nonlocal last_save
        if time.monotonic() - last_save >= SAVE_INTERVAL:
            save_tasks()
            last_save = time.monotonic()

    try:
        code = inproc.run(argv, on_line=handle_line, on_tick=tick, should_stop=should_stop)
    except DownloadCancelled:
        code = -2
    except Exception as exc:
        handle_line(str(exc) or exc.__class__.__name__)
        code = -1
    with TASKS_LOCK:
        task["proc"] = None
        task["pid"] = 0
    return code, last_lines


def _strip_exe(cmd):
    """把 [内核路径] 或 [python, -m, yt_dlp] 这类前缀去掉，只留参数。"""
    if not cmd:
        return []
    head = os.path.basename(str(cmd[0])).lower()
    if "yt-dlp" in head or "yt_dlp" in head:
        return list(cmd[1:])
    if len(cmd) >= 3 and cmd[1] == "-m" and str(cmd[2]).replace("_", "-") == "yt-dlp":
        return list(cmd[3:])
    return list(cmd[1:])


def _stopped(task):
    return bool(task.get("paused") or task.get("canceled"))


def run_sniff(task, payload):
    """嗅探模式：逐集换出真链再交给 yt-dlp 下，边下边更新总进度。"""
    origin = payload.get("origin") or ""
    vod_id = payload.get("vod_id") or ""
    episodes = payload.get("episodes") or []
    items = payload.get("items") or []
    title = payload.get("title") or task["title"]
    out_dir = get_download_dir() / _safe_name(title)
    try:
        out_dir.mkdir(parents=True, exist_ok=True)
    except Exception as exc:
        with TASKS_LOCK:
            task["status"] = "error"
            task["error"] = "建目录失败：%s" % exc
        save_tasks()
        return

    picks = episodes
    if items:
        picks = [episodes[i - 1] for i in items if 0 < i <= len(episodes)]
    total = len(picks)
    if not total:
        with TASKS_LOCK:
            task["status"] = "error"
            task["error"] = "没有可下载的集数"
        save_tasks()
        return

    fmt = safe_format(task.get("fmt") or "bv*+ba/b")
    errors = []
    for pos, ep in enumerate(picks, 1):
        if _stopped(task):
            break
        with TASKS_LOCK:
            task["status"] = "running"
            task["item_index"] = pos
            task["item_total"] = total
            task["stage"] = "取流 %s" % (ep.get("name") or ("第 %d 集" % pos))
            task["percent"] = (pos - 1) / total * 100.0
        save_tasks()

        try:
            stream = episode_stream(origin, vod_id, ep.get("sid"), ep.get("nid"))
        except SniffError as exc:
            errors.append("%s：%s" % (ep.get("name"), exc))
            continue
        if not stream:
            errors.append("%s：没换到播放地址" % ep.get("name"))
            continue

        name = "%03d - %s" % (pos, _safe_name(ep.get("name") or ("第 %d 集" % pos)))
        opts = dict(payload)
        opts["referer"] = origin + "/"
        cmd = (
            ytdlp_cmd()
            + ["--newline", "--no-color", "--concurrent-fragments", "4"]
            + ["--no-playlist", "-P", str(out_dir), "-o", name + ".%(ext)s"]
            + ffmpeg_opts()
            + common_opts(opts)
            + ["-f", fmt, stream]
        )

        def on_line(line, _pos=pos):
            parse_progress(line, task)
            with TASKS_LOCK:
                cur = task.get("item_percent") or 0.0
                task["percent"] = ((_pos - 1) + cur / 100.0) / total * 100.0
                task["item_index"] = _pos
                task["item_total"] = total
            md = MERGE_RE.search(line) or DEST_RE.search(line) or EXIST_RE.search(line)
            if md:
                with TASKS_LOCK:
                    task["file"] = md.group(1)

        code, lines = _run_ytdlp(task, cmd, on_line)
        if _stopped(task):
            break
        if code != 0:
            errors.append("%s：%s" % (ep.get("name"), (lines[-1] if lines else "退出码 %s" % code)))

    with TASKS_LOCK:
        if task.get("paused"):
            task["status"] = "paused"
            task["stage"] = "已暂停"
        elif task.get("canceled"):
            task["status"] = "canceled"
            task["stage"] = "已取消"
        elif errors:
            task["status"] = "error"
            task["error"] = "\n".join(errors[-6:])
            task["hint"] = explain_error(task["error"])
        else:
            task["status"] = "done"
            task["percent"] = 100.0
            task["stage"] = "完成"
    save_tasks()


def run_download(task_id, url, fmt, payload):
    task = TASKS[task_id]
    mode = payload.get("mode") or "single"
    if mode == "sniff":
        with TASKS_LOCK:
            task["status"] = "running"
            task["stage"] = "准备取流"
        save_tasks()
        run_sniff(task, payload)
        return
    items = payload.get("items") or []
    fmt = safe_format(fmt)
    if mode == "playlist":
        url = url_without_page(url)
    out_dir = get_download_dir()

    cmd = ytdlp_cmd() + ["--newline", "--no-color", "--concurrent-fragments", "4"]
    if mode == "playlist":
        cmd += [
            "--yes-playlist",
            "--ignore-errors",
            "-P",
            str(out_dir),
            "-o",
            "%(playlist_title,playlist_id).80B/%(playlist_index)03d - %(title).140B.%(ext)s",
        ]
        if bili_bvid(url):
            cmd += ["--replace-in-metadata", "title", r"^.*?p\d+\s*", ""]
        if items:
            cmd += ["--playlist-items", ",".join(str(i) for i in items)]
    else:
        cmd += [
            "--no-playlist",
            "-P",
            str(out_dir),
            "-o",
            "%(title).150B [%(id)s].%(ext)s",
        ]
    cmd += ffmpeg_opts()
    cmd += common_opts(payload)
    cmd += ["-f", fmt, url]

    with TASKS_LOCK:
        task["command"] = " ".join(cmd[1:])
        task["status"] = "running"
        task["stage"] = "下载中"
    save_tasks()

    def on_line(line):
        parse_progress(line, task)
        md = MERGE_RE.search(line)
        d = DEST_RE.search(line)
        ex = EXIST_RE.search(line)
        if md or d or ex:
            with TASKS_LOCK:
                task["file"] = (md or d or ex).group(1)

    if inproc_mode():
        code, last_lines = _run_ytdlp_inproc(task, cmd, on_line)
    else:
        try:
            proc = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
                **popen_kwargs(),
            )
        except Exception as exc:
            with TASKS_LOCK:
                task["status"] = "error"
                task["error"] = str(exc)
            save_tasks()
            return
        with TASKS_LOCK:
            task["proc"] = proc
            task["pid"] = proc.pid
        last_lines = []
        last_save = time.monotonic()
        for raw in proc.stdout:
            line = raw.rstrip()
            if not line:
                continue
            last_lines.append(line)
            if len(last_lines) > 200:
                last_lines.pop(0)
            on_line(line)
            with TASKS_LOCK:
                task["log"] = "\n".join(last_lines[-6:])
            if time.monotonic() - last_save >= SAVE_INTERVAL:
                save_tasks()
                last_save = time.monotonic()
        code = proc.wait()

    with TASKS_LOCK:
        task["proc"] = None
        if task.get("paused"):
            task["status"] = "paused"
            task["stage"] = "已暂停"
            task["speed"] = ""
            task["eta"] = ""
            task["pid"] = 0
        elif task.get("canceled"):
            task["status"] = "canceled"
            task["stage"] = "已取消"
        elif code == 0:
            task["status"] = "done"
            task["percent"] = 100.0
            task["stage"] = "完成"
        else:
            task["status"] = "error"
            raw_msg = "\n".join(last_lines[-8:]) or ("yt-dlp 退出码 %s" % code)
            task["error"] = raw_msg
            task["hint"] = explain_error(raw_msg)
    save_tasks()