# maple-macro 项目说明书（docs/GUIDE.md）

> 一份自包含的总说明：**怎么用 · 功能是什么 · GitHub 开源资料**。可直接转发给任何人。
> 细节分册：用法细节 `USAGE.md` ｜ 输入通道 `SOFTWARE_INPUT.md` ｜ 架构 `ARCHITECTURE.md` ｜ 硬件 `hardware/WIRING.md` ｜ 发布 `OPEN_SOURCE.md`

## 第 1 章 怎么用

### 1.1 安装（3 步，零硬件零驱动）

```bash
git clone https://github.com/joyfulneurob/maple-macro.git
cd maple-macro
pip install -r requirements.txt        # opencv/numpy/mss/pyserial/PyYAML

python tests/run_tests.py              # 自检：98 项全绿（无需游戏、无需 Windows）
```

不想装 Python：`bash scripts/build_exe.sh` 打包单 exe（产出 dist/）。

### 1.2 本地直接安装（不用 GitHub，拿文件夹/exe 就能装）

| 形态 | 你拿到什么 | 怎么装 |
|---|---|---|
| A 项目文件夹 | 整个 `maple-macro/` | 拷到游戏电脑 → 双击 `scripts/start_gui.bat`（macOS 双击 `start_gui.command`）；或装依赖后 `python -m src.main gui` |
| B 免安装 exe | 单个 `maple-macro-gui.exe` | 任意文件夹双击即用；exe 旁建 `config\`、`macros\`、`templates\` 放你的配置/宏/模板（优先于内嵌） |
| C 离线 | 项目文件夹 + `pkgs/` | 有网机器 `pip download -r requirements.txt -d pkgs/` 拷过去 → `pip install --no-index --find-links=pkgs/ -r requirements.txt` |

exe 旁推荐目录结构（改起来最方便）：
```
D:\挂机\
├── maple-macro-gui.exe
├── config\config_custom.yaml    ← 改键位/血条坐标
├── macros\我的挂机宏.yaml
└── templates\monster\蓝蜗牛.png
```

完整细节（双击闪退/no tkinter/架构不匹配等 5 条常见问题）见 `USAGE.md` §2.4。

### 1.2 游戏侧设置（必做，一次性）

| 项 | 要求 |
|---|---|
| 窗口化 | 最小窗口档（截图坐标基准） |
| 组队 | 按 P 开组队（角色定位靠头顶红条） |
| 键位 | 默认 x=攻击 z=拾取 alt=跳；改键同步改 config |
| 怪物模板 | `python tools/capture_template.py` 框选怪名条，存 templates/monster/ |

### 1.3 三种运行模式（按难度递增）

```bash
# ⓪ GUI 版——可点击图形界面（新手推荐，详见 USAGE.md §4.0）
python -m src.main gui

# ① 纯宏模式——宏鼠标平替，先跑这个验证输入链路
#    验证法：开记事本在前台，应看到自动打字（带随机节奏）
python -m src.main macro --macro macros/example.yaml

# ② 原地战斗——视觉状态机自动找怪打怪捡东西
python -m src.main combat

# ③ 路线巡航——先录路线再巡逻（F9传送门 F10等待 F11攻击点 Esc结束）
python tools/route_recorder.py 地图名_巡环
python -m src.main route
```

### 1.4 运行期热键

F1 暂停/继续 ｜ F2 截图存 screenshot/ ｜ F12 或 Ctrl+C 退出（自动释放全部按键）

### 1.5 输入没反应怎么办（降级链）

记事本有打字但游戏无反应 → `config/config_default.yaml`（复制为 config_custom.yaml）改一行：

```yaml
backend:
  type: sendinput_vk     # 第 2 档：VK 降级
  # type: interception   # 第 3 档：装驱动后用，效果等价真键盘（docs/SOFTWARE_INPUT.md §4）
  # type: postmessage    # 仅后台挂机需求（多数游戏不收）
