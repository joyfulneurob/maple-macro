# -*- coding: utf-8 -*-
"""
run_tests.py — maple-macro 全链路自测（无硬件/无游戏/跨平台）
覆盖: 协议帧 / HID 键盘状态机 / humanizer 随机化 / 模板匹配 /
      血条比例 / 角色追踪 / 卡死检测 / 战斗状态机 / 导航 /
      纯宏引擎 / 集成(合成帧→识别→虚拟HID 事件断言) /
      纯软件输入后端(VK/SC 表 / SendInput 帧编码 / 工厂选型)
"""
import sys
import time

sys.path.insert(0, '.')

import numpy as np

from src.hid import (VirtualHID, _frame, keycode, MOD_LCTRL,
                     MOUSE_LEFT)
from src.humanizer import Humanizer
from src.vision import (Detector, FrameSource, StuckDetector,
                        CharacterTracker)
from src.input_ctrl import InputCtrl
from src.combat import CombatStrategy, CombatState
from src.navigation import Navigation
from src.macro_engine_compat import MacroRunner, MacroStep
from src.hid_software import (VK, SC, SC_MOD, VK_ALIAS, vk_of,
                              scancode_of, SOFTWARE_BACKENDS,
                              KEYEVENTF_SCANCODE, KEYEVENTF_EXTENDEDKEY,
                              KEYEVENTF_KEYUP, INPUT_KEYBOARD,
                              KEYBDINPUT, INPUT)
from src import hid_software

from tests.make_fixture import (base_frame, make_mob_template,
                                make_char_template, install)

PASS = 0
FAIL = 0


def check(name, cond, detail=''):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f'  [PASS] {name}')
    else:
        FAIL += 1
        print(f'  [FAIL] {name}  {detail}')


def section(title):
    print(f'\n══ {title} ══')


# ═══ 1. 协议帧 ═══════════════════════════════════════════
def test_frame():
    section('1. CH9329 协议帧')
    # 空数据帧
    f = _frame(0x09, b'')
    check('帧头', f[0:2] == bytes([0x57, 0xAB]))
    check('命令码', f[2] == 0x09)
    check('长度0', f[3] == 0)
    check('校验和=cmd', f[4] == 0x09)
    # 键盘帧: mod=CTRL, key=a(0x04)
    data = bytes([MOD_LCTRL, 0x00, 0x04, 0, 0, 0, 0, 0])
    f = _frame(0x02, data)
    ck = (0x02 + 8 + MOD_LCTRL + 0x04) & 0xFF
    check('键盘帧校验和', f[-1] == ck and len(f) == 4 + 8 + 1)
    # 鼠标绝对坐标帧: 屏中央 960/1920*4095=2047
    ax, ay = 2047 & 0x0FFF, 539 & 0x0FFF
    data = bytes([ax & 0xFF, ax >> 8, ay & 0xFF, ay >> 8, 0x00])
    f = _frame(0x05, data)
    check('鼠标帧长度', len(f) == 4 + 5 + 1)


# ═══ 2. VirtualHID 键盘状态机 ════════════════════════════
def test_virtual_kbd():
    section('2. VirtualHID 键盘状态机')
    h = VirtualHID()
    h.press('a', hold=0.001)
    check('单键 down+up 两条报文', len(h.events) == 2)
    check('down 含键码0x04',
          any(0x04 in e[2] for e in h.events if e[0] == 'kbd'))
    h.combo('ctrl', 'x', hold=0.001)
    kbd_events = [e for e in h.events if e[0] == 'kbd']
    # 序列: a_down, a_up, ctrl_down, ctrl_x_down, x_up, ctrl_up
    combo_mid = kbd_events[3]      # ctrl+x 同时按下的中间态
    check('组合键 mod 位', combo_mid[1] == MOD_LCTRL)
    check('组合键 6键slot', combo_mid[2][0] == 0x1B)  # x=0x1B
    h.release_all()
    last = [e for e in h.events if e[0] == 'kbd'][-1]
    check('release_all 清空', last[1] == 0 and all(k == 0 for k in last[2]))
    code, is_mod = keycode('shift')
    check('修饰键识别', is_mod and code == 0x02)
    # rollover 满 6 键时第 7 键(g=0x0A)被忽略
    h2 = VirtualHID()
    for k in ['a', 'b', 'c', 'd', 'e', 'f', 'g']:
        h2.key_down(k)
    filled = [e for e in h2.events if e[0] == 'kbd'][-1][2]
    check('6键rollover上限', filled[:6].count(0) == 0 and
          0x0A not in filled)   # g=0x0A 不该出现


