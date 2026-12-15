# CH9329 硬件接线与采购指南

## 1. 器件清单（单套总成本 ¥10–40）

| 器件 | 规格 | 参考价 | 采购点 |
|---|---|---|---|
| CH9329 芯片 | SOP-16 | ¥3.59 | 立创商城 szlcsc.com 搜 CH9329 |
| CH9329 成品模块（推荐） | 双 USB 口，免驱动，含串口 | ¥10–40 | 淘宝搜「CH9329 键鼠 模块」 |
| 替代方案 A | 树莓派 Pico + Adafruit TinyUSB HID | ¥15–25 | 淘宝/立创 |
| 替代方案 B | KMBox Net（网络版带 API） | ¥100–300 | 淘宝/京东/速卖通 |
| 双机方案 | MS2130 采集卡（USB3.0 1080P60） | ¥50–100 | 淘宝——**必须 MS2130，别买 MS2109**（mxd_bot 实测结论） |

## 2. 接线（CH9329 裸芯片方案）

```
CH9329 (SOP-16)
 ┌──────────────┐
 │ VDD  ── 3.3V │ ← 注意是 3.3V 不是 5V
 │ GND  ── GND  │
 │ UD+  ── USB D+ ──→ 接到游戏 PC 的 USB 口
 │ UD-  ── USB D- ──→ (成品模块已处理好, 只需插)
 │ TXD  ──→ 控制端 RXD (USB转TTL 或主控串口)
 │ RXD  ──← 控制端 TXD
 └──────────────┘
```

**成品模块（推荐）**：一头 USB 插游戏 PC（被识别为标准 USB 键盘鼠标），另一头 USB/串口接控制 PC。即插即用，无需焊接。

## 3. 部署形态三档

| 档 | 形态 | 输入链路 | 截图链路 | 成本 |
|---|---|---|---|---|
| 入门 | 游戏PC + 同机控制脚本 | CH9329 串口 | BitBlt/mss 本机截图 | ¥10–40 |
| 进阶 | 游戏PC + 独立控制PC | CH9329 串口/USB | HDMI → MS2130 采集卡 → 控制PC | ¥60–140 |
| 工作室 | 多游戏PC + 集中控制端 | 多 CH9329 或 KMBox Net 网络版 | 采集卡矩阵 / KVM | 按号线性 |

## 4. 验证步骤（收货后 10 分钟跑通）

```bash
# 1. 控制端装依赖
pip install pyserial pyyaml opencv-python mss

# 2. 模块插游戏PC, 游戏PC 弹出「发现新键盘」→ 确认 HID 生效
# 3. 控制端找到串口号:
#    macOS: ls /dev/tty.usb*
#    Linux: ls /dev/ttyUSB*
#    Windows: 设备管理器 → 端口(COMx)

# 4. 自检: 游戏PC开记事本, 光标放里面, 控制端跑:
python -m src.ch9329          # 改文件末尾串口号, 应打出 hello 并点一下屏幕中央

# 5. 纯宏模式跑通(无图色):
python -m src.macro_engine --port COM3 --macro macros/example.yaml --no-vision

# 6. 图色模式(需先量好游戏窗口区域和血条坐标):
python -m src.macro_engine --port COM3 --macro macros/example.yaml \
    --window 100,50,1024,768
```

## 5. 常见问题

| 现象 | 原因 | 处理 |
|---|---|---|
| 串口无输出/键不出 | 波特率不符 | CH9329 默认 9600，模块可能为 115200，构造参数改 baud |
| 键盘出但鼠标不出 | 工作模式未切换 | CH9329 有纯键/纯鼠/键鼠混合三种模式，发 0x09 命令码切换（查沁恒 DS 文档 §6.4） |
| 报文丢失/连击 | 串口节奏过快 | `_kbd_report` 里 sleep 加大至 5ms |
| 游戏内无效 | 游戏需要 DirectInput 层 | CH9329 是标准 HID，DirectInput 游戏可识别；若个别老版本不识别换 KMBox |
