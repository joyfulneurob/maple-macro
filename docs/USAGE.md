# maple-macro 使用手册（docs/USAGE.md）

> 面向最终用户：从零安装到三种模式跑通，含全部配置项说明、排障表与 FAQ。
> 硬件进阶（CH9329/树莓派/KMBox）另见 `hardware/WIRING.md`；输入通道原理见 `docs/SOFTWARE_INPUT.md`。

## 第 1 章 功能总览

### 1.1 核心功能（7 项）

| # | 功能 | 说明 | 入口 |
|---|---|---|---|
| 1 | 纯软件输入 | SendInput 扫描码注入键鼠，零硬件零驱动（默认） | 所有模式底层 |
| 2 | 纯宏模式 | YAML 按键序列回放，宏鼠标/宏键盘的免费平替 | `macro` 模式 |
| 3 | 原地战斗 | 视觉状态机：找怪→靠近→攻击→后撤→拾取 | `combat` 模式 |
| 4 | 路线巡航 | 航点巡逻 + 遇怪中断 + 传送门/绳索动作 | `route` 模式 |
| 5 | 图色喝药 | HP/MP 血条像素比例低于阈值自动按喝药键 | combat/route/宏条件 |
| 6 | 行为随机化 | 按键时长/间隔随机 + 随机 AFK + 贝塞尔鼠标轨迹 | 全局强制 |
| 7 | 卡死自救 | 帧差运动占比判定卡死 → 自动跳+转向脱困 | combat/route |

### 1.2 辅助功能（6 项）

| # | 功能 | 说明 |
|---|---|---|
| 1 | 窗口自动定位 | Windows 下按类名/标题自动找游戏客户区，免手工量坐标 |
| 2 | 路线录制器 | 人工走一遍路线，F9/F10/F11 打标记，导出 JSON |
| 3 | 模板截取器 | 框选怪物名字条生成匹配模板 PNG |
| 4 | 三档行为档位 | conservative（拟人最慢）/ normal（默认）/ fast（效率优先） |
| 5 | 运行安全阀 | 超时自动停止（默认 6 小时）；F12 退出自动释放全部按键 |
| 6 | 无硬件自测 | 合成游戏帧 + 虚拟输入回环，98 项测试无游戏无 Windows 可跑 |

### 1.3 明确不做的事

不读游戏内存、不注入 DLL、不 Hook 游戏进程、不改封包——只做「看屏幕 + 发键鼠」。跨层打怪、自动解符文、自动换频道、死亡回城未实现（见 README §9 已知边界）。

## 第 2 章 安装

### 2.1 环境要求

| 项 | 要求 |
|---|---|
| 系统 | Windows 10/11（正式运行）；macOS/Linux 仅支持自测与开发 |
| Python | ≥ 3.9 |
| 依赖 | pyserial / PyYAML / opencv-python / mss / numpy |
| 可选 | `keyboard` 库（F1/F12 热键，Windows 直接装；macOS 需授权辅助功能） |

### 2.2 安装步骤

```bash
git clone https://github.com/joyfulneurob/maple-macro.git
cd maple-macro
pip install -r requirements.txt

# 热键支持（可选）
pip install keyboard

# 自检：98 项测试应全绿（无需硬件、无需游戏、无需 Windows）
python tests/run_tests.py
```

### 2.3 免 Python 环境（可选）

```bash
bash scripts/build_exe.sh    # PyInstaller 打包单 exe，产出在 dist/
```

### 2.4 本地直接安装（不用 GitHub，拿一个文件夹就能装）

三种本地形态，按你拿到的东西选：

#### 形态 A：拿到整个项目文件夹（最常见）

把整个 `maple-macro/` 文件夹拷到游戏电脑任意位置（如 `D:\maple-macro`），然后**二选一**：

**A1 双击启动（推荐小白）**——进 `scripts/` 双击 `start_gui.bat`：
- 它自动切到项目根、调 Python 起 GUI，不需要会命令行；
- 报「未找到 Python」时按窗口提示装 Python（勾选 Add to PATH）后重双击；
- macOS/Linux 用户双击 `start_gui.command`（或终端 `bash scripts/start_gui.command`）。

**A2 命令行启动**——装好依赖后：
```bash
cd D:\maple-macro            # 你放文件夹的位置
pip install -r requirements.txt
python -m src.main gui       # 打开图形界面
python tests/run_tests.py    # 98 项自检
```