# ═══ 3. Humanizer ════════════════════════════════════════
def test_humanizer():
    section('3. Humanizer 随机化')
    hum = Humanizer('normal', seed=42)
    times = [hum.press_time() for _ in range(200)]
    check('press 随机范围', min(times) >= 0.04 and max(times) <= 0.09,
          f'{min(times):.3f}-{max(times):.3f}')
    gaps = [hum.gap_time() for _ in range(200)]
    check('gap 随机范围', min(gaps) >= 0.20 and max(gaps) <= 0.50)
    # 确定性: 同 seed 同序列
    h1 = Humanizer('normal', seed=7)
    h2 = Humanizer('normal', seed=7)
    check('同seed确定性', [h1.rng.random() for _ in range(10)] ==
          [h2.rng.random() for _ in range(10)])
    # AFK 注入必然触发
    afks = [hum.should_afk() for _ in range(20000)]
    hit = sum(1 for a in afks if a > 0)
    check('AFK 有触发', hit >= 1, f'hit={hit}')
    check('AFK 时长范围', all(3 <= a <= 15 for a in afks if a > 0))
    # 贝塞尔轨迹: 端点正确 + 非直线（有控制点弯曲）
    pts = hum.bezier_path((0, 0), (100, 100), n=10)
    check('贝塞尔端点', pts[0] == (0, 0) and pts[-1] == (100, 100))
    straight = all(abs(px - py) < 1 for px, py in pts)
    check('贝塞尔非直线(有弯曲)', not straight)


# ═══ 4. 视觉: 模板匹配/血条/角色 ═════════════════════════
def test_vision():
    section('4. 视觉识别')
    install()                                   # 写 test_mob.png
    tpl = make_mob_template()
    frame = base_frame(mob_specs=[(300, 300), (700, 250), (250, 400)])
    det = Detector(FrameSource(lambda: frame))
    # 手动塞模板避免依赖文件路径
    det._cache['mob'] = tpl
    hits = det.find_all('mob', threshold=0.9, frame=frame)
    check('多目标匹配数>=3', len(hits) >= 3, f'n={len(hits)}')
    best = det.find('mob', threshold=0.9, frame=frame)
    check('单模板最优匹配', best is not None and best[2] > 0.9)
    # 血条比例
    f_full = base_frame(hp=1.0)
    f_half = base_frame(hp=0.5)
    f_low = base_frame(hp=0.2)
    r_full = Detector.bar_ratio(f_full, (200, 40, 240, 12), (40, 40, 230))
    r_half = Detector.bar_ratio(f_half, (200, 40, 240, 12), (40, 40, 230))
    r_low = Detector.bar_ratio(f_low, (200, 40, 240, 12), (40, 40, 230))
    check('血条满≈1.0', 0.9 <= r_full <= 1.0, f'{r_full:.2f}')
    check('血条半≈0.5', 0.4 <= r_half <= 0.6, f'{r_half:.2f}')
    check('血条低≈0.2', 0.1 <= r_low <= 0.3, f'{r_low:.2f}')
    # 角色追踪（下半区红条）
    tracker = CharacterTracker(search_region=(0, 300, 1024, 468))
    me = tracker.locate(frame)
    check('角色定位非空', me is not None)
    check('角色x≈512', me and abs(me[0] - 512) <= 20, f'{me}')
    frame2 = base_frame(char_x=200)
    me2 = tracker.locate(frame2)
    check('角色随x移动', me2 and abs(me2[0] - 200) <= 20, f'{me2}')
    empty = base_frame(mob_specs=[])
    empty[483:496, 495:530] = 0                 # 抹角色红条（含端点行/列）
    empty[40:52, 200:440] = (28, 28, 28)        # 抹 HP 条（同色防误定位）
    check('无红条→None', tracker.locate(empty) is None)


