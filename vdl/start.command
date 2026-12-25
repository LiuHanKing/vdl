#!/bin/bash
cd "$(dirname "$0")" || exit 1

PY=".venv/bin/python"

if [ -x "$PY" ] && "$PY" -c "import sys" >/dev/null 2>&1; then
  exec "$PY" app.py
fi

echo "正在准备运行环境（首次或目录移动后需要，请稍候）…"
if ! python3 -m venv --clear .venv; then
  echo "创建虚拟环境失败，请先安装 Python3（xcode-select --install）"
  exit 1
fi
"$PY" -m pip install -U pip -q
if ! "$PY" -m pip install -U yt-dlp; then
  echo "最新版 yt-dlp 不兼容，改装兼容版本…"
  "$PY" -m pip install -U yt-dlp==2025.10.14 || { echo "安装 yt-dlp 失败"; exit 1; }
fi

exec "$PY" app.py