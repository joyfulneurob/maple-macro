# -*- coding: utf-8 -*-
"""
navigation.py — 视觉导航：航点驱动 + 遇怪中断 + 卡死自救
路线 JSON 由 route_recorder 生成，格式：
{
  "name": "火焰之地_巡环",
  "waypoints": [
    {"x": 210, "y": 300, "action": "walk"},
    {"x": 210, "y": 300, "action": "portal", "keys": ["up"], "wait": 1.5},
    {"x": 640, "y": 300, "action": "attack", "times": 5}
  ],
  "loop": true
}
坐标 = 游戏窗口内像素（角色定位法输出同一坐标系）。
"""
import json
import time

from src.combat import CombatState


class Navigation:
    def __init__(self, input_ctrl, combat, char_tracker, stuck,
                 route: dict, logger=None):
        self.ic = input_ctrl
        self.combat = combat
        self.tracker = char_tracker
        self.stuck = stuck
        self.route = route
        self.log = logger or (lambda *a, **k: None)
        self.wps = route['waypoints']
        self.loop = route.get('loop', True)
        self.stuck_jump_wait = route.get('stuck_jump_wait', 2.5)
        self.stats = {'rounds': 0, 'stuck_recoveries': 0}

    # ── 主循环 ───────────────────────────────────────
    def run_forever(self, frame_src, stop_flag=None):
        """frame_src: Capture/FrameSource（有 .frame()）。stop_flag: 可调用→bool。"""
        while not (stop_flag and stop_flag()):
            frame = frame_src.frame()
            self.stuck.set_baseline(frame)
            self._run_round(frame_src, stop_flag)
            self.stats['rounds'] += 1
            if not self.loop:
                break

    def _run_round(self, frame_src, stop_flag=None):
        for i, wp in enumerate(self.wps):
            if stop_flag and stop_flag():
                return
            self.log(f'nav: 航点 {i + 1}/{len(self.wps)} {wp["action"]}')
            self._goto(frame_src, wp, stop_flag)
            self._do_action(frame_src, wp, stop_flag)

    # ── 走到航点（实时定位，非盲时间轴）──────────────
    def _goto(self, frame_src, wp, stop_flag=None, timeout=10.0):
        t0 = time.time()
        while time.time() - t0 < timeout:
            if stop_flag and stop_flag():
                return
            frame = frame_src.frame()

            # 遇怪 → 中断行走，先清怪
            if self._interrupt_for_combat(frame):
                continue

            # 卡死自救
            if self.stuck.tick(frame):
                self._recover_from_stuck()
                continue

            me = self.tracker.locate(frame)
            if me is None:
                time.sleep(0.2)
                continue
            dx = wp['x'] - me[0]
            if abs(dx) <= 25:      # 到点（水平容差）
                return
            direction = 'right' if dx > 0 else 'left'
            self.ic.wobble_walk(direction, min(abs(dx) / 100 * 0.3, 0.8))

        self.log('nav: 航点超时，跳到下一个')

    # ── 航点动作 ─────────────────────────────────────
    def _do_action(self, frame_src, wp, stop_flag=None):
        act = wp.get('action', 'walk')
        if act == 'portal':
            for k in wp.get('keys', ['up']):
                self.ic.tap(k)
            time.sleep(wp.get('wait', 1.5))
        elif act == 'wait':
            time.sleep(wp.get('wait', 2.0))
        elif act == 'attack':
            frame = frame_src.frame()
            # 本地清怪直至无怪或超时
            t0 = time.time()
            while time.time() - t0 < wp.get('timeout', 30):
                if stop_flag and stop_flag():
                    return
                state = self.combat.step(frame)
                if state == CombatState.IDLE:
                    return
                frame = frame_src.frame()
        elif act == 'rope' or act == 'ladder':
            self.ic.tap('up')
            time.sleep(wp.get('wait', 1.2))
        # 'walk' 无附加动作

    # ── 遇怪中断 ─────────────────────────────────────
    def _interrupt_for_combat(self, frame) -> bool:
        """画面里有怪 → 暂停导航，战斗状态机接管一轮。"""
        mobs = self.combat.det.find_all(
            self.combat.monster_tpl,
            threshold=self.combat.tpl_threshold, frame=frame)
        if not mobs:
            return False
        t0 = time.time()
        while time.time() - t0 < 8:         # 单次中断最多 8 秒，防绕死
            state = self.combat.step(frame)
            if state == CombatState.IDLE:
                return True
            frame = self._regrab()
        return True

    def _regrab(self):
        # 由 main 注入的真实帧源（延迟绑定）
        if hasattr(self, '_frame_src_ref') and self._frame_src_ref:
            return self._frame_src_ref.frame()
        import numpy as np
        return np.zeros((90, 160, 3), dtype=np.uint8)

    def bind_frame_source(self, frame_src):
        self._frame_src_ref = frame_src

    # ── 卡死自救 ─────────────────────────────────────
    def _recover_from_stuck(self):
        self.stats['stuck_recoveries'] += 1
        self.log('nav: 卡死 → 跳一下 + 原地转向')
        self.ic.jump()
        time.sleep(self.stuck_jump_wait)
        self.ic.turn('right' if self.ic.hum.rng.random() < 0.5 else 'left')


def load_route(path: str) -> dict:
    with open(path, encoding='utf-8') as f:
        return json.load(f)
