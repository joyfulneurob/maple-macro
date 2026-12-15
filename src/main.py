# -*- coding: utf-8 -*-
"""
main.py — maple-macro 入口
模式:
  combat  原地战斗（默认）: 状态机循环清怪
  route   路线模式: 导航 + 遇怪中断
  macro   纯宏回放（无视觉）: macro_engine 兼容层
F1 暂停/继续  F2 截图  F12 退出
"""
import argparse
import sys
import time

import yaml

from src.hid import open_backend
from src.humanizer import Humanizer
from src.vision import (Capture, FrameSource, Detector, StuckDetector,
                        CharacterTracker)
from src.input_ctrl import InputCtrl
from src.combat import CombatStrategy, CombatState
from src.navigation import Navigation, load_route


def load_config(path):
    with open(path, encoding='utf-8') as f:
        return yaml.safe_load(f)


def build_env(cfg):
    """组装: 后端/输入/视觉/战斗。返回 env dict。"""
    be_cfg = cfg['backend']
    be_kind = be_cfg.get('type', 'virtual')

    # ── 游戏窗口定位：自动优先，手工兜底 ─────────────────
    hwnd = be_cfg.get('hwnd') or 0
    region = None
    if cfg['game'].get('auto_locate', True):
        try:
            from src.win32_target import locate_or_default
            hwnd, region, src_mode = locate_or_default(
                cfg['game'].get('window'))
            if region:
                print(f'[window] 自动定位客户区 {region} ({src_mode})')
        except Exception as e:
            print(f'[window] 自动定位不可用({e})，退回手工配置')
    if region is None:
        region = tuple(cfg['game']['window'])

    # ── 输入后端 ─────────────────────────────────────
    backend = open_backend({
        'backend': be_kind,
        'port': be_cfg.get('port'),
        'baud': be_cfg.get('baud', 9600),
        'screen_w': be_cfg.get('screen_w', 1920),
        'screen_h': be_cfg.get('screen_h', 1080),
        'hwnd': hwnd,
        'device_id': be_cfg.get('device_id', 1),
    })
    hum = Humanizer(cfg.get('profile', 'normal'))
    ic = InputCtrl(backend, hum)

    cap = Capture({'left': region[0], 'top': region[1],
                   'width': region[2], 'height': region[3]})
    det = Detector(cap)
    cc = cfg['char']
    sr = cc.get('search_region')
    tracker = CharacterTracker(
        search_region=tuple(sr) if sr else None,
        color=tuple(cc.get('color', (60, 60, 230))),
        tol=cc.get('tol', 60))
    stuck = StuckDetector(cfg['stuck']['samples'],
                          cfg['stuck'].get('pixel_diff', 25),
                          cfg['stuck'].get('motion_ratio', 0.001))
    combat = CombatStrategy(ic, det, tracker, dict(cfg['combat']))
    return {'backend': backend, 'ic': ic, 'cap': cap, 'det': det,
            'tracker': tracker, 'stuck': stuck, 'combat': combat,
            'window': region}


# ── 图色喝药（每轮 tick）────────────────────────────────────
class PotionWatcher:
    def __init__(self, det, potions_cfg, ic):
        self.det, self.ic = det, ic
        self.hps = [(p['roi'], tuple(p['color']), p['below'], p['key'])
                    for p in (potions_cfg or {}).values()]

    def tick(self, frame):
        from src.vision import Detector as D
        for roi, color, below, key in self.hps:
            if D.bar_ratio(frame, tuple(roi), color) < below:
                self.ic.potion(key)


# ── 运行时控制（F1/F2/F12）──────────────────────────────────
class Runtime:
    def __init__(self):
        self.paused = False
        self.stop = False

    def toggle(self):
        self.paused = not self.paused
        print(f'[runtime] {"暂停" if self.paused else "继续"}')

    def halt(self):
        self.stop = True
        print('[runtime] 停止')


