# maple-macro 开源发布指南（docs/OPEN_SOURCE.md）

> 目标：把项目以规范、可发布的免费开源形态交付。本文件覆盖仓库物料清单、GitHub 发布流程、版本与发布、贡献规范、宣传文案素材。

## 第 1 章 开源物料清单（随仓库交付）

| # | 文件 | 作用 | 状态 |
|---|---|---|---|
| 1 | `LICENSE` | MIT 许可证全文 | ✅ 已就位 |
| 2 | `README.md` | 项目门面：定位/能力/快速开始/目录/防检测/边界 | ✅ 已就位 |
| 3 | `docs/USAGE.md` | 用户手册：功能清单/安装/三模式/配置逐条/排障/FAQ | ✅ 已就位 |
| 4 | `docs/ARCHITECTURE.md` | 架构文档：数据流/模块职责/防检测映射/测试策略 | ✅ 已就位 |
| 5 | `docs/SOFTWARE_INPUT.md` | 纯软件输入四通道：对比/降级链/Interception 安装 | ✅ 已就位 |
| 6 | `hardware/WIRING.md` | 硬件进阶：CH9329 采购/接线/三档部署/排障 | ✅ 已就位 |
| 7 | `requirements.txt` | 依赖锁定 | ✅ 已就位 |
| 8 | `scripts/build_exe.sh` | PyInstaller 打包脚本 | ✅ 已就位 |
| 9 | `.gitignore` | 排除 screenshot/、__pycache__、dist/、config_custom | ⬇ 见 §2 |
| 10 | `CONTRIBUTING.md` | 贡献规范 | ⬇ 见 §3 |
| 11 | `CHANGELOG.md` | 版本记录 | ⬇ 见 §4 |
| 12 | `docs/RELEASE.md` | 发布流程（本文件 §5 即源稿） | 可并入本文件 |

## 第 2 章 .gitignore（发布前创建）

```gitignore
# python
__pycache__/
*.pyc
.venv/
# 用户私有
config/config_custom.yaml
screenshot/
routes/*.local.json
# 打包
dist/
build/
*.spec
# 系统
.DS_Store
```

## 第 3 章 CONTRIBUTING.md（发布前创建）

```markdown
# 贡献指南

- 提 PR 前必须跑 `python tests/run_tests.py`，98 项全绿。
- 新增输入后端：实现 InputBackend 接口（key_down/key_up/press/combo/release_all/
  mouse_abs/click/close + events/last_mouse 测试属性），注册进 SOFTWARE_BACKENDS，
  并补测试（参照 tests/run_tests.py 第 10 节的 FakeUser32 桩手法）。
- 所有游戏动作延迟必须过 humanizer——禁止裸 sleep 后直接发键。
- 架构铁律：纯外置。不读内存、不注入、不 Hook 的 PR 才会被接受。
- Bug 报告附：系统版本 / backend.type / log.save_debug_images 截图。
```

## 第 4 章 CHANGELOG.md（发布前创建）

```markdown
# Changelog

## v1.1.0 (2026-12-10)
- 纯软件输入后端 hid_software.py：SendInput 扫描码/VK + PostMessage + Interception
- win32_target.py 窗口自动定位，config auto_locate
- 默认 backend.type 改为 sendinput_sc：零硬件运行
- 测试 50 → 98 项（+25 软件后端）
- docs/SOFTWARE_INPUT.md、USAGE.md

## v1.0.0
- MVP：CH9329/VirtualHID 双后端、视觉战斗、导航、宏引擎、随机化
- 50 项测试，MIT 开源
```

## 第 5 章 GitHub 发布流程

### 5.1 建仓与推送

```bash
cd maple-macro
git init && git add -A && git commit -m "v1.1.0 纯软件输入后端"
git branch -M main
git remote add origin https://github.com/joyfulneurob/maple-macro.git
git push -u origin main
```

仓库可见性选 **Public**（免费开源定位）。

### 5.2 仓库门面配置

- **About**：描述「冒险岛怀旧服挂机机器人 · 纯软件零硬件 · 替代宏鼠标/宏键盘」+ 话题标签 `maplestory` `game-bot` `sendinput` `opencv` `python`
- 徽章（README 顶部已带）：tests 75/75、license MIT
- 仓库地址已替换为实际地址 `https://github.com/joyfulneurob/maple-macro`

### 5.3 打 tag 发 Release

```bash
git tag -a v1.1.0 -m "纯软件输入后端"
git push origin v1.1.0
# GitHub → Releases → Draft new release → 选 tag
# 附件（可选）：
bash scripts/build_exe.sh && zip dist/maple-macro-v1.1.0-win64.zip dist/maple-macro.exe
# 上传 zip，免 Python 环境的用户直接下载
```

Release 说明模板：

```markdown
## v1.1.0 亮点
- 🖥️ **零硬件**：默认 SendInput 扫描码输入，不用再买宏鼠标/宏键盘
- 🎯 三模式：纯宏回放 / 视觉原地战斗 / 路线巡航
- 🩸 图色喝药 + 卡死自救 + 全链路行为随机化
- ✅ 75/75 自动化测试，非 Windows 也能自测

## 下载
- Windows 免安装版：maple-macro-v1.1.0-win64.zip（解压即用）
- 源码安装：见 README §3
```

## 第 6 章 引用的开源资源（本项目站在其上）

| 资源 | 用途 | 许可 |
|---|---|---|
| OpenCV（opencv-python） | 模板匹配/像素分析 | Apache 2.0 |
| mss | 跨平台截图 | MIT/WTFPL |
| pyserial | CH9329 串口通信 | BSD |
| PyYAML | 配置/宏解析 | MIT |
| oblitum/Interception | 驱动级输入通道（可选） | LGPL |
| 社区情报（V2EX/GitHub mxd_bot 等） | 反外挂机制研究结论 | 公开讨论 |

发布时无需附带以上仓库源码（依赖经 pip 分发），Interception 驱动由用户自装。

## 第 7 章 发布合规要点

1. **LICENSE 用 MIT**：允许任何人免费使用/修改/再分发，符合「免费开源」定位。
2. **不含游戏资产**：templates/ 只放用户自截的怪物图；仓库默认模板图是合成测试图，不含游戏版权素材。
3. **不含密钥/后门**：全部代码可审计；无遥测、无上传。
4. **README 免责句**：保留「仅供学习研究，使用风险自负」一行（已写）。
5. **DMCA 风险**：项目不分发游戏客户端、不破解协议，只是外部输入工具；如收 DMCA 按 GitHub 流程申诉即可。
