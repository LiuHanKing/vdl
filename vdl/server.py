"""本地 Web 服务：提供页面与 JSON 接口，前端是浏览器。"""
import hmac
import json
import os
import subprocess
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

from config import (
    DOMESTIC_SITES,
    GLOBAL_SITES,
    PRESETS,
    SITES,
    explain_error,
    get_download_dir,
    set_download_dir,
    site_of,
)
from download import (
    cancel_task,
    new_task,
    pause_task,
    resume_task,
    snapshot,
    start_task,
    stop_task,
    task_file,
)
from formats import build_formats, estimate_presets
from links import bili_bvid, detect_playlist, prepare
from sniff import SniffError, probe
from runtime import (
    common_opts,
    ensure_tools,
    fetch_image,
    find_ffmpeg,
    ffmpeg_opts,
    human_size,
    impersonate_supported,
    open_file,
    pick_folder,
    reveal_in_explorer,
    ytdlp_cmd,
    ytdlp_version,
)
from ui import HTML
from version import APP_NAME, VERSION


class Handler(BaseHTTPRequestHandler):
    server_version = "VDL/" + VERSION

    def log_message(self, fmt, *args):
        pass

    def _auth_token(self):
        """手机版由外层注入访问令牌；桌面版为空表示不校验。"""
        return (os.environ.get("VDL_TOKEN") or "").strip()

    def _token_ok(self, query):
        want = self._auth_token()
        if not want:
            return True
        got = ""
        for seg in (query or "").split("&"):
            if seg.startswith("t="):
                got = urllib.parse.unquote(seg[2:])
                break
        if not got:
            got = (self.headers.get("X-Vdl-Token") or "").strip()
        return hmac.compare_digest(got, want)

    def _send(self, code, body, ctype="application/json; charset=utf-8"):
        if isinstance(body, (dict, list)):
            body = json.dumps(body, ensure_ascii=False)
        data = body.encode("utf-8") if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        try:
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _json(self):
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            n = 0
        if n <= 0:
            return {}
        try:
            return json.loads(self.rfile.read(n).decode("utf-8") or "{}")
        except Exception:
            return {}

    def do_GET(self):
        path = urlparse(self.path).path
        query = urlparse(self.path).query or ""
        if not self._token_ok(query):
            self._send(403, {"error": "forbidden"})
            return
        if path in ("/", "/index.html"):
            self._send(200, HTML, "text/html; charset=utf-8")
        elif path == "/api/status":
            self._send(
                200,
                {
                    "app": APP_NAME,
                    "version": VERSION,
                    "ffmpeg": bool(find_ffmpeg()),
                    "ytdlp": ytdlp_version(),
                    "dir": str(get_download_dir()),
                    "stealth": impersonate_supported(),
                    "presets": PRESETS,
                    "sites": SITES,
                    "sites_cn": DOMESTIC_SITES,
                    "sites_global": GLOBAL_SITES,
                },
            )
        elif path == "/api/tasks":
            self._send(200, {"tasks": snapshot()})
        elif path == "/api/thumb":
            params = {}
            for seg in (urlparse(self.path).query or "").split("&"):
                if "=" in seg:
                    k, v = seg.split("=", 1)
                    params[k] = urllib.parse.unquote(v)
            data, ctype = fetch_image(params.get("u") or "")
            if data:
                self._send(200, data, ctype)
            else:
                self._send(404, b"", "image/png")
        elif path == "/favicon.ico":
            self._send(204, b"", "image/x-icon")
        else:
            self._send(404, {"error": "not found"})

    def do_POST(self):
        path = urlparse(self.path).path
        query = urlparse(self.path).query or ""
        if not self._token_ok(query):
            self._send(403, {"error": "forbidden"})
            return
        payload = self._json()
        if path == "/api/info":
            self._handle_info(payload)
        elif path == "/api/download":
            self._handle_download(payload)
        elif path == "/api/install-ffmpeg":
            ensure_tools()
            ok = bool(find_ffmpeg())
            self._send(200, {"ok": ok, "ffmpeg": ok})
        elif path == "/api/cancel":
            cancel_task(payload.get("id"))
            self._send(200, {"ok": True})
        elif path == "/api/resume":
            ok, err = resume_task(payload.get("id"))
            self._send(200 if ok else 400, {"ok": ok, "error": err})
        elif path == "/api/pause":
            ok, err = pause_task(payload.get("id"))
            self._send(200 if ok else 400, {"ok": ok, "error": err})
        elif path == "/api/stop":
            ok, err = stop_task(payload.get("id"))
            self._send(200 if ok else 400, {"ok": ok, "error": err})
        elif path == "/api/reveal":
            ok = reveal_in_explorer(task_file(payload.get("id")), get_download_dir())
            self._send(200, {"ok": ok is not False})
        elif path == "/api/open":
            target = task_file(payload.get("id"))
            if not target:
                self._send(400, {"ok": False, "error": "找不到该任务的文件"})
                return
            ok = open_file(target)
            if ok:
                self._send(200, {"ok": True})
            else:
                self._send(400, {"ok": False, "error": "没有可打开该文件的应用"})
        elif path == "/api/pick-dir":
            path = pick_folder("选择下载目录", str(get_download_dir()))
            if not path:
                self._send(200, {"ok": False, "dir": str(get_download_dir())})
                return
            try:
                final = set_download_dir(path)
            except Exception as exc:
                self._send(400, {"error": str(exc)})
                return
            self._send(200, {"ok": True, "dir": str(final)})
        elif path == "/api/set-dir":
            raw = (payload.get("dir") or "").strip()
            if not raw:
                self._send(400, {"error": "目录为空"})
                return
            try:
                final = set_download_dir(raw)
            except Exception as exc:
                self._send(400, {"error": str(exc)})
                return
            self._send(200, {"ok": True, "dir": str(final)})
        else:
            self._send(404, {"error": "not found"})

    def _try_sniff(self, url, site, payload):
        """yt-dlp 认不出的站点，用嗅探器挖真链。成功返回给前端的结构，失败返回 None。"""
        try:
            found = probe(url)
        except SniffError:
            return None
        except Exception:
            return None
        origin = found.get("origin") or ""
        vod_id = found.get("vod_id") or ""
        episodes = found.get("episodes") or []
        streams = found.get("streams") or []
        if not episodes and not streams:
            return None
        rows = [
            {
                "id": "sniff-best",
                "kind": "both",
                "label": "原画 · 嗅探直取",
                "ext": "mp4",
                "vcodec": "",
                "acodec": "",
                "size": "",
                "bytes": 0,
                "height": 0,
                "abr": 0,
            }
        ]
        playlist = None
        if len(episodes) > 1:
            entries = [
                {
                    "index": i,
                    "title": ep.get("name") or ("第 %d 集" % i),
                    "duration": 0,
                    "url": "",
                }
                for i, ep in enumerate(episodes, 1)
            ]
            playlist = {"entries": entries, "count": len(entries)}
        return {
            "url": url,
            "site": site["name"] if site else "",
            "title": found.get("title") or "",
            "uploader": "",
            "duration": 0,
            "thumbnail": "",
            "extractor": "嗅探",
            "formats": rows,
            "estimates": {},
            "est_text": {},
            "ffmpeg": True,
            "playlist": playlist,
            "playlist_title": (playlist and found.get("title")) or "",
            "sniff": {
                "origin": origin,
                "vod_id": vod_id,
                "episodes": episodes,
                "title": found.get("title") or "",
            },
        }

    def _handle_info(self, payload):
        url = prepare(payload.get("url"), payload)
        if not url:
            self._send(400, {"error": "没找到有效链接。请粘贴视频链接或整段分享文案。"})
            return
        site = site_of(url)
        if site and site["level"] == "none":
            self._send(
                200,
                {
                    "kind": "unsupported",
                    "title": "%s：暂不支持" % site["name"],
                    "detail": site["note"],
                    "action": "这是平台加密或内核没有解析器导致的，程序无法绕过。",
                    "url": url,
                    "site": site["name"],
                },
            )
            return
        cmd = (
            ytdlp_cmd()
            + ["-J", "--no-playlist", "--no-warnings"]
            + ffmpeg_opts()
            + common_opts(payload)
            + [url]
        )
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        except subprocess.TimeoutExpired:
            self._send(
                200,
                {
                    "kind": "timeout",
                    "title": "解析超时",
                    "detail": "等待目标站点响应超过 120 秒。",
                    "action": "境外站点请填代理；网络慢可稍后重试。",
                },
            )
            return
        except Exception as exc:
            self._send(200, {"kind": "unknown", "title": "解析出错", "detail": str(exc)})
            return
        if proc.returncode != 0:
            sniffed = self._try_sniff(url, site, payload)
            if sniffed:
                self._send(200, sniffed)
                return
            tail = (proc.stderr or proc.stdout or "").strip().splitlines()[-6:]
            raw_msg = "\n".join(tail) or "yt-dlp 解析失败"
            info = explain_error(raw_msg, site)
            info["raw"] = raw_msg
            self._send(200, dict(info, url=url, site=site["name"] if site else ""))
            return
        try:
            info = json.loads(proc.stdout)
        except Exception:
            self._send(200, {"error": "无法解析 yt-dlp 输出"})
            return

        rows, has_ffmpeg = build_formats(info)
        estimates = estimate_presets(info)
        if not rows:
            sniffed = self._try_sniff(url, site, payload)
            if sniffed:
                self._send(200, sniffed)
                return
            self._send(
                200,
                {
                    "kind": "noformat",
                    "title": "拿不到可下载的视频流",
                    "detail": "解析到了页面标题，但里面没有可用的视频地址。"
                    "最常见的原因是内容受 DRM 加密，或必须登录会员才能取流。",
                    "action": "会员内容请读取已登录浏览器的 Cookie；纯 DRM 加密（如 Netflix）无法下载，"
                    "建议改用平台 App 的官方离线缓存。",
                    "url": url,
                    "site": site["name"] if site else "",
                    "page_title": info.get("title") or "",
                },
            )
            return
        playlist = None
        playlist_title = info.get("title") or ""
        entries, pl_title = detect_playlist(url, payload)
        if entries and len(entries) > 1:
            playlist = {"entries": entries, "count": len(entries)}
            playlist_title = pl_title or playlist_title

        self._send(
            200,
            {
                "url": url,
                "site": site["name"] if site else "",
                "title": info.get("title") or "",
                "uploader": info.get("uploader") or info.get("channel") or "",
                "duration": info.get("duration") or 0,
                "thumbnail": info.get("thumbnail") or "",
                "extractor": info.get("extractor_key") or "",
                "formats": rows,
                "estimates": estimates,
                "est_text": {k: human_size(v) for k, v in estimates.items()},
                "ffmpeg": has_ffmpeg,
                "playlist": playlist,
                "playlist_title": (playlist and playlist_title) or "",
            },
        )

    def _handle_download(self, payload):
        url = prepare(payload.get("url"), payload)
        fmt = (payload.get("format") or "").strip()
        if not url:
            self._send(400, {"error": "没找到有效链接。请粘贴视频链接或整段分享文案。"})
            return
        if not fmt:
            self._send(400, {"error": "未指定格式"})
            return
        task = new_task(payload.get("title") or url, url, fmt, payload)
        start_task(task, url, fmt, payload)
        self._send(200, {"id": task["id"]})


def serve(host="127.0.0.1", start_port=8765, end_port=8800):
    server = None
    port = start_port
    for p in range(start_port, end_port):
        try:
            server = ThreadingHTTPServer((host, p), Handler)
            port = p
            break
        except OSError:
            continue
    if server is None:
        raise RuntimeError("找不到可用端口")
    return server, "http://%s:%d" % (host, port)