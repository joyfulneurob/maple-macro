# 纯软件输入方案（docs/SOFTWARE_INPUT.md）

## 第 1 章 四通道总览

| # | 通道 | 层级 | 需额外硬件 | 需驱动 | 窗口可遮挡 | DirectInput 游戏 | 检测面 |
|---|---|---|---|---|---|---|---|
| 1 | SendInput 扫描码（`sendinput_sc`） | 用户态 API | ❌ | ❌ | ❌ | ✅ 可收 | 中（API 有痕迹，行为层是主战场） |
| 2 | SendInput 虚拟键码（`sendinput_vk`） | 用户态 API | ❌ | ❌ | ❌ | ⚠️ 可能丢 | 中 |
| 3 | PostMessage（`postmessage`） | 消息层 | ❌ | ❌ | ✅ | ❌ 多数不收 | 低（不入输入流）但适用性窄 |
| 4 | Interception（`interception`） | 内核驱动 | ❌ | ✅ 需装 | ❌ | ✅ | 低（等价真键盘优先级） |

默认 `sendinput_sc`：零采购、零驱动、DirectInput 可收。四通道共用 `InputBackend` 接口，一行配置切换。

## 第 2 章 与宏鼠标/宏键盘的替代关系

| 用户原来买什么 | 现在用什么 | 省下 |
|---|---|---|
| 罗技 G HUB 宏（¥99–199） | `backend.type: sendinput_sc` | ¥99–199 |
| 按键精灵（软件，已被点名封禁） | 本项目随机化引擎（40–110ms 按键 + 随机 AFK + 贝塞尔） | 软件本身 |
| KMBox（¥100–300） | 可选进阶：`interception`（驱动级，效果同级） | ¥100–300 |

宏鼠标的驱动宏特征（厂商进程 + 固定节奏回放）本项目均不携带；行为随机化是宏鼠标不具备的。

## 第 3 章 配置与切换

```yaml
backend:
  type: sendinput_sc      # 默认。改这一行即切换通道
  # type: sendinput_vk    # 兼容降级（个别环境 VK 收得到 SC 收不到）
  # type: postmessage     # 后台模式（hwnd: 0 自动找窗口）
  # type: interception    # 驱动级（见 §4）
  screen_w: 1920          # 绝对坐标换算基准（多显示器注意：主屏坐标系）
  screen_h: 1080
  hwnd: 0                 # postmessage 用；0 = win32_target 自动定位
  device_id: 1            # interception 键盘设备号
```

## 第 4 章 Interception 安装（可选进阶）

```bash
# 1) 装驱动（管理员 PowerShell）——oblitum/Interception 官方包
#    下载 https://github.com/oblitum/Interception/releases 解压后:
install-interception.exe /install
# 2) 重启后装 Python 绑定
pip install interception
# 3) 设备号自检（列出键盘设备 id）
python -c "import interception as ic; print(ic.auto_capture_devices(keyboard=True))"
# 4) 配置切换
# backend.type: interception  backend.device_id: <上一步的 id>
```

风险提示：驱动级方案与 CH9329 同级效果，但安装内核驱动本身是可检测事件（GPK 扫盘可能标记 Interception 服务）。多开/量产优先 CH9329；单机零采购优先 sendinput_sc。

## 第 5 章 扫描码模式技术要点（为什么默认它）

1. `KEYEVENTF_SCANCODE` 让按键按「硬件扫描码」路径进系统分发——DirectInput 游戏读 `GetDeviceState`/缓冲数据时能收到；VK 模式走消息翻译路径，可能丢事件。
2. 扩展键（方向键/Delete/Home 等 Set1 码带 `0xE0` 前缀）：`wScan` 只取低 8 位，`0xE000` 段由 `KEYEVENTF_EXTENDEDKEY` 标志承载——两处都写对才能被游戏识别。
3. 扫描码表是 QWERTY 物理布局，与 HID Usage 码顺序不同（`a=0x1E` 而非 HID 的 `0x04+偏移`）——本项目逐键写死并配 45 键真值测试防回归。
4. 鼠标绝对坐标：SendInput 用 `0–65535` 归一化（`x*65535/(w-1)`），与 CH9329 的 `0–4095` 不同——统一在 `hid_software.mouse_abs` 内消化，上层无感。

## 第 6 章 降级链（实战推荐顺序）

```
sendinput_sc ──游戏无响应──► sendinput_vk ──仍无响应──► interception
      │                                                    │
      └─────只需要后台挂机(窗口被遮挡)────► postmessage ────┘
                                             │
                                             └─游戏不收消息级输入(多数情况)──► 回到链头
```

判定方法：`python -m src.main macro --macro macros/example.yaml` 跑 30 秒，游戏内角色有无攻击动作；无动作则降级下一通道。全程不重启脚本，改 `config` 一行即可。

## 第 7 章 与硬件方案的组合

纯软件与 CH9329 并非二选一：`InputBackend` 同接口意味着——
- 验证期用 `sendinput_sc` 零成本跑通全部逻辑；
- 需要压缩检测面时购入 CH9329，`type` 改 `ch9329`，上层模块（combat/navigation/macro）零改动；
- 工作室多机矩阵可按机器混布（廉价机软件通道 + 高价值号硬件通道）。