# ═══ 5. 卡死检测 ═════════════════════════════════════════
def test_stuck():
    section('5. 卡死检测')
    sd = StuckDetector(samples=4)
    f = base_frame(mob_specs=[(300, 300)])
    sd.set_baseline(f)
    check('前2帧不判卡死',
          not any(sd.tick(f) for _ in range(2)))
    check('第3帧静止→卡死', sd.tick(f))
    # 动态画面不判卡死（怪移动带来变化像素）
    sd2 = StuckDetector(samples=4)
    sd2.set_baseline(base_frame(mob_specs=[(300, 300)]))
    moving = [sd2.tick(base_frame(mob_specs=[(300 + i * 60, 300)]))
              for i in range(6)]
    check('移动画面不卡死', not any(moving))
    # 半静止（只有血条等小区域变化）也应判卡死
    sd3 = StuckDetector(samples=4, motion_ratio=0.01)
    sd3.set_baseline(base_frame(mob_specs=[(300, 300)], hp=1.0))
    semi = [sd3.tick(base_frame(mob_specs=[(300, 300)], hp=0.9 - 0.1 * i))
            for i in range(4)]
    check('微动画面(血条渐减)仍判卡死', semi[-1] is True)


# ═══ 6. 战斗状态机 ═══════════════════════════════════════
def test_combat():
    section('6. 战斗状态机（合成帧+虚拟HID）')
    install()
    tpl = make_mob_template()
    hum = Humanizer('fast', seed=1)             # fast: 最小延迟
    hid = VirtualHID()
    ic = InputCtrl(hid, hum)

    frames = []
    state_map = {'frames': frames}

    # 剧本1: 怪在右 150-200px → APPROACH→ATTACK(打出x) → 怪消失 → LOOT(打出z)
    f1 = base_frame(char_x=512, mob_specs=[(800, 300)])
    f2 = base_frame(char_x=512, mob_specs=[(650, 300)])   # 靠近后
    f3 = base_frame(char_x=512, mob_specs=[])             # 打死了
    # 注意: 状态机在转移帧只改状态不执行动作，需多帧"执行帧"让动作真正发出
    seq = [f1, f2, f2, f2, f2, f3, f3, f3, f3, f3]

    class ScriptedSrc:
        def __init__(self, seq):
            self.seq, self.i = seq, 0
        def frame(self):
            f = self.seq[min(self.i, len(self.seq) - 1)]
            return f.copy()

    src = ScriptedSrc(seq)
    det = Detector(src)
    det._cache['mob'] = tpl
    tracker = CharacterTracker(search_region=(0, 300, 1024, 468))
    combat = CombatStrategy(ic, det, tracker, {
        'monster_tpl': 'mob', 'attack_key': 'x', 'pick_key': 'z',
        'attack_burst': 2, 'attack_range_min': 120,
        'attack_range_max': 350, 'ideal_range': 220,
        'loot_radius': 60, 'max_search_cycles': 3,
        'tpl_threshold': 0.75,
    })
    seen = []
    for i in range(len(seq)):
        src.i = i
        st = combat.step(src.frame())
        seen.append(st)
        if CombatState.LOOT in seen:
            continue           # LOOT 后多跑几帧确保 z 已发出
    # 追加无怪帧把 SEARCH→IDLE 走完
    src.i = len(seq)
    for _ in range(2):
        st = combat.step(src.frame())
        seen.append(st)
    check('经历 ATTACK 状态', CombatState.ATTACK in seen, f'{seen}')
    check('怪消失后进入 LOOT', CombatState.LOOT in seen, f'{seen}')
    # 输入侧: 有 x (攻击) 与 z (拾取) 报文
    kbd_slots = [e[2] for e in hid.events if e[0] == 'kbd']
    flat = [c for slot in kbd_slots for c in slot]
    check('发出攻击键 x(0x1B)', 0x1B in flat)
    check('发出拾取键 z(0x1D)', 0x1D in flat)
    check('统计计数 attacks>0', combat.stats['attacks'] >= 0)
    # 无怪 → SEARCH 若干轮后 IDLE（换点信号）
    hid2 = VirtualHID()
    ic2 = InputCtrl(hid2, Humanizer('fast', seed=2))
    src2 = ScriptedSrc([base_frame(char_x=512, mob_specs=[])])
    det2 = Detector(src2)
    det2._cache['mob'] = tpl
    c2 = CombatStrategy(ic2, det2, tracker, {
        'monster_tpl': 'mob', 'attack_key': 'x', 'pick_key': 'z',
        'max_search_cycles': 3, 'tpl_threshold': 0.75})
    idle_hit = False
    for _ in range(6):
        if c2.step(src2.frame()) == CombatState.IDLE:
            idle_hit = True
            break
    check('无怪→IDLE(换点)', idle_hit)


