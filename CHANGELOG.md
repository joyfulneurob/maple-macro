# Changelog

## v1.2.1 (2026-12-10)
- 本地直接安装支持（不用 GitHub 也能装）：
  - `src/gui.py` `_resource_root()` 三态资源查找（冻结 exe 同目录优先 → PyInstaller 内嵌 → 源码 cwd），exe 旁放 config/macros/templates 即覆盖内嵌
  - `scripts/start_gui.bat`（Windows 双击启动，python/py 回退 + 无 Python 提示）
  - `scripts/start_gui.command`（macOS/Linux 双击启动）
  - 无 _tkinter 时给出 brew/apt 安装指引降级提示（Homebrew Python 常见）
- 文档：USAGE §2.4 本地安装三形态（文件夹/免装 exe/离线 pip download）+ 5 条常见问题表；GUIDE §1.2 三形态表；README §3 快速开始加本地安装三行注
- `.gitignore` 排除离线依赖包目录 pkgs/

## v1.2.0 (2026-12-10)
- 图形界面 `src/gui.py`：tkinter 控制台（模式单选/宏文件下拉/启动/暂停/停止/退出/实时日志），EngineController 子线程引擎 + queue 日志泵
- 入口接线：`python -m src.main gui`；`build_exe.sh` 产出双 exe（CLI 版 + GUI 双击版 `maple-macro-gui.exe --windowed`）
- 修键名别名 bug：`VK_ALIAS` 增加 `page_down/page_up/pgdn/caps_lock` 等下划线别名，`vk_of/scancode_of/hid.keycode` 三处共用规范化（GUI 冒烟跑出的真 bug：配置喝药键 `page_down` 曾抛 KeyError）
- `MacroRunner` 补 `pause/resume`，宏循环消费暂停标志
- 测试 75 → 99 项（+24：GUI 控制层 22 + 别名 5 去重）
- 文档：USAGE §4.0 GUI 点击手册、GUIDE/README 同步，徽章 99/99

## v1.1.0 (2026-12-10)
- 纯软件输入后端 hid_software.py：SendInput 扫描码/VK + PostMessage + Interception
- win32_target.py 窗口自动定位，config auto_locate
- 默认 backend.type 改为 sendinput_sc：零硬件运行
- 测试 50 → 75 项（+25 软件后端）
- docs/SOFTWARE_INPUT.md / USAGE.md / OPEN_SOURCE.md

## v1.0.0
- MVP：CH9329/VirtualHID 双后端、视觉战斗、导航、宏引擎、随机化
- 50 项测试，MIT 开源

