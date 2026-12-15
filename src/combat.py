# -*- coding: utf-8 -*-
"""
combat.py — 战斗状态机：SEARCH → APPROACH → ATTACK → RETREAT → LOOT
只处理左右水平距离（跨平台交给 navigation）。坐标均为游戏窗口内坐标。
"""
import time
import enum


class CombatState(enum.Enum):
    IDLE = 'idle'
    SEARCH = 'search'
    APPROACH = 'approach'
    ATTACK = 'attack'
    RETREAT = 'retreat'
    LOOT = 'loot'


class CombatStrategy:
    """
    参数（1920x1080 窗口参考值，可按分辨率改）：
      attack_range_min : 小于该距离后退（防撞）
      attack_range_max : 大于该距离靠近
      ideal_range      : 理想攻击距离
      loot_radius      : 走到距掉落物多近开始捡
    """

    def __init__(self, input_ctrl, detector, char_tracker,
                 config: dict, logger=None):
        self.ic = input_ctrl          # InputCtrl
        self.det = detector            # Detector
        self.tracker = char_tracker   # CharacterTracker
        self.log = logger or (lambda *a, **k: None)

        self.monster_tpl = config['monster_tpl']       # 模板路径
        self.attack_key = config.get('attack_key', 'x')
        self.pick_key = config.get('pick_key', 'z')
        self.attack_burst = config.get('attack_burst', 3)
        self.attack_range_min = config.get('attack_range_min', 120)
        self.attack_range_max = config.get('attack_range_max', 350)
        self.ideal_range = config.get('ideal_range', 220)
        self.loot_radius = config.get('loot_radius', 60)
        self.retreat_odds = config.get('retreat_odds', 0.3)   # 边退边打概率
        self.max_search_cycles = config.get('max_search_cycles', 15)
        self.tpl_threshold = config.get('tpl_threshold', 0.80)

        self.state = CombatState.IDLE
        self._search_cycles = 0
        self.stats = {'kills': 0, 'loots': 0, 'attacks': 0}

    # ── 工具 ─────────────────────────────────────────
    @staticmethod
    def _dist(a, b) -> int:
        return abs(a[0] - b[0])

    def _context(self, frame):
        """返回 (my_pos, nearest_monster)。任一缺失返回 (None, None)。"""
        me = self.tracker.locate(frame)
        if me is None:
            return None, None
        mobs = self.det.find_all(self.monster_tpl,
                                 threshold=self.tpl_threshold, frame=frame)
        if not mobs:
            return me, None
        nearest = min(mobs, key=lambda m: (m[0] - me[0]) ** 2)
        return me, nearest

    # ── 状态转移 ─────────────────────────────────────
    def step(self, frame) -> CombatState:
        """执行一个状态步。返回当前状态（便于外部观测/日志）。"""
        me, mob = self._context(frame)

        # 角色丢失：保护性待机，等下一帧
        if me is None:
            self.state = CombatState.SEARCH
            return self.state

        if self.state == CombatState.IDLE:
            self.state = CombatState.SEARCH

        if self.state == CombatState.SEARCH:
            self._search_cycles += 1
            if mob is None:
                if self._search_cycles >= self.max_search_cycles:
                    self.log('search: 本平台无怪, 交给路线模块')
                    return CombatState.IDLE     # 通知外层换点
                # 没怪：小幅度转向扫一眼
                self.ic.turn('right' if self.ic.hum.rng.random() < 0.5 else 'left')
            else:
                self._search_cycles = 0
                self.state = CombatState.APPROACH

        elif self.state == CombatState.APPROACH:
            if mob is None:
                self.state = CombatState.SEARCH
            else:
                d = self._dist(me, mob)
                if d <= self.attack_range_max:
                    self.state = CombatState.ATTACK
                else:
                    direction = 'right' if mob[0] > me[0] else 'left'
                    self.ic.wobble_walk(direction, self._approach_dur(d))

        elif self.state == CombatState.ATTACK:
            if mob is None:
                self.state = CombatState.LOOT   # 怪没了 → 捡东西
            else:
                d = self._dist(me, mob)
                if d < self.attack_range_min:
                    self.state = CombatState.RETREAT
                elif d > self.attack_range_max:
                    self.state = CombatState.APPROACH
                else:
                    direction = 'right' if mob[0] > me[0] else 'left'
                    self.ic.turn(direction)
                    self.ic.attack(self.attack_key, times=self.attack_burst)
                    self.stats['attacks'] += 1

        elif self.state == CombatState.RETREAT:
            if mob is None:
                self.state = CombatState.LOOT
            else:
                d = self._dist(me, mob)
                away = 'left' if mob[0] > me[0] else 'right'
                if self.ic.hum.rng.random() < self.retreat_odds:
                    self.ic.turn(away)         # 边退边打
                    self.ic.attack(self.attack_key, times=1)
                else:
                    self.ic.wobble_walk(away, self._approach_dur(d))
                if d >= self.ideal_range:
                    self.state = CombatState.ATTACK

        elif self.state == CombatState.LOOT:
            self.ic.loot(self.pick_key)
            self.stats['loots'] += 1
            self.state = CombatState.SEARCH

        return self.state

    def _approach_dur(self, dist: int) -> float:
        """按距离估算走几秒：地图上 100px ≈ 0.3s（可调）。"""
        return min(max(dist / 100 * 0.3, 0.2), 1.5)

    # ── 复位 ─────────────────────────────────────────
    def reset(self):
        self._search_cycles = 0
        self.state = CombatState.IDLE
