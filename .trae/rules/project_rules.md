# 项目规则

## 环境安装

- 本机是 macOS（Apple Silicon）。
- 需要安装任何功能插件、工具、依赖时，**优先使用 Homebrew**，不要用脚本直接往系统目录写文件、不要用 `sudo` 手动铺开安装、不要修改系统级配置。
- 能用 Homebrew 装的，一律走 Homebrew；Homebrew 没有的，优先选「装进项目目录」或「装进虚拟环境」的方案，避免污染系统环境。
- 不用 Homebrew 时，必须先把理由说清楚，得到确认后再做。
- 卸载 / 清理也要走 Homebrew（`brew uninstall`）或直接删项目内文件，不在系统里留残余。

## 语言

- 与用户交流用中文；代码注释也用中文。

## 移动端应用开发规范

- Android 应用必须遵守 Google 官方应用编程规范（Android 平台开发最佳实践、Google Play 政策、Material Design 规范）。
- iOS 应用必须遵守 Apple 官方应用编程规范（App Store 审核指南、Human Interface Guidelines）。
- 安全与稳定性是硬性要求，代码必须严谨：
  - 内存管理：避免内存泄漏（Activity/Fragment 生命周期、Context 引用、监听器与线程的释放），及时释放资源（WebView、文件句柄、网络连接、Cursor、Bitmap），大对象不长期持有。
  - 后台任务：遵守后台执行限制（Android 用 WorkManager / 前台服务，不得滥起后台服务；iOS 用 BGTaskScheduler），不得因后台任务导致系统卡顿或耗电异常。
  - 权限：遵循最小权限原则，敏感权限必须在使用时动态申请并解释用途，不得申请与功能无关的权限。
  - 存储：遵守分区存储规范（Android Scoped Storage / SAF），不得随意写入公共目录或破坏用户文件。
  - 网络：所有网络请求必须处理超时、失败与重试，禁止在主线程执行网络与耗时操作。
  - 进程与线程：不得滥用进程常驻，退出时确保清理子进程与线程，绝不留孤儿进程。
  - 代码质量：遵循官方推荐的架构与 API 用法，不使用已废弃（deprecated）接口，处理异常不得静默吞掉错误。
- 任何可能影响设备稳定性、耗电、隐私或用户数据的设计，必须先说明风险再实施。

## 跨平台技术选型

- 如果目标是「一套代码覆盖 Android、iOS、macOS、Windows」，并且需要在企业内网环境中长期维护，首选 Flutter。
- 如果团队已有 Java/Kotlin 或 Oracle 后端背景，并希望复用后端的数据模型和逻辑，首选 Kotlin Multiplatform + Compose Multiplatform。

## 版本管理

- 项目已纳入 Git 管理，每次「打包出可用 APK / 可运行的桌面版」才迭代版本号，且由用户决定是否迭代。
- 版本号唯一来源是 `vdl/version.py` 里的 `VERSION`，不要手改 Gradle 或 Manifest 里的版本。
  - Gradle 构建时自动读取该文件，推导 `versionName` 与 `versionCode`（1.0.0 → 10000）。
  - 页面标题、页面内版本号、桌面启动提示全部由它渲染。
- 每次迭代版本必须打平台标签，命名固定为 `android-vX.Y.Z` 与 `macos-vX.Y.Z`。
- 迭代流程统一走脚本，不要手工改版本再手工打标签：

  ```bash
  ./release.sh 1.0.1            # 两个平台都打标签
  ./release.sh 1.0.1 android    # 只打 Android
  ./release.sh 1.0.1 macos      # 只打 macOS
  ```

- 打标签前必须确认构建通过并已在真机 / 本机验证功能可用。