```

其余症状（乱按/卡死误判/喝药不触发等 9 条）查 `USAGE.md` 第 7 章排障表。

### 1.6 改配置

只改要改的字段，复制 `config/config_default.yaml` → `config_custom.yaml`，启动加 `--config config/config_custom.yaml`。常用：combat 键位与阈值、potions 血条坐标、profile 三档节奏（conservative/normal/fast）、safety.max_hours 挂机上限。

## 第 2 章 功能是什么

### 2.1 核心功能（7 项）

| # | 功能 | 说明 | 模式 |
|---|---|---|---|
| 1 | 纯软件输入 | SendInput 扫描码注入键鼠：零硬件、零驱动、DirectInput 游戏可收（默认） | 全部 |
| 2 | 图形界面 GUI | tkinter 控制台：模式单选/启动/暂停/停止/实时日志，双击 exe 即用（`python -m src.main gui`） | `gui` |
| 3 | 纯宏回放 | YAML 按键序列循环 + 图色条件（HP/MP 低于阈值自动喝药）——宏鼠标/宏键盘的免费平替 | macro |
| 4 | 原地战斗 | 视觉状态机：SEARCH→APPROACH→ATTACK→RETREAT→LOOT，管理攻击距离 | combat |
| 4 | 路线巡航 | 航点巡逻，遇怪自动中断去打、打完回线；支持传送门/等待/攻击点标记 | route |
| 5 | 图色喝药 | HP/MP 血条像素比例 < 阈值按键，不吃内存纯看屏幕 | 全部 |
| 6 | 行为随机化 | 按键 40–110ms 随机、间隔随机、每 4–15 分钟随机 AFK、鼠标走贝塞尔轨迹 | 全局强制 |
| 7 | 卡死自救 | 帧差运动占比判卡死 → 自动跳+转向脱困 | combat/route |

### 2.2 辅助功能（6 项）

窗口自动定位（免手工量坐标）｜路线录制器｜模板截取器｜三档行为档位｜超时安全阀（默认 6h）｜无硬件自测（98 项测试，非 Windows 也能跑）。

### 2.3 不做的事（架构铁律）

**不读游戏内存、不注入 DLL、不 Hook 进程、不改封包**——只做「看屏幕（BitBlt/mss 截图）+ 发键鼠」。跨层打怪/自动换频道/解符文/死亡回城未实现（README §9）。

### 2.4 与买宏鼠标的对比

| 对比项 | 宏鼠标 ¥99–199 | 本项目 ¥0 |
|---|---|---|
| 循环按键 | ✅ | ✅（纯宏模式） |
| 厂商驱动进程指纹 | 有（官方封号公告点名） | 无 |
| 固定节奏回放 | 有（行为特征） | 无（全链路随机化） |
| 血条喝药 | ❌ | ✅ 图色识别 |
| 卡死自救 | ❌ | ✅ |
| 路线巡航遇怪中断 | ❌ | ✅ |
| 价格 | ¥99–199 | 免费开源 |

需要更小检测面再进阶：Interception 驱动级（¥0）或 CH9329 硬件 HID（¥10–40，`hardware/WIRING.md`），`backend.type` 一行切换，上层代码零改动。

## 第 3 章 GitHub 开源资料

### 3.1 仓库物料（12 项，v1.1.0 齐备）

| 类别 | 文件 |
|---|---|
| 门面 | `README.md`（定位/快速开始/目录/防检测/边界）、`LICENSE`（MIT）、`.gitignore`、`CONTRIBUTING.md`、`CHANGELOG.md` |
| 文档 | `docs/GUIDE.md`（本说明书）、`USAGE.md`（9 章手册）、`SOFTWARE_INPUT.md`（四通道/降级链/Interception 安装）、`ARCHITECTURE.md`、`OPEN_SOURCE.md`（发布指南） |
| 代码 | `src/` 14 个模块、`tools/` 2（录制器/模板截取）、`tests/` 2（98 项）、`config/`、`macros/`、`scripts/build_exe.sh`、`hardware/WIRING.md` |

### 3.2 发布命令（照抄即可）

```bash
# ① 建仓推送
cd maple-macro
git init && git add -A && git commit -m "v1.1.0 纯软件输入后端"
git branch -M main
git remote add origin https://github.com/joyfulneurob/maple-macro.git
git push -u origin main

# ② 打 tag 发 Release（附免安装 exe）
git tag -a v1.1.0 -m "纯软件输入后端" && git push origin v1.1.0
bash scripts/build_exe.sh && zip dist/maple-macro-v1.1.0-win64.zip dist/maple-macro.exe
# GitHub → Releases → Draft new release → 选 tag v1.1.0 → 上传 zip
```

### 3.3 仓库门面配置

- 可见性 **Public**；About 描述「冒险岛怀旧服挂机机器人 · 纯软件零硬件 · 替代宏鼠标/宏键盘」
- 话题标签：`maplestory` `game-bot` `sendinput` `opencv` `python`
- 徽章已内置：tests 75/75、license MIT（README 顶部）

### 3.4 依赖与许可

| 依赖 | 用途 | 许可 |
|---|---|---|
| opencv-python | 模板匹配/像素分析 | Apache 2.0 |
| mss | 跨平台截图 | MIT/WTFPL |
| pyserial | CH9329 串口 | BSD |
| PyYAML | 配置/宏解析 | MIT |
| Interception（可选） | 驱动级输入 | LGPL（用户自装驱动） |

### 3.5 发布合规要点

1. MIT 许可：任何人免费使用/修改/再分发，符合免费开源定位
2. 不含游戏版权素材：仓库模板为合成测试图，怪物模板由用户自截
3. 全代码可审计：无遥测、无上传、无密钥
4. README 保留「仅供学习研究，使用风险自负」
5. 不分发游戏客户端、不破解协议——纯外部输入工具
