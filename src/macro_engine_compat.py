# -*- coding: utf-8 -*-
"""
macro_engine_compat.py — 纯宏回放兼容层（无视觉）
读取 YAML 宏（macros/*.yaml），经 Humanizer 随机化后输出到 HID 后端。
"""
import threading
import time

import yaml

from src.hid import open_backend
from src.humanizer import Humanizer
from src.input_ctrl import InputCtrl


class MacroStep:
    __slots__ = ('keys', 'times', 'hold')

    def __init__(self, keys, times=1, hold=None):
        self.keys, self.times, self.hold = keys, times, hold


class MacroRunner:
    def __init__(self, ic: InputCtrl, steps, conditions=None, vision=None):
        self.ic, self.steps = ic, steps
        self.conditions = conditions or {}
        self.vision = vision          # None = 纯宏无图色
        self.running = False
        self.paused = False
        self._th = None
        self.stats = {'loops': 0, 'potions': 0, 'afk_sec': 0.0}

    def pause(self):
        self.paused = True

    def resume(self):
        self.paused = False

    def _check_conditions(self):
        if not self.conditions or self.vision is None:
            return
        from src.vision import Detector
        frame = self.vision[0].frame()
        for name, cond in self.conditions.items():
            try:
                ratio = Detector.bar_ratio(frame, tuple(cond['roi']),
                                           tuple(cond['color']))
            except Exception:
                continue
            if ratio < cond['below']:
                self.ic.potion(cond['press'][0])
                self.stats['potions'] += 1

    def _do_step(self, step: MacroStep):
        for _ in range(step.times):
            if len(step.keys) > 1:
                self.ic.combo(*step.keys)
            else:
                hold = step.hold if step.hold else None
                self.ic.tap(step.keys[0], hold=hold)
            time.sleep(self.ic.hum.gap_time())

    def _run(self):
        while self.running:
            while self.paused and self.running:
                time.sleep(0.2)
            self._check_conditions()
            for step in self.steps:
                if not self.running:
                    break
                self._do_step(step)
            self.stats['loops'] += 1
            afk = self.ic.hum.should_afk()
            if afk:
                self.stats['afk_sec'] += afk
                time.sleep(afk)

    def start(self):
        self.running = True
        self._th = threading.Thread(target=self._run, daemon=True)
        self._th.start()

    def stop(self):
        self.running = False
        if self._th:
            self._th.join(timeout=3)
        self.ic.release_all()


def load_macro(path):
    with open(path, encoding='utf-8') as f:
        cfg = yaml.safe_load(f)
    steps = [MacroStep(s['keys'], s.get('times', 1), s.get('hold'))
             for s in cfg.get('loop', [])]
    return cfg.get('name', path), steps, cfg.get('conditions')


def run_macro_yaml(cfg, macro_path):
    be = cfg['backend']
    backend = open_backend({
        'backend': be.get('type', 'virtual'),
        'port': be.get('port'),
        'baud': be.get('baud', 9600),
        'screen_w': be.get('screen_w', 1920),
        'screen_h': be.get('screen_h', 1080),
    })
    hum = Humanizer(cfg.get('profile', 'normal'))
    ic = InputCtrl(backend, hum)
    name, steps, conditions = load_macro(macro_path)

    vision = None
    if conditions and cfg.get('game', {}).get('window'):
        from src.vision import Capture
        wx, wy, ww, wh = cfg['game']['window']
        vision = (Capture({'left': wx, 'top': wy, 'width': ww,
                           'height': wh}),)

    runner = MacroRunner(ic, steps, conditions, vision)
    runner.start()
    print(f'[macro] 运行中 name={name} steps={len(steps)} | Ctrl+C 停止')
    try:
        while True:
            time.sleep(10)
            print(f"[macro] loops={runner.stats['loops']} "
                  f"potions={runner.stats['potions']} "
                  f"afk={runner.stats['afk_sec']:.0f}s")
    except KeyboardInterrupt:
        runner.stop()
        backend.close()
        print('[macro] 已停止，所有按键释放')
