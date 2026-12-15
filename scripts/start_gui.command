#!/bin/bash
# ── maple-macro GUI 启动器（macOS/Linux）───────────────
# 用法：双击本文件（Finder 里需先 chmod +x），或终端 ./scripts/start_gui.command
cd "$(dirname "$0")/.."

if command -v python3 >/dev/null 2>&1; then
    python3 -m src.main gui
elif command -v python >/dev/null 2>&1; then
    python -m src.main gui
else
    echo "[start_gui] 未找到 Python3。请先安装（brew install python3 或 python.org），"
    echo "再执行: pip3 install -r requirements.txt"
    read -r -p "按回车关闭…" _
fi
