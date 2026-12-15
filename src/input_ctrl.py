# -*- coding: utf-8 -*-
"""
input_ctrl.py — 行为控制器：把 Humanizer 随机化施加到 HID 后端之上
所有游戏内动作必须经过本层，禁止直接调 HID 后端。
"""
import time

from src.humanizer import Humanizer
from src.hid import MOUSE_LEFT


class InputCtrl:
    """随机化输入门面：按键/组合/走位/拾取/攻击。"""

    def __init__(self, backend, hum: Humanizer):
        self.bk = backend
        self.hum = hum

    # ── 基础按键（全部带随机时长）─────────────────────
    def tap(self, key: str, hold: float = None):
        hold = hold if hold is not None else self.hum.press_time()
        self.bk.press(key, hold=hold)

    def hold_key(self, key: str, dur: float):
        """按住 dur 秒（走方向键用，dur 本身可来自配置区间）。"""
        self.bk.key_down(key)
        time.sleep(dur)
        self.bk.key_up(key)

    def combo(self, *keys, hold: float = None):
        hold = hold if hold is not None else self.hum.press_time()
        self.bk.combo(*keys, hold=hold)

    # ── 战斗动作 ─────────────────────────────────────
    def attack(self, key: str, times: int = 1):
        """连击：每次按住随机时长，间隔随机。"""
        for _ in range(times):
            self.bk.press(key, hold=self.hum.press_time())
            time.sleep(self.hum.gap_time())

    def jump(self, key: str = 'alt'):
        self.tap(key)

    def potion(self, key: str):
        self.tap(key)
        time.sleep(self.hum.gap_time())

    # ── 走位（走 = 按方向键 dur 秒）────────────────────
    def walk(self, direction: str, dur: float):
        self.hold_key(direction, dur)

    def turn(self, direction: str):
        """原地转向：轻点方向键 40-90ms。"""
        self.tap(direction)

    def wobble_walk(self, direction: str, dur: float, splits: int = 3):
        """分段走：dur 拆成 splits 段，段间小停顿（拟人）。"""
        seg = dur / splits
        for _ in range(splits):
            self.hold_key(direction, seg)
            time.sleep(self.hum.rng.uniform(0.05, 0.15))

    # ── 拾取（走过去 + 左右晃 + 按拾取键）──────────────
    def loot(self, pick_key: str, splits: int = 3):
        """mxd_bot 同款：左右小晃动后按拾取键。"""
        dirs = ('right', 'left') if self.hum.rng.random() < 0.5 else ('left', 'right')
        for d in dirs:
            self.walk(d, self.hum.rng.uniform(0.15, 0.35))
        for _ in range(splits):
            self.tap(pick_key)
            time.sleep(self.hum.gap_time())

    # ── 鼠标（贝塞尔轨迹移动 + 点击）──────────────────
    def mouse_move(self, x: int, y: int):
        """沿贝塞尔曲线逐点输出绝对坐标。"""
        p0 = getattr(self.bk, 'last_mouse', None)
        p0 = (p0[0], p0[1]) if p0 else (960, 540)
        for (px, py) in self.hum.bezier_path(p0, (x, y), n=18):
            self.bk.mouse_abs(px, py, 0x00)
            time.sleep(0.006)

    def click(self, x: int, y: int, button=MOUSE_LEFT):
        self.mouse_move(x, y)
        hold = self.hum.press_time() + 0.02
        self.bk.click(x, y, button=button, hold=hold)

    # ── 安全收尾 ─────────────────────────────────────
    def release_all(self):
        self.bk.release_all()
