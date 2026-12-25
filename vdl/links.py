"""链接清洗与解析：从分享文案提取链接、去追踪参数、识别 B站合集、通用合集解析。"""
import json
import re
import subprocess
import urllib.request
from urllib.parse import urlparse

from config import site_of
from runtime import common_opts, ffmpeg_opts, proxy_opener, ytdlp_cmd

URL_RE = re.compile(r"https?://[^\s\u3000<>\"'（）【】《》，。；：！？、]+")
BV_RE = re.compile(r"BV[0-9A-Za-z]{10}")
TRAIL_RE = re.compile(r"[),.;:!?'\"】》」…]+$")
SONG_MID_RE = re.compile(r"songid=(\d+)|songDetail/(\d+)|songmid=([0-9A-Za-z]+)")

TRACK_PARAMS = {
    "share_source", "share_medium", "share_plat", "share_session_id",
    "share_tag", "share_times", "vd_source", "spm_id_from", "from",
    "from_source", "unique_k", "bb2", "timestamp", "ts", "seid", "mid",
}


def extract_url(text):
    """从整段分享文案里捞出真正的链接，去掉标题等中文。"""
    text = (text or "").strip()
    m = URL_RE.search(text)
    if m:
        return TRAIL_RE.sub("", m.group(0))
    m = BV_RE.search(text)
    if m:
        return "https://www.bilibili.com/video/%s" % m.group(0)
    return None


def clean_url(url):
    """去掉分享里的追踪参数，只保留有用的部分。"""
    p = urlparse(url)
    if not p.scheme or not p.netloc:
        return url
    keep = []
    for seg in (p.query or "").split("&"):
        if not seg:
            continue
        if seg.split("=")[0].lower() in TRACK_PARAMS:
            continue
        keep.append(seg)
    query = ("?" + "&".join(keep)) if keep else ""
    return "%s://%s%s%s" % (p.scheme, p.netloc, p.path, query)


def bili_bvid(url):
    m = BV_RE.search(url or "")
    return m.group(0) if m else None


def url_without_page(url):
    """B站合集下载时去掉 ?p=N，避免单集定位干扰选集范围。"""
    if not bili_bvid(url):
        return url
    p = urlparse(url)
    if not p.query:
        return url
    keep = [s for s in p.query.split("&") if s and s.split("=")[0].lower() != "p"]
    query = ("?" + "&".join(keep)) if keep else ""
    return "%s://%s%s%s" % (p.scheme, p.netloc, p.path, query)


def resolve_short_link(url):
    """跟随一次跳转，取出真实页面里的歌曲 id。"""
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 16_0 like Mac OS X) "
            "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.0 Mobile Safari/604.1",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            final = resp.geturl() or ""
            body = resp.read(200000).decode("utf-8", "ignore")
    except Exception:
        return None
    m = SONG_MID_RE.search(final) or SONG_MID_RE.search(body)
    return next((g for g in m.groups() if g), None) if m else None


def normalize_url(url):
    """把 QQ 音乐等站点的分享短链/新版路径转成 yt-dlp 能识别的形式。"""
    p = urlparse(url)
    host = p.netloc.lower()
    if "qq.com" not in host:
        return url
    mid = None
    m = SONG_MID_RE.search(url)
    if m:
        mid = next(g for g in m.groups() if g)
    if not mid and "/u?" in url:
        mid = resolve_short_link(url)
    if mid and mid.isdigit():
        return "https://y.qq.com/n/ryqq/songDetail/%s" % mid
    return url


def prepare(raw, payload=None):
    """统一入口：提取链接 → 去追踪参数 → 特殊站点归一化。"""
    url = extract_url(raw)
    if not url:
        return None
    url = clean_url(url)
    url = normalize_url(url)
    return url


def bili_pagelist(bvid, payload):
    """直接读 B站公开 pagelist 接口，比拉全量元数据快得多。"""
    req = urllib.request.Request(
        "https://api.bilibili.com/x/player/pagelist?bvid=%s" % bvid,
        headers={
            "Referer": "https://www.bilibili.com",
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36",
        },
    )
    try:
        with proxy_opener((payload or {}).get("proxy")).open(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except Exception:
        return None
    if data.get("code") != 0:
        return None
    entries = []
    for p in data.get("data") or []:
        idx = p.get("page")
        if not isinstance(idx, int):
            continue
        entries.append(
            {
                "index": idx,
                "title": p.get("part") or ("第 %d 集" % idx),
                "duration": p.get("duration") or 0,
                "url": "https://www.bilibili.com/video/%s?p=%d" % (bvid, idx),
            }
        )
    return entries or None


def flat_playlist(url, payload):
    """通用合集解析：YouTube 播放列表 / 抖音合集 / TikTok 等都用它。"""
    cmd = (
        ytdlp_cmd()
        + ["-J", "--flat-playlist", "--no-warnings", "--playlist-end", "500"]
        + ffmpeg_opts()
        + common_opts(payload)
        + [url]
    )
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=90)
    except Exception:
        return None, None
    if proc.returncode != 0:
        return None, None
    try:
        info = json.loads(proc.stdout)
    except Exception:
        return None, None
    if info.get("_type") != "playlist":
        return None, None
    entries = []
    for i, e in enumerate(info.get("entries") or [], 1):
        if not e:
            continue
        idx = e.get("index") or i
        entries.append(
            {
                "index": idx,
                "title": e.get("title") or e.get("id") or ("第 %d 个" % idx),
                "duration": e.get("duration") or 0,
                "url": e.get("url") or e.get("webpage_url") or "",
            }
        )
    return (entries or None), (info.get("title") or info.get("id") or "")


def detect_playlist(url, payload):
    """按平台决定合集怎么解析，返回 (entries, title)。"""
    bvid = bili_bvid(url)
    if bvid:
        entries = bili_pagelist(bvid, payload)
        if entries:
            return entries, None
        return None, None
    if "list=" in url or "/collection" in url or "/playlist" in url or "/sets/" in url:
        return flat_playlist(url, payload)
    return None, None