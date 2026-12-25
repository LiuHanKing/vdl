"""集中配置：路径、画质预设、平台清单、错误翻译规则。

所有其它模块都从这里取常量，避免同一份平台表 / 错误规则在多处重复。
"""
import json
import os
from pathlib import Path
from urllib.parse import urlparse

BASE_DIR = Path(__file__).resolve().parent


def _data_dir():
    """可写数据目录。桌面版就是项目目录；手机版由外层指定为 App 私有目录。"""
    env = (os.environ.get("VDL_DATA_DIR") or "").strip()
    if env:
        return Path(env).expanduser()
    return BASE_DIR


DATA_DIR = _data_dir()
DOWNLOAD_DIR = DATA_DIR / "downloads"
BIN_DIR = DATA_DIR / "bin"
VENV_DIR = BASE_DIR / ".venv"
SETTINGS_FILE = DATA_DIR / "settings.json"
TASKS_FILE = DATA_DIR / "tasks.json"

DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)
BIN_DIR.mkdir(parents=True, exist_ok=True)


def load_settings():
    try:
        return json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def save_settings(data):
    try:
        SETTINGS_FILE.write_text(
            json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    except Exception:
        pass


def get_download_dir():
    """用户自选的下载目录；没设置或不可写时退回项目内的 downloads。"""
    raw = (load_settings().get("download_dir") or "").strip()
    if raw:
        p = Path(raw).expanduser()
        try:
            p.mkdir(parents=True, exist_ok=True)
            if os.access(str(p), os.W_OK):
                return p
        except Exception:
            pass
    return DOWNLOAD_DIR


def set_download_dir(path):
    """记住用户选择的目录，返回最终生效的路径。"""
    p = Path(str(path)).expanduser()
    p.mkdir(parents=True, exist_ok=True)
    if not os.access(str(p), os.W_OK):
        raise PermissionError("这个目录没有写入权限")
    data = load_settings()
    data["download_dir"] = str(p)
    save_settings(data)
    return p


PRESETS = [
    {"key": "best", "label": "最高画质（推荐）", "fmt": "bv*+ba/b"},
    {"key": "1080", "label": "1080p 及以下", "fmt": "bv*[height<=1080]+ba/bv*+ba/b"},
    {"key": "720", "label": "720p 及以下", "fmt": "bv*[height<=720]+ba/bv*+ba/b"},
    {"key": "480", "label": "480p 及以下", "fmt": "bv*[height<=480]+ba/bv*+ba/b"},
    {"key": "360", "label": "360p 及以下", "fmt": "bv*[height<=360]+ba/bv*+ba/b"},
    {"key": "worst", "label": "最低画质", "fmt": "wv*+wa/wv*+ba/bv*+ba/b"},
    {"key": "audio", "label": "仅音频", "fmt": "ba/b"},
]
PRESET_MAP = {p["key"]: p for p in PRESETS}

DOMESTIC_SITES = [
    {
        "name": "哔哩哔哩",
        "hosts": ["bilibili.com", "b23.tv", "bili2233.cn"],
        "level": "full",
        "collect": "分P合集 + 收藏夹 + 番剧 + 课程",
        "note": "",
    },
    {
        "name": "抖音",
        "hosts": ["douyin.com", "iesdouyin.com"],
        "level": "full",
        "collect": "主页作品 + 合集",
        "note": "部分视频需要登录 Cookie",
    },
    {
        "name": "小红书",
        "hosts": ["xiaohongshu.com", "xhslink.com"],
        "level": "full",
        "collect": "单篇笔记（合集视发布形式而定）",
        "note": "建议从浏览器读取 Cookie",
    },
    {
        "name": "微博",
        "hosts": ["weibo.com", "weibo.cn", "t.cn"],
        "level": "full",
        "collect": "视频 + 用户主页批量",
        "note": "",
    },
    {
        "name": "AcFun",
        "hosts": ["acfun.cn"],
        "level": "full",
        "collect": "番剧 + 单个视频",
        "note": "",
    },
    {
        "name": "西瓜视频",
        "hosts": ["ixigua.com"],
        "level": "full",
        "collect": "单个视频",
        "note": "",
    },
    {
        "name": "腾讯视频",
        "hosts": ["v.qq.com"],
        "level": "part",
        "collect": "剧集列表",
        "note": "会员内容需登录 Cookie",
    },
    {
        "name": "爱奇艺",
        "hosts": ["iqiyi.com"],
        "level": "part",
        "collect": "单个视频",
        "note": "多数内容有版权限制",
    },
    {
        "name": "优酷",
        "hosts": ["youku.com"],
        "level": "part",
        "collect": "剧集列表",
        "note": "会员内容需登录 Cookie",
    },
    {
        "name": "搜狐视频",
        "hosts": ["sohu.com", "tv.sohu.com"],
        "level": "part",
        "collect": "单个视频",
        "note": "",
    },
    {
        "name": "芒果TV",
        "hosts": ["mgtv.com"],
        "level": "part",
        "collect": "单个视频 / 剧集",
        "note": "会员内容需登录 Cookie",
    },
]

GLOBAL_SITES = [
    {
        "name": "YouTube",
        "hosts": ["youtube.com", "youtu.be", "youtube-nocookie.com"],
        "level": "full",
        "collect": "播放列表 + 频道",
        "note": "需要代理；年龄限制视频需 Cookie",
    },
    {
        "name": "TikTok",
        "hosts": ["tiktok.com", "vt.tiktok.com"],
        "level": "full",
        "collect": "主页作品 + 合集",
        "note": "需要代理；部分视频需 Cookie",
    },
    {
        "name": "X（Twitter）",
        "hosts": ["x.com", "twitter.com"],
        "level": "full",
        "collect": "单条推文视频",
        "note": "需要代理",
    },
    {
        "name": "Instagram",
        "hosts": ["instagram.com", "instagr.am"],
        "level": "part",
        "collect": "单条帖子 / Reels",
        "note": "需要代理；多数内容需登录 Cookie",
    },
    {
        "name": "Facebook",
        "hosts": ["facebook.com", "fb.watch", "fb.com"],
        "level": "part",
        "collect": "单条视频",
        "note": "需要代理；多数内容需登录 Cookie",
    },
    {
        "name": "Vimeo",
        "hosts": ["vimeo.com"],
        "level": "full",
        "collect": "单视频 + 合集",
        "note": "需要代理",
    },
    {
        "name": "Dailymotion",
        "hosts": ["dailymotion.com", "dai.ly"],
        "level": "full",
        "collect": "单视频 + 播放列表",
        "note": "需要代理",
    },
    {
        "name": "Twitch",
        "hosts": ["twitch.tv"],
        "level": "part",
        "collect": "历史直播回放",
        "note": "需要代理；订阅专属内容需 Cookie",
    },
    {
        "name": "Reddit",
        "hosts": ["reddit.com", "v.redd.it", "redd.it"],
        "level": "full",
        "collect": "单条帖子视频",
        "note": "需要代理",
    },
    {
        "name": "SoundCloud",
        "hosts": ["soundcloud.com"],
        "level": "full",
        "collect": "单曲 + 播放列表",
        "note": "需要代理；纯音频站点",
    },
    {
        "name": "Pinterest",
        "hosts": ["pinterest.com", "pin.it"],
        "level": "part",
        "collect": "单条 Pin",
        "note": "需要代理；部分内容需登录",
    },
    {
        "name": "LinkedIn",
        "hosts": ["linkedin.com"],
        "level": "part",
        "collect": "单条动态视频",
        "note": "需要代理；多数内容需登录",
    },
    {
        "name": "VK",
        "hosts": ["vk.com", "vkvideo.ru"],
        "level": "full",
        "collect": "单视频 + 播放列表",
        "note": "需要代理",
    },
    {
        "name": "Rumble",
        "hosts": ["rumble.com"],
        "level": "full",
        "collect": "单视频",
        "note": "需要代理",
    },
    {
        "name": "Odysee",
        "hosts": ["odysee.com", "lbry.tv"],
        "level": "full",
        "collect": "单视频",
        "note": "需要代理",
    },
    {
        "name": "Telegram",
        "hosts": ["t.me", "telegram.me"],
        "level": "part",
        "collect": "单条频道视频",
        "note": "需要代理；私有频道需 Cookie",
    },
]

for _s in DOMESTIC_SITES:
    _s["region"] = "cn"
for _s in GLOBAL_SITES:
    _s["region"] = "global"

SITES = DOMESTIC_SITES + GLOBAL_SITES


def site_of(url):
    """根据域名判断是哪个平台，用于界面提示和解析方式选择。"""
    host = (urlparse(url or "").netloc or "").lower()
    for s in SITES:
        for h in s["hosts"]:
            if host == h or host.endswith("." + h):
                return s
    return None


ERR_RULES = [
    (
        "drm",
        ["drm", "widevine", "fairplay", "protected by drm", "encrypted media"],
        "受 DRM 版权保护",
        "这个片源是加密的，密钥由平台服务器下发，没有正版授权无法解密。",
        "这是版权保护机制，程序无法绕过。建议用平台 App 的官方离线缓存功能。",
    ),
    (
        "login",
        [
            "registered users", "login", "log in", "sign in", "authentication",
            "cookies", "account", "需要登录", "登录后", "会员",
        ],
        "需要登录才能访问",
        "这个内容要求登录态，匿名访问拿不到播放地址。",
        "在界面上选「从浏览器读取 Cookie」，用你自己已登录的浏览器再解析。",
    ),
    (
        "blocked",
        [
            "your ip address is blocked", "ip address is blocked",
            "blocked from accessing", "captcha", "sign in to confirm",
            "confirm you're not a bot", "confirm you are not a bot",
        ],
        "被站点风控拦截",
        "当前网络出口 IP 被平台判定为异常，常见于机房 IP 或代理节点被拉黑。",
        "先确认「反爬增强」已开启；仍失败就换一个代理节点，或读取已登录浏览器的 Cookie 再试。",
    ),
    (
        "region",
        ["not available in your country", "not available in your region", "geo", "地域", "地区限制"],
        "有地区限制",
        "该内容在当前网络所在地区不可用。",
        "需要对应地区的网络出口（代理），在代理框里填上再试。",
    ),
    (
        "network",
        [
            "unable to download webpage", "timed out", "timeout", "connection",
            "getaddrinfo", "ssl", "certificate", "proxy", "network is unreachable",
            "failed to resolve", "read timed out",
        ],
        "网络连接失败",
        "连不上目标站点，常见于需要代理的境外网站或本地网络不稳。",
        "境外站点请在代理框填 http://127.0.0.1:7890 这类地址。",
    ),
    (
        "ffmpeg",
        ["ffmpeg not found", "ffprobe not found", "you have requested merging"],
        "缺少 ffmpeg",
        "高清视频的画面和声音是分开的，合并需要 ffmpeg。",
        "点界面上的「安装 ffmpeg」，或重启程序会自动下载。",
    ),
    (
        "unavailable",
        [
            "private video", "this video is unavailable", "video unavailable",
            "has been removed", "does not exist", "http error 404", "deleted",
            "已删除", "不存在",
        ],
        "内容不存在或不可见",
        "视频可能已被删除、设为私密，或者链接本身失效。",
        "确认链接能在浏览器里正常打开，私密内容需要登录且有权限的账号。",
    ),
    (
        "unsupported",
        ["unsupported url", "no suitable extractor", "no video formats found"],
        "暂不支持该链接",
        "内核里没有匹配这个网址的解析器，或者页面里找不到视频流。",
        "换个平台的链接试试；如果是新平台，需要单独适配。",
    ),
    (
        "format",
        ["requested format is not available", "no video formats"],
        "所选画质不可用",
        "这个视频没有你选的清晰度档位。",
        "换成「最高画质（推荐）」，程序会自动挑可用的最好格式。",
    ),
]


def explain_error(text, site=None):
    """把 yt-dlp 的原始报错翻译成能看懂的原因和处理建议。"""
    low = (text or "").lower()
    for kind, keys, title, detail, action in ERR_RULES:
        if any(k in low for k in keys):
            prefix = (site["name"] + "：") if site else ""
            return {
                "kind": kind,
                "title": prefix + title,
                "detail": detail,
                "action": action,
            }
    return {
        "kind": "unknown",
        "title": "解析失败",
        "detail": "内核返回了未归类的错误。",
        "action": "可展开原始信息查看，或换链接重试。",
    }