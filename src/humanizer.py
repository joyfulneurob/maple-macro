# -*- coding: utf-8 -*-
"""
humanizer.py — 行为随机化层：所有延迟必须过这一层
三层防护：press/gap 随机 + 随机AFK注入 + 贝塞尔鼠标轨迹
"""
import math
import random
import time

PROFILES = {
    # (press_min, press_max, gap_min, gap_max, afk_every_min, afk_every_max,
    #  afk_len_min, afk_len_max)
    'conservative': (0.05, 0.11, 0.35, 0.80, 4, 9, 4, 16),
    'normal':       (0.04, 0.09, 0.20, 0.50, 5, 10, 3, 15),
    'fast':         (0.03, 0.06, 0.12, 0.30, 8, 15, 2, 8),
}


class Humanizer:
    def __init__(self, profile: str = 'normal', seed: int = None):
        p = PROFILES[profile]
        (self.p_min, self.p_max, self.g_min, self.g_max,
         self.ae_min, self.ae_max, self.al_min, self.al_max) = p
        self.rng = random.Random(seed)
        self._loops = 0
        self._next_afk = self.rng.uniform(self.ae_min, self.ae_max)
        self.total_afk = 0.0

    # ── 延迟采样 ─────────────────────────────────────
    def press_time(self) -> float:
        return self.rng.uniform(self.p_min, self.p_max)

    def gap_time(self) -> float:
        return self.rng.uniform(self.g_min, self.g_max)

    # ── AFK 注入 ─────────────────────────────────────
    def should_afk(self) -> float:
        """每轮调用一次；返回 0 表示本轮不休，>0 表示休息秒数。"""
        self._loops += 1
        if self._loops >= self._next_afk:
            self._loops = 0
            self._next_afk = self.rng.uniform(self.ae_min, self.ae_max)
            t = self.rng.uniform(self.al_min, self.al_max)
            self.total_afk += t
            return t
        return 0.0

    # ── 贝塞尔鼠标轨迹 ───────────────────────────────
    def bezier_path(self, p0, p1, n: int = 20):
        """三阶贝塞尔：起终点 + 两个随机控制点 → n 个途经点。"""
        c1 = (p0[0] + (p1[0] - p0[0]) * self.rng.uniform(0.1, 0.5)
              + self.rng.uniform(-60, 60),
              p0[1] + (p1[1] - p0[1]) * self.rng.uniform(0.1, 0.5)
              + self.rng.uniform(-60, 60))
        c2 = (p0[0] + (p1[0] - p0[0]) * self.rng.uniform(0.5, 0.9)
              + self.rng.uniform(-60, 60),
              p0[1] + (p1[1] - p0[1]) * self.rng.uniform(0.5, 0.9)
              + self.rng.uniform(-60, 60))
        pts = []
        for i in range(n + 1):
            t = i / n
            x = ((1 - t) ** 3 * p0[0] + 3 * (1 - t) ** 2 * t * c1[0]
                 + 3 * (1 - t) * t ** 2 * c2[0] + t ** 3 * p1[0])
            y = ((1 - t) ** 3 * p0[1] + 3 * (1 - t) ** 2 * t * c1[1]
                 + 3 * (1 - t) * t ** 2 * c2[1] + t ** 3 * p1[1])
            pts.append((int(x), int(y)))
        return pts

    # ── 摇摆走位（拾取时左右小晃）─────────────────────
    def wobble_x(self, center: int, amp: int = 30, n: int = 3):
        """返回 n 个在 center±amp 内的 x 偏移序列。"""
        return [int(center + self.rng.uniform(-amp, amp)) for _ in range(n)]