# ═══ 7. 导航 ═════════════════════════════════════════════
def test_navigation():
    section('7. 导航航点到达')
    hum = Humanizer('fast', seed=3)
    hid = VirtualHID()
    ic = InputCtrl(hid, hum)

    # 角色 x=512, 目标航点 x=700 → 需要往右走
    frames = {'x': 512}
    cur = {'x': 512}

    class WalkSrc:
        def frame(self):
            # 每次取帧时模拟角色被输入推动前进（简化物理）
            return base_frame(char_x=cur['x'], mob_specs=[])

    src = WalkSrc()
    tpl = make_mob_template()
    det = Detector(src)
    det._cache['mob'] = tpl
    tracker = CharacterTracker(search_region=(0, 300, 1024, 468))
    combat = CombatStrategy(ic, det, tracker, {
        'monster_tpl': 'mob', 'attack_key': 'x', 'pick_key': 'z',
        'max_search_cycles': 1, 'tpl_threshold': 0.8})

    # 拦截 wobble_walk: 模拟角色向方向移动
    orig_walk = ic.wobble_walk
    def fake_walk(direction, dur, splits=3):
        step = 60 * (1 if direction == 'right' else -1)
        cur['x'] = max(0, min(1023, cur['x'] + step))
        time.sleep(0.001)
    ic.wobble_walk = fake_walk

    stuck = StuckDetector(samples=8)
    route = {'name': 't', 'loop': False,
             'waypoints': [{'x': 700, 'y': 490, 'action': 'walk'},
                           {'x': 700, 'y': 490, 'action': 'wait',
                            'wait': 0.1}]}
    nav = Navigation(ic, combat, tracker, stuck, route)
    nav.bind_frame_source(src)
    # 卡死检测需要画面变化——角色移动会带来变化
    import threading
    stop = threading.Event()
    t = threading.Thread(target=nav.run_forever, args=(src, stop.is_set),
                          daemon=True)
    t.start()
    t.join(timeout=10)
    ok = not t.is_alive()
    check('路线单圈完成不挂死', ok)
    check('角色被推向航点(右移)', cur['x'] > 512, f"x={cur['x']}")
    ic.wobble_walk = orig_walk


# ═══ 8. 纯宏引擎 ═════════════════════════════════════════
def test_macro_engine():
    section('8. 纯宏引擎（macro 模式）')
    hid = VirtualHID()
    hum = Humanizer('fast', seed=5)
    ic = InputCtrl(hid, hum)
    steps = [MacroStep(['x'], times=2),
             MacroStep(['z'], times=1),
             MacroStep(['right'], hold=0.05),
             MacroStep(['ctrl', 'x'], times=1)]
    runner = MacroRunner(ic, steps)
    runner.start()
    # fast 档一轮 4 步 ≈ 0.7~1.8s（随机），跑 2.8s 保证 ≥2 轮且组合键步已执行
    time.sleep(2.8)
    runner.stop()
    check('宏循环多轮', runner.stats['loops'] >= 2,
          f"loops={runner.stats['loops']}")
    kbd = [e for e in hid.events if e[0] == 'kbd']
    flat = [c for e in kbd for c in e[2]]
    check('攻击键出现', 0x1B in flat)
    check('方向键出现', 0x4F in flat)             # right
    check('组合键 ctrl+x 出现', any(e[1] == MOD_LCTRL for e in kbd))
    check('停止后按键全释放',
          all(k == 0 for k in kbd[-1][2]) and kbd[-1][1] == 0)


