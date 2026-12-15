@echo off
rem ── maple-macro GUI 双击启动器（Windows）──────────────
rem 用法：双击本文件，或放进 maple-macro\ 后双击。
rem 前提：已装 Python 3.9+ 且 pip install -r requirements.txt

rem 切到本脚本所在目录的上一级（maple-macro 项目根）
cd /d "%~dp0.."

rem 源码方式启动 GUI（优先 python，回退 py）
where python >nul 2>nul
if %errorlevel%==0 (
  python -m src.main gui
  goto :end
)
where py >nul 2>nul
if %errorlevel%==0 (
  py -m src.main gui
  goto :end
)

echo [start_gui] 未找到 Python。两种解决办法：
echo   1) 安装 Python: https://www.python.org/downloads/ （勾选 Add to PATH）
echo   2) 不装 Python：让有环境的机器跑 scripts\build_exe.sh，
echo      拿 dist\maple-macro-gui.exe 放任意文件夹双击即用。
echo.
pause

:end
