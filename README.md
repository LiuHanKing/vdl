# 多用视频下载（vdl）

一个基于 [yt-dlp](https://github.com/yt-dlp/yt-dlp) 的多平台视频下载工具，同时提供 **macOS 桌面版** 和 **Android 手机版** 两套入口，界面是同一套本地 Web 页面。

粘贴一条链接（或整段分享文案），程序会自动提取链接、识别站点、列出可选画质，然后按你选的档位下载；遇到分 P、合集、播放列表时可以批量勾选或按范围下载。

> 本项目只做「自己有权保存的内容」的下载工具，请遵守各平台服务条款与当地版权法规，不要用于二次传播或商业分发。

## 它解决什么问题

- 各个平台的分享链接格式五花八门，还带着一堆追踪参数 → 自动清洗，只留有效部分
- 网页端下载要来回找工具、装插件、手动合并音视频 → 一个页面里解析 + 选画质 + 下载 + 合并
- 下载到一半断了要重来 → 任务写入 `tasks.json`，重启后可「继续下载」
- 报错信息全是英文堆栈 → 翻译成人话，并给出下一步该怎么做

## 主要功能

| 功能 | 说明 |
| --- | --- |
| 分享文案解析 | 直接粘贴「标题 + 链接 + 一堆文字」，自动提取真正的 URL；只给 BV 号也能还原成 B 站链接 |
| 链接清洗 | 去掉 `share_source`、`spm_id_from`、`vd_source` 等追踪参数 |
| 画质预设 | 最高画质 / 1080p / 720p / 480p / 360p / 最低画质 / 仅音频，下载前可估算各档位体积 |
| 合集与批量 | B 站分 P、番剧、收藏夹，以及通用播放列表；支持全选、反选、`1-10,15,20-30` 范围选择 |
| 断点续传 | 任务记录持久化，程序重启后未完成的任务可以继续下载 |
| Cookie 复用 | 可从 Chrome / Safari / Edge / Firefox 直接读取已登录的 Cookie，应对登录/会员限制内容 |
| 反爬增强 | 基于 yt-dlp 的客户端指纹伪装（impersonate），降低被判定为机器人的概率 |
| 代理支持 | 页面里填 `http://127.0.0.1:7890` 这类地址即可，境外站点基本都需要 |
| 环境自愈 | 首次运行自动建虚拟环境、自动下载官方独立内核 yt-dlp 与 ffmpeg/ffprobe，整个目录可随意搬动 |
| 错误翻译 | 把 `cookies`、`getaddrinfo`、`403`、`SSL` 等典型报错映射成中文提示与处理建议 |
| 退出清理 | Ctrl+C、关终端、被 kill 都会收尾子进程，不留孤儿进程 |

## 支持的平台

页面里点「支持平台详情」可以看到完整清单和每一条的限制说明，大致分两类：

**国内平台**：哔哩哔哩（分 P / 合集 / 番剧 / 课程）、抖音（主页作品 / 合集）、小红书、微博、AcFun、西瓜视频，以及腾讯视频、爱奇艺、优酷、搜狐视频、芒果 TV 等（后几家多为部分支持，会员内容需登录 Cookie）。

**全球平台**：YouTube（播放列表 / 频道）、TikTok、X（Twitter）、Instagram、Facebook、Vimeo、Dailymotion、Twitch、Reddit、SoundCloud、Pinterest 等。

> 实际能力取决于 yt-dlp 上游的解析支持；站点改版后可能需要更新内核。
>
> 另外有一套「嗅探式取流」兜底：对 yt-dlp 认不出的套壳影视站，按苹果 CMS 接口、票据链（episode → resolve）、页面内嵌 m3u8/mp4 等通用特征去试，不针对具体域名写死。

## 两套入口

### macOS 桌面版

双击 `vdl/start.command`（或在终端里跑 `python3 vdl/app.py`），程序会：

1. 检查并修复 `.venv` 虚拟环境，必要时安装 `yt-dlp`
2. 首次运行时把官方独立内核 `yt-dlp`、`ffmpeg`、`ffprobe` 下载到 `vdl/bin/`
3. 在 `127.0.0.1` 的 `8765~8799` 之间挑一个空闲端口起本地服务
4. 自动打开浏览器进入页面

下载产物默认在 `vdl/downloads/`，也可以在页面里「更改目录」。

### Android 手机版

`vdl-mobile/` 是一个 Kotlin + [Chaquopy](https://chaquo.com/chaquopy/) 工程：把 `vdl/` 这套 Python 代码打进 APK，在进程内启动同一个本地 HTTP 服务，Kotlin 侧用 WebView 加载 `http://127.0.0.1:<port>/?t=<token>`。

几个和桌面版不同的点：

- 手机上没有可执行的 Python 解释器，所以改为**进程内**调用 yt-dlp（复用其 `parse_options()`，命令行参数与桌面版完全一致）
- 强制要求访问令牌（`?t=<token>`），避免同机其他 App 直接调用本地接口
- 明文 HTTP 只对 `127.0.0.1` / `localhost` 放开，其余域名保持仅 HTTPS
- 只打 `arm64-v8a`，`minSdk 24`

```bash
cd vdl-mobile
./gradlew assembleDebug      # 产物在 app/build/outputs/apk/debug/
```

构建需要本机有 `python3.12`（`build.gradle.kts` 里指向 `/opt/homebrew/bin/python3.12`）。

## 目录结构

```
vdl/                      桌面版 + 手机版共用的 Python 核心
├── app.py                桌面入口：环境准备 → 恢复任务 → 起服务 → 开浏览器
├── server.py             本地 HTTP 服务与 JSON 接口
├── ui.py                 单文件前端页面（HTML/CSS/JS 内嵌）
├── config.py             路径、画质预设、平台清单、报错翻译规则
├── links.py              分享文案取链接、去追踪参数、合集识别
├── formats.py            格式整理与各画质体积估算
├── download.py           下载任务：yt-dlp 子进程 + 进度解析 + 任务持久化
├── sniff.py              套壳影视站的嗅探兜底
├── inproc.py             Android 进程内调用 yt-dlp
├── runtime.py            环境自检、yt-dlp / ffmpeg 下载与进程管理
└── version.py            版本号唯一来源（APP_NAME / VERSION）

vdl-mobile/               Android 工程（Kotlin + Chaquopy + WebView）
```

## 版本管理

版本号只有一个来源：`vdl/version.py` 里的 `VERSION`。Gradle 构建时读取它推导 `versionName` 与 `versionCode`（`1.0.0 → 10000`），页面标题和桌面启动提示也由它渲染。

迭代版本的顺序是：改 `VERSION` → 提交 → 打平台标签 → 推送。标签固定为 `android-vX.Y.Z` 与 `macos-vX.Y.Z`，用 annotated tag：

```bash
# 1. 只改 vdl/version.py 里的 VERSION，然后提交
git add vdl/version.py && git commit -m "发布 v1.0.1"

# 2. 打标签（versionCode = 主*10000 + 次*100 + 补丁）
git tag -a android-v1.0.1 -m "多用视频下载 Android 版 v1.0.1"
git tag -a macos-v1.0.1 -m "多用视频下载 macOS 桌面版 v1.0.1"

# 3. 推送分支与标签
git push origin master --tags
```

标签被移动过（重打）时，推送需加 `--force`，否则远端会拒绝 `already exists`。

## 不入库的东西

仓库里只放源码与源资源，编译产物与运行数据一律排除：

- **编译产物目录**：`build/`、`out/`、`bin/`、`obj/`、`dist/`、`.gradle/`、`.kotlin/`、`.cxx/`、`captures/`
- **编译产物文件**：`*.class`、`*.dex`、`*.apk`、`*.aab`、`*.aar`、`*.o`、`*.so`、`*.dylib`、`*.jar`
- **Python 运行环境**：`.venv/`、`__pycache__/`、`*.pyc`
- **本项目运行数据**：`vdl/downloads/`、`vdl/bin/`（自动下载的 yt-dlp 与 ffmpeg）、`vdl/tasks.json`、`vdl/settings.json`、`vdl/*.log`
- **本机配置与密钥**：`local.properties`、`*.jks`、`*.keystore`
- **编辑器与系统**：`.idea/`、`.vscode/`、`.DS_Store`

有两个二进制是例外，**必须随仓库分发**，否则 clone 后无法构建出完整功能：

| 文件 | 大小 | 为什么必须在库里 |
| --- | --- | --- |
| `vdl-mobile/gradle/wrapper/gradle-wrapper.jar` | 52 KB | `./gradlew` 的引导程序，缺了无法启动 Gradle |
| `vdl-mobile/app/src/main/jniLibs/arm64-v8a/libffmpeg.so` | 6.9 MB | 无法自动再生，缺了打出的 APK 不能合并音视频流（高清画质失效） |

## 免责声明

本项目仅为个人学习与自用备份工具，不提供任何内容源，也不绕过付费墙。请仅下载你有权保存的内容，并自行承担使用带来的合规责任。