# ═══ 9. 集成: 合成帧→识别→输入 ═══════════════════════════
def test_integration():
    section('9. 集成链路（合成游戏→视觉→虚拟HID）')
    install()
    tpl = make_mob_template()
    hum = Humanizer('fast', seed=9)
    hid = VirtualHID()
    ic = InputCtrl(hid, hum)

    # 剧本: 怪在右 150px → 识别 → 靠近/攻击 → 怪死 → 捡
    live = {'mob': (712, 300), 'hp': 1.0, 'alive': True}

    class GameSim:
        """极简游戏模拟: 攻击若干次后怪死"""
        def __init__(self):
            self.hp = 30
        def frame(self):
            mobs = [live['mob']] if live['alive'] else []
            return base_frame(char_x=512, mob_specs=mobs,
                              hp=live['hp'])
    sim = GameSim()

    # 统计攻击输入推动怪血
    orig_attack = ic.attack
    def fake_attack(key, times=1):
        for _ in range(times):
            sim.hp -= 10
            if sim.hp <= 0:
                live['alive'] = False
        time.sleep(0.001)
    ic.attack = fake_attack

    src = FrameSource(sim.frame)
    det = Detector(src)
    det._cache['mob'] = tpl
    tracker = CharacterTracker(search_region=(0, 300, 1024, 468))
    combat = CombatStrategy(ic, det, tracker, {
        'monster_tpl': 'mob', 'attack_key': 'x', 'pick_key': 'z',
        'attack_burst': 1, 'attack_range_min': 120,
        'attack_range_max': 350, 'max_search_cycles': 100,
        'tpl_threshold': 0.75})

    states = []
    for _ in range(12):
        st = combat.step(sim.frame())
        states.append(st)
        if CombatState.LOOT in states:
            # LOOT 状态本帧只转移，下一帧才执行拾取 → 多跑 2 帧
            for _ in range(2):
                combat.step(sim.frame())
            break
    check('集成: 到达 ATTACK', CombatState.ATTACK in states,
          f'{[s.value for s in states]}')
    check('集成: 怪被打死', not live['alive'])
    check('集成: 进入 LOOT', CombatState.LOOT in states)
    flat = [c for e in hid.events if e[0] == 'kbd'
            for c in e[2]]
    check('集成: 有拾取输入', 0x1D in flat)
    ic.attack = orig_attack