#### 形态 B：拿到免安装 exe（游戏电脑无 Python / 无网也能跑）

任何一台有 Python 的机器（可以是另一台电脑）先打包：
```bash
cd maple-macro
bash scripts/build_exe.sh    # 产出 dist/maple-macro-gui.exe（GUI 双击版）
```
把 **exe 单文件**拷到游戏电脑任意文件夹（如 `D:\挂机\`），双击即用。

exe 的资源查找规则（`src/gui.py` `_resource_root`）：
1. **exe 同目录**有 `config\`、`macros\` → 优先用你的（改配置、加宏、放模板都放这里，覆盖内嵌默认）；
2. 没有 → 用内嵌（打包时 `--add-data` 进 exe 的默认配置与示例宏）。

推荐在 exe 旁手工建这样的目录，改起来最方便：
```
D:\挂机\
├── maple-macro-gui.exe
├── config\config_custom.yaml    ← 从发布包 config_default.yaml 复制改名，改你的键位/血条坐标
├── macros\我的挂机宏.yaml         ← 自己写的宏（参考 macros\example.yaml）
└── templates\monster\蓝蜗牛.png   ← tools\capture_template.py 截的模板
```

#### 形态 C：离线安装（游戏电脑不能上网）

依赖没法 `pip install` 联网拉时，在有网的机器上先下载离线包再拷过去：
```bash
# 有网机器（要和游戏电脑同 Python 大版本、同系统架构 win64/x64）：
pip download -r requirements.txt -d pkgs/

# 把整个项目文件夹 + pkgs/ 一起拷到游戏电脑，然后：
cd D:\maple-macro
pip install --no-index --find-links=pkgs/ -r requirements.txt
python -m src.main gui
```
查架构是否匹配（两台机器各跑一次，输出一致才可靠）：
```bash
python -c "import struct; print(struct.calcsize('P')*8)"   # 64 或 32
```
离线包目录 `pkgs/` 建议加进 `.gitignore`（不随仓库分发）。

#### 本地安装常见问题

| 症状 | 处理 |
|---|---|
| 双击 start_gui.bat 闪退 | 开 cmd 手动跑 `python -m src.main gui` 看报错；多数是依赖没装 |
| 报 `no tkinter: No module named '_tkinter'` | Windows 官方安装包自带不会遇到；Homebrew Python 装 `brew install python-tk@<版本>`；Ubuntu 装 `sudo apt install python3-tk` |
| pip download 的包装不上 | 两机 Python 版本/位数不一致（见上方架构检查命令） |
| exe 双击没反应 | 杀软拦截（加白名单）；或同目录缺 `config\`（等 10 秒看是否内嵌资源起） |
| 改了 config_custom.yaml 不生效 | 确认文件在 exe 同目录 `config\` 下、GUI 是重新启动的（不是暂停继续） |

## 第 3 章 游戏侧设置（必做）

| 项 | 要求 | 原因 |
|---|---|---|
| 窗口化 | 必须，最小窗口档 | 截图坐标基准 |
| 小地图 | 左上角开启 | （可选）人肉排查用 |
| 组队 | 按 P 开组队 | 角色定位靠头顶红条 |
| 怪物模板 | 用 tools/capture_template.py 框选怪名条 | 战斗/路线模式识别目标 |
| 键位 | 默认 x=攻击 z=拾取 alt=跳 | 与 config combat 段对应，改键同步改配置 |

## 第 4 章 三种模式操作

### 4.0 图形界面版（推荐新手，双击就能用）

不想碰命令行，用 GUI：

```bash
python -m src.main gui          # 或: python -m src.gui
```

| 点击 | 作用 |
|---|---|
| 模式单选「原地战斗」 | 选中 combat 模式 |
| 模式单选「纯宏回放」 | 选中 macro 模式（下方选宏文件） |
| 宏文件下拉框 | 选 `macros/` 里的 YAML |
| **▶ 启动** | 后台线程开跑，日志框滚动输出 |
| **⏸ 暂停 / ▶ 继续** | 同一个按钮切换，引擎循环挂起/恢复 |
| **■ 停止** | 引擎退出，所有按键自动释放 |
| 退出程序 | 强停引擎并关窗口 |
| 日志框 | 实时状态：窗口定位/喝药/卡死自救/异常 |

启动前把游戏窗口摆好（窗口化+组队红条），GUI 与游戏**同一台 Windows 机器**上运行。exe 版（`scripts/build_exe.sh` 打出 `maple-macro-gui.exe`）双击即用，`config/config_custom.yaml` 放 exe 同目录覆盖默认配置。

### 4.1 纯宏模式（命令行，最简单）

```bash
python -m src.main macro --macro macros/example.yaml
```

验证法：开一个记事本放前台，应看到自动打出的按键序列（带随机节奏）。游戏内无反应时按第 7 章降级链处理。

宏 YAML 语法：

```yaml
name: 我的宏
loop:                        # 循环体
  - keys: [x]                # 单键；组合键多元素 [ctrl, x]
    times: 3                 # 重复次数
  - keys: [right]            # 方向键直接写 left/right/up/down
    hold: 0.7                # 按住秒数；留空则引擎随机 40~90ms
