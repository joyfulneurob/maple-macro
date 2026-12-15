# maple-macro

> 冒险岛怀旧服挂机机器人 · 免费开源
> **纯软件方案（默认零硬件）**：SendInput 扫描码输入 + 屏幕图色识别 + 行为随机化。不读内存、不注入、不 Hook。**用户不需要再买宏鼠标/宏键盘。**

[![tests](https://img.shields.io/badge/tests-98%2F98-brightgreen)]()
[![license](https://img.shields.io/badge/license-MIT-blue)]()
[![Telegram](https://img.shields.io/badge/Telegram-%E4%BA%A4%E6%B5%81%E7%BE%A4-26A5E4?style=flat-square&logo=telegram&logoColor=white)](https://t.me/jiaoliuqunsbl)

**文档导航**：项目说明书（怎么用/功能/开源）[docs/GUIDE.md](docs/GUIDE.md) ｜ 使用手册 [docs/USAGE.md](docs/USAGE.md) ｜ 输入通道 [docs/SOFTWARE_INPUT.md](docs/SOFTWARE_INPUT.md) ｜ 架构 [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) ｜ 硬件进阶 [hardware/WIRING.md](hardware/WIRING.md) ｜ 开源发布 [docs/OPEN_SOURCE.md](docs/OPEN_SOURCE.md)

## 1. 它是什么

一行配置切换的挂机机器人，**默认纯软件输入（不买任何硬件）**，可选硬件 HID 进阶：

| 能力 | 说明 |
|---|---|
| 图形界面 GUI | tkinter 可点击控制台：模式单选/启动/暂停/停止/实时日志（`python -m src.main gui`，双击 exe 版） |
| 纯软件输入 | SendInput 扫描码模式默认；VK/PostMessage/Interception 一行切换 |
| 原地战斗 | 视觉状态机：SEARCH→APPROACH→ATTACK→RETREAT→LOOT |
| 路线巡航 | 航点驱动 + 遇怪中断 + 卡死自救（防固定线路特征） |
| 图色喝药 | HP/MP 血条像素比例 < 阈值自动按键 |
| 纯宏模式 | 无视觉的按键序列回放（宏鼠标平替） |
| 行为随机化 | 按键时长/间隔随机 + 随机 AFK + 贝塞尔鼠标轨迹 |
| 卡死检测 | 帧差运动占比判定，触发自动跳+转向 |
| 窗口自动定位 | FindWindow 抓游戏客户区，免手工量坐标 |

## 2. 为什么这样设计

怀旧服 GPK 反外挂（内核 ObCallback）堵死用户态内存读写 → 读内存/注入路线全废。
可行面：截图（BitBlt/mss，GPK 不防屏幕读取）+ 输入。

输入通道四档（详见 docs/SOFTWARE_INPUT.md）：

1. **纯软件**（默认，零采购）：SendInput 扫描码 —— DirectInput 游戏可收，本项目默认
2. **驱动级**（零硬件，装驱动）：Interception —— 效果等价真键盘
3. **硬件 HID**（可选进阶）：CH9329 —— 检测面最小，需 ¥10–40
4. **后台模式**：PostMessage —— 窗口可遮挡，多数游戏不收

宏鼠标/宏键盘（¥99–199）能做的循环按键，本项目用通道 1 免费覆盖，且多出宏鼠标没有的：行为随机化、图色喝药、卡死自救、路线巡航。

## 3. 快速开始（纯软件，今天就能跑）

```bash
git clone https://github.com/joyfulneurob/maple-macro.git
cd maple-macro
pip install -r requirements.txt

# 本地直接安装（不用 GitHub）三形态：
#   A 拿到项目文件夹 → 双击 scripts/start_gui.bat（或 mac 的 start_gui.command）
#   B 拿到 maple-macro-gui.exe → 任意文件夹双击即用（exe 旁放 config/macros/templates 覆盖内嵌）
#   C 离线 → 有网机器 pip download -r requirements.txt -d pkgs/ 拷过去 --no-index 装
#   详见 docs/USAGE.md §2.4

# ① 回归自测（98 项全绿，无硬件无游戏）
python tests/run_tests.py

# ⓪ GUI 图形界面（可点击控制台：模式/启动/暂停/停止/日志）
python -m src.main gui

# ② 纯宏模式（先跑通输入链路；记事本里应看到自动打字）
python -m src.main macro --macro macros/example.yaml

# ③ 原地战斗模式（需截怪物模板 + 开组队红条）
python -m src.main combat

# ④ 路线模式（先用录制器生成路线）
python tools/route_recorder.py 火焰之地_巡环
python -m src.main route
```

游戏侧设置（必须）：**窗口化 + 最小窗口 + 左上角开小地图 + P 开组队**（角色定位靠头顶红条）。

配置只需改 `config/config_default.yaml`（复制为 `config_custom.yaml`）：

```yaml
backend:
  type: sendinput_sc      # 纯软件默认。游戏没反应时的降级链见 docs/SOFTWARE_INPUT.md
game:
  auto_locate: true       # Windows 自动找游戏窗口；失败退回 window 手工值
  window: [100, 50, 1024, 768]
combat:
  monster_tpl: templates/monster/蓝蜗牛.png   # tools/capture_template.py 截
```

## 4. 硬件进阶（可选，不是必需）

纯软件跑通后，若要压缩检测面再上硬件；接口同构，`type` 改一行，上层零改动：

| 方案 | 成本 | 说明 |
|---|---|---|
| 不买（默认） | ¥0 | sendinput_sc，本 README §3 直接跑 |
| CH9329 成品模块 | ¥10–40 | 淘宝搜「CH9329 键鼠模块」，即插即用 |
| Interception 驱动 | ¥0 | 装内核驱动，效果等价真键盘（docs §4） |
| 树莓派 Pico | ¥15–25 | USB Gadget HID，免串口 |
| KMBox Net | ¥100–300 | 网络版带 API，工作室多开友好 |

## 5. 操作

| 键 | 功能 |
|---|---|
| F1 | 暂停/继续 |
| F2 | 截图存 screenshot/ |
| F12 | 退出（自动释放全部按键） |
| Ctrl+C | 退出（同上） |

## 6. 目录结构

```
maple-macro/
├── src/
│   ├── hid.py                  # 统一输入后端：CH9329 串口协议 + VirtualHID 回环
│   ├── humanizer.py            # 行为随机化：press/gap/AFK/贝塞尔/摇摆
│   ├── vision.py               # 截图/模板匹配/血条比例/卡死检测/角色追踪
│   ├── input_ctrl.py           # 随机化输入门面（所有游戏动作必经层）
│   ├── combat.py               # 战斗状态机（水平距离管理）
│   ├── navigation.py           # 航点导航 + 遇怪中断 + 卡死自救
│   ├── macro_engine_compat.py  # 纯宏回放（宏鼠标平替）
│   ├── hid_software.py         # 纯软件输入后端：SendInput扫描码/VK + PostMessage + Interception
│   ├── win32_target.py         # FindWindow 自动定位游戏客户区
│   ├── gui.py                  # tkinter 图形界面（EngineController 子线程控制 + queue 日志）
│   └── main.py                 # CLI 入口（combat/route/macro/gui）
├── tools/
│   ├── route_recorder.py       # 路线录制（F9传送门 F10等待 F11攻击点）
│   └── capture_template.py     # 模板截取（框选怪物/名字）
├── tests/
│   ├── make_fixture.py         # 合成游戏帧（无游戏全链路自测）
│   └── run_tests.py            # 98 项测试（软件后端 25 + GUI 控制层 22）
├── config/config_default.yaml  # 默认配置（backend.type 默认 sendinput_sc）
├── macros/example.yaml         # 宏示例（弩弓循环+喝药条件）
├── hardware/WIRING.md          # 硬件进阶：采购/接线/部署三档/排障（可选）
├── scripts/build_exe.sh        # PyInstaller 打包（CLI + GUI 双 exe）
├── scripts/start_gui.bat       # Windows 双击启动 GUI（本地直接安装形态 A）
├── scripts/start_gui.command   # macOS/Linux 双击启动 GUI
├── docs/ARCHITECTURE.md        # 架构文档
├── docs/USAGE.md               # 使用手册：功能清单/安装/三模式/配置逐条/排障/FAQ
├── docs/SOFTWARE_INPUT.md      # 纯软件输入：四通道对比/降级链/Interception安装
├── docs/OPEN_SOURCE.md         # 开源发布指南：物料/建仓/Release/合规
├── CONTRIBUTING.md             # 贡献规范
├── CHANGELOG.md                # 版本记录
└── .gitignore                  # 忽略 screenshot/用户配置/打包产物
```

## 7. 防检测内置（全部强制过随机化层）

- 按键保持 40–110ms 随机（三档 profile）
- 步骤间隔随机，禁止固定 gap
- 每 4–15 分钟注入随机 AFK 2–16 秒
- 鼠标走三阶贝塞尔轨迹（带随机控制点）
- 拾取时左右小晃动
- 无怪时不挂固定点：小走位换点
- 路线遇怪中断（非盲时间轴回放）
- 每日运行上限（safety.max_hours，默认 6h）

**运行纪律（社区实测结论，软件层防不了这些）：**
- 每天挂 ≤ 4–6 小时；避开人多的图（视频举报是第二杀手）
- 模板阈值 ≥ 0.80，误识别宁停勿乱按

## 8. 测试

```bash
python tests/run_tests.py
# 98 项覆盖：协议帧/HID状态机/随机化/模板匹配/血条/角色追踪/
#           卡死检测/战斗状态机/导航/宏引擎/集成链路/
#           纯软件后端（VK/SC 表 45 键真值、SendInput 帧编码、
#           工厂选型、PostMessage lparam、mock-user32 跑宏）/
#           GUI 控制层（EngineController 启动/暂停/继续/停止/
#           重启/防重入/键名别名回归）
```

无硬件、无游戏、**非 Windows 平台**也能全链路自测——`tests/make_fixture.py` 生成合成游戏帧，`VirtualHID` 记录输入事件断言；软件后端用 FakeUser32 桩替换 `SendInput`，验证事件编码与接口同构。

## 9. 已知边界

| 项 | 现状 |
|---|---|
| 跨平台打怪 | 未做（combat 只管水平距离；跨层交给路线的 portal/rope 动作） |
| 自动解符文 | 未做 |
| 自动换频道 | 未做 |
| 死亡回城 | 未做（卡死自救有跳+转向） |
| Mac 控制端 | 截图/输入链路可用；F1/F12 热键需 keyboard 库（macOS 需授权辅助功能） |

## 10. License

MIT——见 LICENSE。仅供学习研究，使用风险自负。

## 交流群

**Telegram 交流群：[https://t.me/jiaoliuqunsbl](https://t.me/jiaoliuqunsbl)** —— 问题反馈、踩坑交流、路线/模板分享都在群里。
