"""格式整理：把 yt-dlp 的 formats 数组整理成界面可读的清晰度列表，
并估算各画质档位的文件大小，让用户在下载前就知道要占多少空间。
"""
from config import PRESETS
from runtime import find_ffmpeg, human_size


def _size_of(f):
    return f.get("filesize") or f.get("filesize_approx") or 0


def build_formats(info):
    has_ffmpeg = bool(find_ffmpeg())
    rows = []
    single = info.get("ext") or ""
    for f in info.get("formats") or []:
        vcodec = f.get("vcodec") or "none"
        acodec = f.get("acodec") or "none"
        if f.get("ext") in ("mhtml",):
            continue
        if vcodec == "none" and acodec == "none":
            if not single:
                continue
            acodec = single
        fmt_id = f.get("format_id") or ""
        if not fmt_id:
            continue
        size = _size_of(f)
        kind = "both" if vcodec != "none" and acodec != "none" else (
            "video" if vcodec != "none" else "audio"
        )
        if kind == "audio":
            abr = f.get("abr")
            label = "音频 · %s" % (("%d kbps" % abr) if abr else f.get("ext", ""))
        else:
            h = f.get("height")
            label = "%s · %s" % (("%dp" % h) if h else (f.get("resolution") or "视频"), f.get("ext", ""))
            label += " · 含音频" if kind == "both" else " · 纯视频"
        rows.append(
            {
                "id": fmt_id,
                "kind": kind,
                "label": label,
                "ext": f.get("ext", ""),
                "vcodec": vcodec if vcodec != "none" else "",
                "acodec": acodec if acodec != "none" else "",
                "size": human_size(size),
                "bytes": int(size or 0),
                "height": f.get("height") or 0,
                "abr": f.get("abr") or 0,
            }
        )
    rows.sort(key=lambda r: (r["kind"] != "both", -(r["height"] or 0), -(r["abr"] or 0)))
    return rows, has_ffmpeg


def _pick_video(raw, max_height=None, best=True):
    """在原始 formats 里挑一个视频流（best=最高，否则最低）。"""
    cands = []
    for f in raw:
        if (f.get("vcodec") or "none") == "none":
            continue
        h = f.get("height") or 0
        if max_height is not None and h and h > max_height:
            continue
        cands.append(f)
    if not cands:
        return None
    cands.sort(key=lambda f: (f.get("height") or 0, f.get("tbr") or 0), reverse=best)
    return cands[0]


def _pick_audio(raw, best=True):
    cands = [f for f in raw if (f.get("acodec") or "none") != "none" and (f.get("vcodec") or "none") == "none"]
    if not cands:
        cands = [f for f in raw if (f.get("acodec") or "none") != "none"]
    if not cands:
        return None
    cands.sort(key=lambda f: f.get("abr") or f.get("tbr") or 0, reverse=best)
    return cands[0]


def estimate_presets(info):
    """估算每个画质档位的总大小（含合并后的音频），返回 {key: 字节}。

    只用 filesize / filesize_approx 能拿到的数据；拿不到就返回 0，
    前端会把 0 当作「未知大小」处理。
    """
    raw = info.get("formats") or []
    out = {}
    for p in PRESETS:
        key = p["key"]
        if key == "audio":
            a = _pick_audio(raw)
            out[key] = int(_size_of(a)) if a else 0
            continue
        if key == "best":
            v = _pick_video(raw)
        elif key == "worst":
            v = _pick_video(raw, best=False)
        else:
            v = _pick_video(raw, max_height=int(key))
        if not v:
            out[key] = 0
            continue
        total = _size_of(v)
        if (v.get("acodec") or "none") == "none":
            a = _pick_audio(raw)
            if a:
                total += _size_of(a)
        out[key] = int(total or 0)
    return out