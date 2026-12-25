"""嗅探式取流：给 yt-dlp 认不出的站点（盗版影视站等）兜底。

不针对具体域名，而是识别这类「套壳影视站」的通性：
  1. 苹果CMS 系：/vod/<id> 详情页 + /api.php/vod/get_detail?vod_id=<id>
  2. 票据链：episode 接口签票 → resolve 接口换流地址
  3. 有的站点直接在页面里内嵌 m3u8 / mp4
嗅探只负责「把真链挖出来」，下载仍交给 yt-dlp。
"""
import base64
import http.cookiejar
import json
import re
import urllib.request
from urllib.parse import urlparse

UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

VOD_ID_RE = re.compile(r"/vod/(\d+)")
DIRECT_RE = re.compile(r"https?://[^\"'<>\s\\]+\.(?:m3u8|mp4)(?:[^\"'<>\s\\]*)?")

SESSION = None


class SniffError(Exception):
    """嗅探失败，带一句给人看的原因。"""


def _session():
    """票据链绑会话：整条链路共用一份 Cookie，否则 resolve 会 403。"""
    global SESSION
    if SESSION is None:
        SESSION = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())
        )
    return SESSION


def _fetch(url, referer="", timeout=20):
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": UA,
            "Accept": "*/*",
            "Referer": referer or ("%s://%s/" % (urlparse(url).scheme, urlparse(url).netloc)),
        },
    )
    with _session().open(req, timeout=timeout) as resp:
        return resp.read()


def _get_json(url, referer=""):
    raw = _fetch(url, referer)
    try:
        return json.loads(raw.decode("utf-8", "ignore"))
    except Exception:
        raise SniffError("接口返回的不是 JSON")


def _origin(url):
    p = urlparse(url)
    return "%s://%s" % (p.scheme, p.netloc)


def _decode_media_token(url):
    """有的站点把真实 CDN 地址 base64 塞进 token，解出来就能绕开代理鉴权。"""
    if "token=" not in url:
        return ""
    tok = url.split("token=")[-1].split("&")[0]
    head = tok.split(".")[0]
    head += "=" * (-len(head) % 4)
    for decoder in (base64.urlsafe_b64decode, base64.b64decode):
        try:
            data = json.loads(decoder(head).decode("utf-8", "ignore"))
        except Exception:
            continue
        inner = data.get("url")
        if isinstance(inner, str) and inner.startswith("http"):
            return inner
    return ""


def _pick_stream(payload):
    """从 resolve 响应里挑出可下载的地址，优先直连 CDN。"""
    if not isinstance(payload, dict):
        return ""
    for key in ("url", "fallback_url", "play_url"):
        val = payload.get(key)
        if isinstance(val, str) and val.startswith("http"):
            direct = _decode_media_token(val)
            return direct or val
    info = payload.get("info")
    if isinstance(info, dict):
        return _pick_stream(info)
    return ""


def episode_stream(origin, vod_id, sid, nid):
    """票据链：episode 签票 → resolve 换流地址。返回真实可下载地址。"""
    ep = _get_json(
        "%s/api.php/player/episode?vod_id=%s&sid=%s&nid=%s" % (origin, vod_id, sid, nid),
        origin + "/",
    )
    info = ep.get("info") if isinstance(ep, dict) else None
    if not isinstance(info, dict):
        return ""
    resolve_url = info.get("resolve_url") or ""
    if not resolve_url:
        return ""
    if not resolve_url.startswith("http"):
        resolve_url = origin + resolve_url
    try:
        res = _get_json(resolve_url, origin + "/")
    except SniffError:
        return ""
    return _pick_stream(res)


def probe(url):
    """探一个页面：返回标题、剧集列表、页面内直链、站点根地址。

    只解析剧集清单，不逐个取流——128 集的站不会在解析阶段打 128 次接口。
    """
    origin = _origin(url)
    vod_id = None
    m = VOD_ID_RE.search(urlparse(url).path or "")
    if m:
        vod_id = m.group(1)

    try:
        html = _fetch(url).decode("utf-8", "ignore")
    except Exception as exc:
        raise SniffError("打不开这个页面：%s" % exc)

    title = ""
    mt = re.search(r"<title>([^<]*)</title>", html)
    if mt:
        title = mt.group(1).strip()

    streams = [u for u in DIRECT_RE.findall(html) if ".m3u8" in u or ".mp4" in u]
    episodes = []

    if vod_id:
        try:
            body = _get_json(
                "%s/api.php/vod/get_detail?vod_id=%s" % (origin, vod_id), origin + "/"
            )
        except Exception:
            body = None
        info = body.get("info") if isinstance(body, dict) else None
        if isinstance(info, dict):
            title = info.get("vod_name") or title
            lines = info.get("vod_play_list") or []
            if lines:
                first = lines[0]
                sid = first.get("sid") or 1
                for item in first.get("urls") or []:
                    episodes.append(
                        {
                            "sid": sid,
                            "nid": item.get("nid"),
                            "name": item.get("name") or "",
                        }
                    )

    if not streams and not episodes:
        raise SniffError(
            "这个页面里没嗅探到视频流。可能是纯 DRM 加密，"
            "或播放地址由脚本动态生成、需要登录后才能拿到。"
        )

    return {
        "origin": origin,
        "vod_id": vod_id,
        "title": title,
        "streams": streams,
        "episodes": episodes,
    }