conditions:                  # 图色条件（可选）
  hp:
    roi: [200, 40, 240, 12]  # 游戏窗口内 HP 条坐标 x,y,w,h
    color: [40, 40, 230]     # 血条颜色 BGR
    below: 0.5               # 血量 < 50% 触发
    press: [delete]          # 触发时按的键
```

### 4.2 原地战斗模式

```bash
# ① 截怪物模板（一次性）
python tools/capture_template.py

# ② 启动（config_default.yaml 已按默认键位/阈值配好）
python -m src.main combat
```

状态机循环：SEARCH（找怪/角色）→ APPROACH（水平靠近到 120–350px）→ ATTACK（连击×3）→ RETREAT（贴脸后撤）→ LOOT（60px 内拾取）→ 无怪 15 轮换点。

### 4.3 路线巡航模式

```bash
# ① 录制：游戏内人工走路线，F9=传送门 F10=等待 F11=攻击点，Esc 结束保存
python tools/route_recorder.py 地图名_巡环

# ② 启动
python -m src.main route
```

路线 JSON 自动写入项目目录，config `route: ""` 填路径（空 = 纯战斗）。航点间遇怪自动中断去打，打完回路线——不是盲时间轴回放。

### 4.4 运行期热键

| 键 | 功能 |
|---|---|
| F1 | 暂停/继续 |
| F2 | 截图存 screenshot/ |
| F12 | 退出（自动释放全部按住的键） |
| Ctrl+C | 退出（同上） |

## 第 5 章 配置项逐条说明

复制 `config/config_default.yaml` 为 `config_custom.yaml`（同目录），只改要改的字段。启动加 `--config config/config_custom.yaml`。

### 5.1 backend（输入通道）

| 字段 | 默认 | 说明 |
|---|---|---|
| `type` | `sendinput_sc` | 六选一：sendinput_sc（纯软件默认）/ sendinput_vk（降级）/ postmessage（后台）/ interception（驱动级）/ ch9329（硬件）/ virtual（测试回环） |
| `port` | `COM3` | 仅 ch9329；macOS 形如 `/dev/tty.usbserial-0001` |
| `baud` | `9600` | 仅 ch9329；部分成品模块 115200 |
| `screen_w/h` | `1920/1080` | 绝对坐标换算基准，按实际主屏分辨率改 |
| `hwnd` | `0` | 仅 postmessage；0 = 自动找窗口 |
| `device_id` | `1` | 仅 interception；键盘设备号 |

### 5.2 game（窗口）

| 字段 | 默认 | 说明 |
|---|---|---|
| `window` | `[100,50,1024,768]` | 手工兜底坐标 x,y,w,h（自动定位失败时用） |
| `auto_locate` | `true` | 优先按类名 MapleStoryClass/标题「冒险岛」自动定位 |

### 5.3 profile（行为档位）

`conservative` / `normal` / `fast` 三档，控制随机化区间宽度与节奏。

### 5.4 combat（战斗）

| 字段 | 默认 | 说明 |
|---|---|---|
| `monster_tpl` | `templates/monster/蓝蜗牛.png` | 怪物模板图路径 |
| `attack_key/pick_key/jump_key` | `x/z/alt` | 三个动作键 |
| `attack_burst` | `3` | 每轮连击次数 |
| `attack_range_min/max` | `120/350` | 贴脸后退/靠近阈值 px |
| `ideal_range` | `220` | 理想攻击距离 |
| `loot_radius` | `60` | 拾取半径 px |
| `max_search_cycles` | `15` | 无怪多少轮换点 |
| `tpl_threshold` | `0.80` | 模板匹配阈值，误识别宁高勿低 |

### 5.5 potions / char / stuck / route / safety / log

| 段 | 关键字段 | 说明 |
|---|---|---|
| potions | `roi/color/below/key` | HP/MP 各一组；血条像素比例 < below 按键 |
| char | `search_region/color/tol` | 组队红条搜窗（下半区）+ BGR 色 + 容差 |
| stuck | `samples/pixel_diff/motion_ratio` | 连续 4 帧变化像素 < 0.1% 判卡死 |
| route | `route` | 路线 JSON 路径；空 = 原地战斗 |
| safety | `max_hours` | 超时自动停，默认 6 |
| log | `save_debug_images` | true 时存调试截图，排障利器 |

## 第 6 章 工具脚本

| 脚本 | 用途 | 关键操作 |
|---|---|---|
| `tools/route_recorder.py 地图名` | 录路线 | F9 传送门 / F10 等待 / F11 攻击点 / Esc 结束 |
| `tools/capture_template.py` | 截模板 | 框选怪名字条 → templates/monster/ |
| `tests/run_tests.py` | 98 项回归 | 无硬件无游戏可跑，升级/改码后必跑 |
| `tests/make_fixture.py` | 生成合成帧 | 测试数据源，日常不用 |

## 第 7 章 排障表

| 症状 | 原因 | 处理 |
|---|---|---|
| 记事本都无打字 | 输入链路没通 | `type` 换 `sendinput_vk`；仍无 → 装 Interception 驱动换 `interception`（docs/SOFTWARE_INPUT.md §4） |
| 记事本有、游戏无反应 | 游戏收不到 SendInput | 同上降级链；确认游戏是前台焦点 |
| 游戏收键但乱按 | 模板误识别 | `tpl_threshold` 提到 0.85+；重新截模板（背景干扰小处） |
| 角色定位失败 | 没开组队 | P 开组队出现头顶红条；确认 char.color 与实际红条色接近 |
| 一直判卡死乱跳 | 阈值太敏感 | stuck.motion_ratio 降到 0.0005；确认画面确实在动 |
| 血条不触发喝药 | roi 坐标错 | log.save_debug_images: true 存图对坐标；颜色取实际血条中心像素 |
| combat 报找不到窗口 | 自动定位失败 | 确认窗口化；window 手工坐标兜底 |
| ch9329 无反应 | 波特率/口错 | port/baud 核对；串口助手先手测 57 AB 帧 |
| F1/F12 无效 | 缺 keyboard 库 | pip install keyboard；Ctrl+C 兜底退出 |

## 第 8 章 运行纪律（防封，必读）

软件层已内置随机化，但以下三条是软件防不了的，属使用纪律：

1. 每天挂机 ≤ 4–6 小时（safety.max_hours 默认 6 强制兜底）
2. 避开人多的图——玩家视频举报是第二大封号来源
3. 换图/换频道轮换，别 24 小时同一坐标

高价值账号建议进阶：Interception 驱动级或 CH9329 硬件 HID（`hardware/WIRING.md`），检测面更小。

## 第 9 章 FAQ

**Q1：会被检测吗？**
本项目不读内存不注入，检测面只剩「输入 API 痕迹 + 行为特征」。行为层靠随机化覆盖；API 痕迹要最小化走 Interception/CH9329。没有 100% 安全，风险自负。

**Q2：和按键精灵什么区别？**
按键精灵被官方点名封禁（驱动+行为双指纹）；本项目无驱动、无厂商进程、行为全随机，且多了视觉反馈（血条/卡死）。

**Q3：支持 Mac 控制游戏 PC 吗？**
架构支持（控制端只发串口命令给 CH9329），即 hardware/WIRING.md 的双机形态；纯软件通道仅限同机 Windows。

**Q4：多开吗？**
单实例单窗口。多开 = 多副本多配置（config 里 window/键位各自独立），但挂机纪律下不建议。

**Q5：怎么升级/改代码后确认没弄坏？**
跑 `python tests/run_tests.py`，98 项全绿再上线。
