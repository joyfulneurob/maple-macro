# -*- coding: utf-8 -*-
"""
macro_engine.py — 宏引擎：按键序列回放 + 行为随机化 + 图色条件
依赖: ch9329.py, opencv-python, mss(可选, 截图)
角色: 对标"宏鼠标循环"的替代核心——但输入物理化 + 有图色反馈。
"""
import time
import random
import threading
import yaml

from src.ch9329 import CH9329, MOUSE_LEFT, KEYMAP

try:
    import cv2
    import numpy as np
    import mss
    HAS_CV = True
except ImportError:
    HAS_CV = False


# ═══ 第 1 部分 随机化层（防行为指纹）═════════════════════════

class Humanizer:
    """所有延迟必须过这一层，禁止裸 time.sleep 固定值。"""

    def __init__(self, profile='normal'):
        # profile: conservative(更拟人,更慢) / normal / fast(激进)
        p = {
            'conservative': {'press': (0.05, 0.11), 'gap': (0.35, 0.80),
                             'afk_every': (4, 9), 'afk_len': (4, 16)},
            'normal':       {'press': (0.04, 0.09), 'gap': (0.20, 0.50),
                             'afk_every': (5, 10), 'afk_len': (3, 15)},
            'fast':         {'press': (0.03, 0.06), 'gap': (0.12, 0.30),
                             'afk_every': (8, 15), 'afk_len': (2, 8)},
        }[profile]
        self.press, self.gap = p['press'], p['gap']
        self.afk_every, self.afk_len = p['afk_every'], p['afk_len']
        self._loop_count = 0
        self._next_afk = random.uniform(*self.afk_every)

    def press_time(self):
        return random.uniform(*self.press)

    def gap_time(self):
        return random.uniform(*self.gap)

    def should_afk(self):
        self._loop_count += 1
        if self._loop_count >= self._next_afk:
            self._loop_count = 0
            self._next_afk = random.uniform(*self.afk_every)
            return random.uniform(*self.afk_len)
        return 0.0


# ═══ 第 2 部分 图色条件层（HP/MP 喝药、卡死检测）══════════════