def install_hotkeys(rt, cap, cfg):
    try:
        import keyboard
    except ImportError:
        print('[runtime] keyboard 库未装，F1/F12 热键不可用（pip install keyboard）')
        return
    import threading
    keyboard.add_hotkey('f1', rt.toggle)
    keyboard.add_hotkey('f2', lambda: cap.sct.shot(output='screenshot'))
    keyboard.add_hotkey('f12', rt.halt)
    threading.Thread(target=keyboard.wait, daemon=True).start()


# ── 主循环 ─────────────────────────────────────────────────
def run_combat(env, cfg, rt):
    combat, cap = env['combat'], env['cap']
    watcher = PotionWatcher(env['det'], cfg.get('potions'), env['ic'])
    frame = cap.frame()
    env['stuck'].set_baseline(frame)
    t0 = time.time()
    max_sec = cfg['safety']['max_hours'] * 3600
    while not rt.stop:
        if time.time() - t0 > max_sec:
            print(f'[safety] 达到 {cfg["safety"]["max_hours"]}h 上限，自动停止')
            break
        while rt.paused and not rt.stop:
            time.sleep(0.3)
        frame = cap.frame()
        watcher.tick(frame)
        if env['stuck'].tick(frame):
            print('[stuck] 画面无变化 → 自救跳')
            env['ic'].jump()
            time.sleep(2.0)
            continue
        state = combat.step(frame)
        if state == CombatState.IDLE:
            # 本平台没怪：小走位换点（防固定点挂机特征）
            d = 'right' if env['ic'].hum.rng.random() < 0.5 else 'left'
            env['ic'].wobble_walk(d, 1.2)
            time.sleep(env['ic'].hum.gap_time())
        afk = env['ic'].hum.should_afk()
        if afk:
            print(f'[human] 随机休息 {afk:.1f}s')
            time.sleep(afk)
    env['ic'].release_all()


def run_route(env, cfg, rt):
    nav_cfg = cfg.get('route')
    if not nav_cfg:
        print('route 模式需要 config route: 指向路线 JSON（用 tools/route_recorder 生成）')
        return
    route = load_route(nav_cfg)
    nav = Navigation(env['ic'], env['combat'], env['tracker'],
                     env['stuck'], route)
    nav.bind_frame_source(env['cap'])
    nav.run_forever(env['cap'], stop_flag=lambda: rt.stop)
    env['ic'].release_all()


# ── 纯宏兼容层（无视觉）────────────────────────────────────
def run_macro(cfg, macro_path):
    from src.macro_engine_compat import run_macro_yaml
    run_macro_yaml(cfg, macro_path)


def main():
    ap = argparse.ArgumentParser(description='maple-macro 冒险岛怀旧服挂机')
    ap.add_argument('mode', nargs='?', default='combat',
                    choices=['combat', 'route', 'macro', 'gui'])
    ap.add_argument('--config', default='config/config_default.yaml')
    ap.add_argument('--macro', help='macro 模式: YAML 宏路径')
    args = ap.parse_args()

    if args.mode == 'gui':
        from src.gui import gui_main
        gui_main(args.config if args.config != 'config/config_default.yaml'
                 else None)
        return

    cfg = load_config(args.config)
    if args.macro:
        cfg['backend']['macro_path'] = args.macro

    if args.mode == 'macro':
        run_macro(cfg, args.macro)
        return

    env = build_env(cfg)
    rt = Runtime()
    install_hotkeys(rt, env['cap'], cfg)

    print(f"[main] mode={args.mode} backend={cfg['backend']['type']} "
          f"window={env['window']} profile={cfg.get('profile')}")
    print('[main] F1 暂停/继续  F2 截图  F12 退出')
    try:
        if args.mode == 'combat':
            run_combat(env, cfg, rt)
        else:
            run_route(env, cfg, rt)
    finally:
        env['backend'].close()
    print(f"[main] 结束 stats={env['combat'].stats}")


if __name__ == '__main__':
    main()
