# 架构文档（docs/ARCHITECTURE.md）

## 一、总体架构

```
[游戏画面]
   │ BitBlt/mss 截图（同机） / MS2130 采集卡（双机）
   ▼
[vision.py]
   ├─ Detector         模板匹配 find/find_all（怪物名字条）
   ├─ Detector.bar_ratio  血条像素比例（HP/MP）
   ├─ CharacterTracker 组队红条定位（角色坐标）
   └─ StuckDetector    帧差运动占比 → 卡死判定
   ▼
[combat.py 状态机 / navigation.py 导航 / macro_engine_compat.py 宏回放]
   ▼
[input_ctrl.py]  ←—— [humanizer.py 随机化（所有延迟必经）]
   ▼
[hid.py 统一后端]
   ├─ CH9329（串口 → 57AB 协议帧 → 游戏 PC 识别为真实 USB 键鼠）
   └─ VirtualHID（回环：记录事件，无硬件自测）
```

## 二、模块职责

| 模块 | 职责 | 关键点 |
|---|---|---|
| hid.py | 输入后端抽象 | CH9329/VirtualHID 同接口；6 键 rollover 状态机；57 AB 帧校验和 |
| humanizer.py | 行为随机化 | press/gap 随机、随机 AFK、贝塞尔轨迹、摇摆走位；同 seed 可复现 |
| vision.py | 感知 | 纯像素：模板匹配/血条比例/红条定位/帧差卡死；不碰游戏进程 |
| input_ctrl.py | 输入门面 | 游戏动作唯入口；attack/loot/wobble_walk/mouse_move 全部过随机化 |
| combat.py | 战斗决策 | SEARCH→APPROACH→ATTACK→RETREAT→LOOT；只管水平距离 |
| navigation.py | 路线决策 | 航点驱动实时定位（非盲时间轴）；遇怪中断；卡死自救 |
| macro_engine_compat.py | 纯宏模式 | YAML 按键序列回放 + 图色条件（HP/MP 喝药） |

## 三、数据流约定

1. 坐标系：一律**游戏窗口内像素坐标**（config game.window 截取后即是）。
2. 帧对象：BGR ndarray，1024×768 起。
3. 角色定位法：P 开组队 → 头顶红条 → tracker 搜窗口下半区；红条丢失 → SEARCH 兜底。
4. 模板路径：templates/monster/<名>.png，用 tools/capture_template.py 框选怪名字条。

## 四、防检测设计映射

| 检测面 | 对策 | 位置 |
|---|---|---|
| 软件模拟输入指纹 | 硬件 HID（系统层=真实 USB 键盘） | hid.py CH9329 |
| 固定延迟节奏 | press/gap 全随机三档 profile | humanizer.py |
| 恒速无休息 | 随机 AFK 4–15 分钟注入 2–16 秒 | humanizer.py |
| 直线鼠标轨迹 | 三阶贝塞尔 + 随机控制点 | humanizer.bezier_path |
| 固定线路挂机 | 航点+遇怪中断+无怪换点走位 | navigation/combat |
| 挂死在墙角 | 帧差卡死 → 跳+转向自救 | vision.StuckDetector |
| 过度在线 | safety.max_hours 硬上限 | main.run_combat |

## 五、测试策略

无硬件、无游戏全链路自测：
- tests/make_fixture.py 合成游戏帧（角色红条/怪物名字条带纹理/HP 条按剧本动）
- VirtualHID 记录全部输入事件做断言（键码/修饰位/组合键/释放）
- 50 项断言覆盖协议→视觉→状态机→导航→宏→集成，python tests/run_tests.py 一键回归

## 六、扩展点

- 新后端（树莓派/KMBox）：实现 hid.py 同接口（key_down/up/press/combo/mouse_abs/click/release_all/close），open_backend 注册即可
- 新职业宏：macros/*.yaml 声明式，无需改代码
- YOLO 识别：替换 Detector.find_all 实现即可，其余层不动
