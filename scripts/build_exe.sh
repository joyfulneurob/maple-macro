#!/bin/bash
# build_exe.sh — 一键打包 Windows 免安装 exe（PyInstaller）
# 产物: dist/maple-macro.exe（CLI）+ dist/maple-macro-gui.exe（双击版）
set -e
cd "$(dirname "$0")/.."

pip install pyinstaller -q

# ① CLI 版（命令行三模式）
pyinstaller --noconfirm --clean --onefile \
  --name maple-macro \
  --add-data "config:config" \
  --add-data "macros:macros" \
  --add-data "hardware:hardware" \
  --hidden-import pyserial \
  --collect-submodules cv2 \
  src/main.py

# ② GUI 版（双击即用：无控制台窗口，tkinter 界面）
pyinstaller --noconfirm --clean --onefile \
  --name maple-macro-gui \
  --windowed \
  --add-data "config:config" \
  --add-data "macros:macros" \
  --add-data "hardware:hardware" \
  --hidden-import pyserial \
  --collect-submodules cv2 \
  src/gui.py

echo ""
echo "✅ 产物:"
echo "   dist/maple-macro.exe     CLI 版（combat/route/macro 模式）"
echo "   dist/maple-macro-gui.exe GUI 版（双击打开控制台界面）"
echo "   （templates/ 用户自截，不随包分发；exe 同目录放 config/ 可覆盖内嵌默认）"
