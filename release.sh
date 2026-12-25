#!/bin/bash
# 版本迭代助手：改版本号 → 提交 → 打平台标签。
# 用法：
#   ./release.sh 1.0.1                 两个平台都打标签
#   ./release.sh 1.0.1 android         只打 Android 标签
#   ./release.sh 1.0.1 macos           只打 macOS 标签
# 版本号只改 vdl/version.py 一处，页面与 APK 自动同步。
set -euo pipefail

cd "$(dirname "$0")"

VER="${1:-}"
PLATFORM="${2:-all}"

if [ -z "$VER" ]; then
    echo "用法: ./release.sh <版本号> [all|android|macos]" >&2
    echo "示例: ./release.sh 1.0.1" >&2
    exit 1
fi

if ! [[ "$VER" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
    echo "版本号格式错误，必须是 主.次.补丁，例如 1.0.1" >&2
    exit 1
fi

case "$PLATFORM" in
    all|android|macos) ;;
    *) echo "平台只能是 all / android / macos" >&2; exit 1 ;;
esac

VER_FILE="vdl/version.py"
OLD=$(grep -oE 'VERSION = "[0-9.]+"' "$VER_FILE" | grep -oE '[0-9.]+')
if [ "$OLD" = "$VER" ]; then
    echo "版本号已经是 ${VER}，无需修改" >&2
    exit 1
fi

echo "版本号：${OLD} -> ${VER}"
sed -i '' "s/VERSION = \"${OLD}\"/VERSION = \"${VER}\"/" "$VER_FILE"

git add "$VER_FILE"
git commit -q -m "发布 v${VER}"
echo "已提交：$(git log -1 --format='%h %s')"

if [ "$PLATFORM" = "all" ] || [ "$PLATFORM" = "android" ]; then
    CODE=$(echo "${VER}" | awk -F. '{printf "%d", $1*10000 + $2*100 + $3}')
    git tag -a "android-v${VER}" -m "多用视频下载 Android 版 v${VER} (versionCode ${CODE})"
    echo "已打标签 android-v${VER}"
fi

if [ "$PLATFORM" = "all" ] || [ "$PLATFORM" = "macos" ]; then
    git tag -a "macos-v${VER}" -m "多用视频下载 macOS 桌面版 v${VER}"
    echo "已打标签 macos-v${VER}"
fi

echo
echo "下一步："
echo "  Android: cd vdl-mobile && ./gradlew assembleDebug"
echo "  推送标签: git push origin --tags"