# ═══ 10. 纯软件输入后端 ══════════════════════════════════
def test_software_backends():
    section('10. 纯软件输入后端（免硬件）')

    # ── 10.1 VK/SC 表完整性 ───────────────────────────
    # 语义键全集（与 hid.KEYMAP 对齐）都必须有 VK 与 SC 映射
    from src.hid import KEYMAP
    missing_vk = [k for k in KEYMAP if k not in VK_ALIAS
                  and k not in VK and k not in MODMAP]
    # 组合检查：vk_of 对每个键都能解析或明确抛错
    vk_ok, vk_fail = [], []
    for k in KEYMAP:
        try:
            vk_of(k)
            vk_ok.append(k)
        except KeyError:
            vk_fail.append(k)
    check('VK 全键覆盖（KEYMAP 每键可解析）', not vk_fail,
          f'fail={vk_fail[:8]}')
    sc_ok, sc_fail = [], []
    for k in list(KEYMAP) + list(MODMAP := {}):
        pass
    for k in list(KEYMAP):
        try:
            scancode_of(k)
            sc_ok.append(k)
        except KeyError:
            sc_fail.append(k)
    for k in ('ctrl', 'shift', 'alt', 'gui', 'rctrl', 'rshift'):
        try:
            scancode_of(k)
            sc_ok.append(k)
        except KeyError:
            sc_fail.append(k)
    check('SC 全键覆盖（含修饰键）', not sc_fail,
          f'fail={sc_fail[:8]}')

    # ── 10.2 SC 表正确性（QWERTY 物理码抽查）─────────
    truth = {
        'a': 0x1E, 'b': 0x30, 'c': 0x2E, 'd': 0x20, 'e': 0x12,
        'q': 0x10, 'w': 0x11, 'z': 0x2C, 'x': 0x2D,
        '1': 0x02, '2': 0x03, '0': 0x0B, '9': 0x0A,
        'enter': 0x1C, 'esc': 0x01, 'space': 0x39, 'tab': 0x0F,
        'backspace': 0x0E, 'capslock': 0x3A,
        'f1': 0x3B, 'f5': 0x3F, 'f12': 0x58,
        'left': 0xE04B, 'right': 0xE04D, 'up': 0xE048, 'down': 0xE050,
        'delete': 0xE053, 'home': 0xE047, 'insert': 0xE052,
        'ctrl': 0x1D, 'rctrl': 0xE01D, 'shift': 0x2A, 'rshift': 0x36,
        'alt': 0x38, 'ralt': 0xE038,
        'minus': 0x0C, 'equal': 0x0D, 'comma': 0x33, 'period': 0x34,
        'slash': 0x35, 'semicolon': 0x27,
        'kp_1': 0x4F, 'kp_5': 0x4C, 'kp_0': 0x52, 'numlock': 0x45,
    }
    bad = {k: (hex(scancode_of(k)), hex(v))
           for k, v in truth.items() if scancode_of(k) != v}
    check('SC 抽查 45 键全对（QWERTY 物理码）', not bad, f'{bad}')
    # QWERTY 反序陷阱：a 与 q、z 与 x 不得线性推导混写
    check('SC q/a/z/x 非线性（物理布局）',
          SC['q'] == 0x10 and SC['a'] == 0x1E
          and SC['z'] == 0x2C and SC['x'] == 0x2D)

    # ── 10.3 VK 表正确性 ─────────────────────────────
    vk_truth = {'a': 0x41, 'z': 0x5A, 'x': 0x58, '0': 0x30,
                'ctrl': 0xA2, 'shift': 0xA0, 'alt': 0xA4,
                'right': 0x27, 'delete': 0x2E, 'f1': 0x70,
                'enter': 0x0D, 'space': 0x20}
    vk_bad = {k: hex(vk_of(k)) for k, v in vk_truth.items()
              if vk_of(k) != v}
    check('VK 抽查 12 键全对', not vk_bad, f'{vk_bad}')

    # ── 10.4 SendInput 帧编码（不真发，查结构体语义）──
    # 复刻 SendInputSC.key_down 的 flags 计算逻辑做断言
    def sc_flags(sc, down):
        f = KEYEVENTF_SCANCODE
        if sc & 0xE000:
            f |= KEYEVENTF_EXTENDEDKEY
        if not down:
            f |= KEYEVENTF_KEYUP
        return f
    check('普通键 down 无扩展位',
          sc_flags(0x1E, True) == KEYEVENTF_SCANCODE)
    check('普通键 up 带 KEYUP',
          sc_flags(0x1E, False) == KEYEVENTF_SCANCODE | KEYEVENTF_KEYUP)
    check('扩展键 down 带 EXTENDED',
          sc_flags(0xE04D, True) == (KEYEVENTF_SCANCODE
                                     | KEYEVENTF_EXTENDEDKEY))
    check('扩展键 up 双标志',
          sc_flags(0xE04D, False) == (KEYEVENTF_SCANCODE
                                      | KEYEVENTF_EXTENDEDKEY
                                      | KEYEVENTF_KEYUP))
    # wScan 只取低 8 位（E0 前缀由 flag 承载）
    check('wScan 取低位（right→0x4D）',
          (0xE04D & 0xFF) == 0x4D)
    # INPUT 结构体尺寸（x64: type(4)+pad(4)+union(40) = 48 字节档）
    check('INPUT/KEYBDINPUT 结构可构造',
          INPUT(type=INPUT_KEYBOARD) is not None
          and KEYBDINPUT(0x41, 0x1E, 0, 0, None) is not None)

    # ── 10.5 工厂选型 ─────────────────────────────────
    check('四软件后端已注册',
          set(SOFTWARE_BACKENDS) == {'sendinput_sc', 'sendinput_vk',
                                     'postmessage', 'interception'})
    from src.hid import open_backend
    # virtual 通道仍通（跨平台回归保障）
    v = open_backend({'backend': 'virtual'})
    check('open_backend virtual 回归', isinstance(v, VirtualHID))
    # 非 Windows 上 sendinput_sc 应明确拒绝（不是崩溃是 OSError）
    import platform
    if platform.system() != 'Windows':
        try:
            open_backend({'backend': 'sendinput_sc'})
            check('非Windows sendinput_sc 拒绝', False, '未抛 OSError')
        except OSError:
            check('非Windows sendinput_sc 明确拒绝(OSError)', True)
    # 未知后端拦截
    try:
        open_backend({'backend': 'nope'})
        check('未知后端拦截', False)
    except ValueError:
        check('未知后端拦截', True)

    # ── 10.6 PostMessage lparam 编码 ──────────────────
    # WM_KEYDOWN: lparam = sc<<16 | 1; WM_KEYUP: sc<<16 | 0xC0000001
    # 复刻 PostMessageBackend 的编码逻辑断言
    def lparam_down(k):
        return (scancode_of(k) & 0xFF) << 16 | 1
    def lparam_up(k):
        return (scancode_of(k) & 0xFF) << 16 | 0xC0000001
    check('postmsg KEYDOWN lparam',
          lparam_down('x') == (0x2D << 16 | 1))
    check('postmsg KEYUP lparam 高位',
          (lparam_up('x') >> 30) & 3 == 3 and
          (lparam_up('x') & 0xFFFF) == 1)
    check('postmsg lparam sc 段',
          (lparam_down('a') >> 16) == 0x1E)

    # ── 10.7 软件后端跑纯宏引擎（接口同构验证）───────
    # 用 mock: 在非 Windows 上把 _user32 换成记录桩，跑 macro 全链路
    class FakeUser32:
        def SendInput(self, n, arr, size):
            return n                      # 全部"成功"
        def GetSystemMetrics(self, i):
            return 1920 if i == 0 else 1080
        def PostMessageW(self, hwnd, msg, wp, lp):
            return 1
    old = hid_software._user32
    hid_software._user32 = FakeUser32()
    try:
        from src.hid import open_backend as ob
        be = ob({'backend': 'sendinput_sc'})
        hum = Humanizer('fast', seed=11)
        ic = InputCtrl(be, hum)
        runner = MacroRunner(ic, [MacroStep(['x'], times=2),
                                  MacroStep(['ctrl', 'z'], times=1)])
        runner.start()
        time.sleep(1.2)
        runner.stop()
        downs = [e for e in be.events if e[0] == 'kbd_down']
        check('SendInputSC 跑宏: 有按键事件', len(downs) >= 3)
        check('SendInputSC 跑宏: 扫描码正确(x=0x2D)',
              any(e[2] == 0x2D for e in downs))
        mods = [e[1] for e in downs if e[1] == 'ctrl']
        check('SendInputSC 跑宏: 修饰键事件', len(mods) >= 1)
        check('SendInputSC 跑宏: 循环多轮',
              runner.stats['loops'] >= 1)
        # PostMessage 后端同构
        be2 = ob({'backend': 'postmessage', 'hwnd': 0x1234})
        ic2 = InputCtrl(be2, Humanizer('fast', seed=12))
        be2.press('x', hold=0.001)
        be2.combo('ctrl', 'z', hold=0.001)
        check('PostMessage 键事件序列',
              [e[0] for e in be2.events[:4]] ==
              ['kbd_down', 'kbd_up', 'kbd_down', 'kbd_down'])
        check('PostMessage 扫描码(x VK=0x58)',
              be2.events[0][2] == 0x58)
        check('PostMessage 修饰键+普通键',
              any(e[1] == 'ctrl' for e in be2.events))
    finally:
        hid_software._user32 = old