class Vision:
    """mss 截图 + 像素取色。够用即可——HP 血条百分比不需要模板匹配。"""

    def __init__(self, region=None):
        if not HAS_CV:
            raise RuntimeError('pip install opencv-python mss')
        self.sct = mss.mss()
        self.region = region          # dict(x, y, w, h) 游戏窗口区域

    def grab(self):
        mon = self.region or self.sct.monitors[1]
        img = np.array(self.sct.grab(mon))
        return img[:, :, :3]          # BGR

    def bar_ratio(self, roi: tuple, bar_color: tuple, tol: int = 40):
        """
        血条百分比: roi=(x,y,w,h) 窗口内坐标; bar_color=BGR;
        返回 0.0~1.0。条满→1.0, 条空→0.0
        """
        x, y, w, h = roi
        img = self.grab()[y:y + h, x:x + w]
        b, g, r = bar_color
        diff = np.abs(img.astype(int) - np.array([b, g, r]))
        mask = (diff[:, :, 0] < tol) & (diff[:, :, 1] < tol) & (diff[:, :, 2] < tol)
        cols = mask.sum(axis=0)       # 每列命中像素数
        filled = (cols > h * 0.3).sum()
        return filled / max(w, 1)

    def find_template(self, tpl_path: str, threshold=0.80):
        """模板匹配（卡死检测/找按钮用），返回中心坐标或 None"""
        tpl = cv2.imread(tpl_path)
        res = cv2.matchTemplate(self.grab(), tpl, cv2.TM_CCOEFF_NORMED)
        _, max_v, _, max_loc = cv2.minMaxLoc(res)
        if max_v < threshold:
            return None
        h, w = tpl.shape[:2]
        return (max_loc[0] + w // 2, max_loc[1] + h // 2)


# ═══ 第 3 部分 宏定义格式（YAML）═════════════════════════════
# macros/example.yaml
# name: 弩弓循环
# loop:
#   - keys: [x]                # 攻击键, 单发
#     times: 1
#   - keys: [z]                # 捡东西
#     times: 3
#   - keys: [left]             # 换方向
#     hold: 0.8
#   - keys: [ctrl, x]
#     times: 2
# conditions:
#   hp:
#     roi: [200, 40, 240, 12]  # 游戏窗口内 HP 条
#     color: [0, 0, 255]       # 红色 BGR
#     below: 0.5               # 低于 50% 触发
#     press: [delete]          # 喝药键
# mp:
#     roi: [200, 60, 240, 12]
#     color: [255, 0, 0]
#     below: 0.3
#     press: [page_down]
# ═══════════════════════════════════════════════════════════════

class MacroStep:
    __slots__ = ('keys', 'times', 'hold')

    def __init__(self, keys, times=1, hold=None):
        self.keys, self.times, self.hold = keys, times, hold


class MacroEngine:
    """主循环: 每轮先查条件(喝药), 再按序列回放, 随机 AFK 注入。"""

    def __init__(self, dev: CH9329, hum: Humanizer, vision: Vision = None,
                 steps=None, conditions=None):
        self.dev, self.hum, self.vis = dev, hum, vision
        self.steps = steps or []
        self.conditions = conditions or {}
        self.running = False
        self._thread = None
        self.stats = {'loops': 0, 'potions': 0, 'afk_sec': 0.0}

    # ── 条件检测（喝药）──────────────────────────────────
    def _check_conditions(self):
        for name, cond in self.conditions.items():
            try:
                ratio = self.vis.bar_ratio(cond['roi'], cond['color'])
            except Exception:
                continue
            if ratio < cond['below']:
                key = cond['press'][0]
                self.dev.press(key, hold=self.hum.press_time())
                self.stats['potions'] += 1
                time.sleep(self.hum.gap_time())

    # ── 单步执行 ─────────────────────────────────────────
    def _do_step(self, step: MacroStep):
        for _ in range(step.times):
            if len(step.keys) > 1:
                # 组合键
                for k in step.keys:
                    self.dev.key_down(k)
                time.sleep(step.hold or self.hum.press_time())
                for k in reversed(step.keys):
                    self.dev.key_up(k)
            else:
                hold = step.hold if step.hold else self.hum.press_time()
                self.dev.press(step.keys[0], hold=hold)
            time.sleep(self.hum.gap_time())

    # ── 主循环 ───────────────────────────────────────────
    def _run(self):
        while self.running:
            self._check_conditions()
            for step in self.steps:
                if not self.running:
                    break
                self._do_step(step)
            self.stats['loops'] += 1
            afk = self.hum.should_afk()
            if afk:
                time.sleep(afk)
                self.stats['afk_sec'] += afk

    def start(self):
        self.running = True
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self):
        self.running = False
        if self._thread:
            self._thread.join(timeout=3)
        self.dev.release_all()

    # ── 从 YAML 加载 ─────────────────────────────────────
    @classmethod
    def from_yaml(cls, dev, hum, vision, path):
        with open(path, encoding='utf-8') as f:
            cfg = yaml.safe_load(f)
        steps = [MacroStep(s['keys'], s.get('times', 1), s.get('hold'))
                 for s in cfg.get('loop', [])]
        return cls(dev, hum, vision, steps, cfg.get('conditions', {}))


# ═══ 第 4 部分 入口 ═══════════════════════════════════════════

def main():
    import argparse
    ap = argparse.ArgumentParser(description='冒险岛怀旧服宏引擎(CH9329)')
    ap.add_argument('--port', required=True, help='串口号, 如 COM3 / /dev/tty.usbserial-0001')
    ap.add_argument('--macro', required=True, help='宏定义 YAML 路径')
    ap.add_argument('--profile', default='normal',
                    choices=['conservative', 'normal', 'fast'])
    ap.add_argument('--no-vision', action='store_true', help='禁用图色(纯宏模式)')
    ap.add_argument('--window', help='游戏窗口区域 x,y,w,h（启用图色时必填）')
    args = ap.parse_args()

    dev = CH9329(args.port)
    hum = Humanizer(args.profile)
    vision = None
    if not args.no_vision:
        x, y, w, h = map(int, args.window.split(','))
        vision = Vision({'left': x, 'top': y, 'width': w, 'height': h})

    engine = MacroEngine.from_yaml(dev, hum, vision, args.macro)
    engine.start()
    print(f'[macro] 运行中 port={args.port} macro={args.macro} '
          f'profile={args.profile} | Ctrl+C 停止')
    try:
        while True:
            time.sleep(10)
            print(f"[macro] loops={engine.stats['loops']} "
                  f"potions={engine.stats['potions']} "
                  f"afk={engine.stats['afk_sec']:.0f}s")
    except KeyboardInterrupt:
        engine.stop()
        dev.close()
        print('[macro] 已停止, 所有按键释放')


if __name__ == '__main__':
    main()