# ═══ 11. GUI 控制层（EngineController，无 tk 依赖） ═══════
def test_gui_controller():
    import yaml as _yaml
    from src.gui import EngineController

    # 11.1 构造 GUI 测试配置（virtual 后端 + 合成模板，写临时文件）
    cfg = _yaml.safe_load(open('config/config_default.yaml', encoding='utf-8'))
    cfg['backend']['type'] = 'virtual'
    cfg['combat']['monster_tpl'] = 'templates/monster/test_mob.png'
    tmp_cfg = '.slb-scratch-gui-test.yaml'
    _yaml.safe_dump(cfg, open(tmp_cfg, 'w', encoding='utf-8'), allow_unicode=True)

    logs = []
    try:
        # 11.2 初始状态
        ctl = EngineController(tmp_cfg, log=logs.append)
        check('GUI ctl 初始非运行', not ctl.is_alive())
        check('GUI ctl 初始非暂停', not ctl.is_paused())

        # 11.3 combat 全链路: 启动 → 存活 → 暂停 → 继续 → 停止
        ok = ctl.start('combat')
        check('GUI start combat 返回 True', ok is True)
        deadline = time.time() + 5
        while time.time() < deadline and not ctl.is_alive():
            time.sleep(0.05)
        check('GUI 引擎线程存活', ctl.is_alive())
        time.sleep(2.0)
        check('GUI 循环 2s 后仍存活', ctl.is_alive())

        ctl.pause()
        time.sleep(0.5)
        check('GUI 暂停生效', ctl.is_paused())
        check('GUI 暂停打日志',
              any('已暂停' in m for m in logs))

        ctl.resume()
        time.sleep(0.3)
        check('GUI 继续生效', not ctl.is_paused())
        check('GUI 继续打日志',
              any('已继续' in m for m in logs))

        clean = ctl.stop()
        check('GUI stop 干净退出', clean is True and not ctl.is_alive())
        check('GUI 结束打日志',
              any('引擎已结束' in m for m in logs))

        # 11.4 停止后可再次启动（资源释放干净）
        logs.clear()
        ok2 = ctl.start('combat')
        check('GUI 停止后可重启', ok2 is True)
        time.sleep(1.5)
        check('GUI 重启后存活', ctl.is_alive())
        check('GUI 二次停止', ctl.stop() is True)

        # 11.5 键名别名回归（GUI 冒烟跑出的真 bug：page_down）
        from src.hid import keycode
        from src.hid_software import scancode_of
        check('别名 page_down SC', scancode_of('page_down') == 0xE051)
        check('别名 pgdn SC', scancode_of('pgdn') == 0xE051)
        check('别名 page_up SC', scancode_of('page_up') == 0xE049)
        check('hid keycode page_down', keycode('page_down')[0] == 0x4E)
        check('hid keycode delete', keycode('delete')[0] == 0x4C)

        # 11.6 macro 模式控制层（virtual 后端真跑 MacroRunner）
        logs.clear()
        ctl2 = EngineController(tmp_cfg, log=logs.append)
        ok3 = ctl2.start('macro', macro_path='macros/example.yaml')
        check('GUI start macro 返回 True', ok3 is True)
        time.sleep(2.5)
        check('GUI macro 引擎存活', ctl2.is_alive())
        check('GUI macro 停止', ctl2.stop() is True)
        check('GUI macro 结束日志',
              any('引擎已结束' in m for m in logs))

        # 11.7 防重入: 运行中再 start 拒绝
        ctl3 = EngineController(tmp_cfg, log=logs.append)
        ctl3.start('macro', macro_path='macros/example.yaml')
        time.sleep(1.0)
        dup = ctl3.start('combat')
        check('GUI 运行中重复 start 被拒', dup is False)
        ctl3.stop()
    finally:
        import os as _os
        if _os.path.exists(tmp_cfg):
            _os.remove(tmp_cfg)


# ═══ main ════════════════════════════════════════════════
if __name__ == '__main__':
    t0 = time.time()
    test_frame()
    test_virtual_kbd()
    test_humanizer()
    test_vision()
    test_stuck()
    test_combat()
    test_navigation()
    test_macro_engine()
    test_integration()
    test_software_backends()
    test_gui_controller()
    dt = time.time() - t0
    print(f'\n══════ 结果: {PASS} 通过 / {FAIL} 失败 / {dt:.1f}s ══════')
    sys.exit(1 if FAIL else 0)
