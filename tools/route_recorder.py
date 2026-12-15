# -*- coding: utf-8 -*-
"""
tools/route_recorder.py — 路线录制器
录制：0.5s 采样角色位置自动记航点；F9=传送门/爬绳点，F10=等待点，
F11=攻击点，Enter=保存结束。产出 routes/<name>.json
"""
import json
import sys
import time

sys.path.insert(0, '.')

from src.vision import Capture, CharacterTracker
from src.hid import VirtualHID
from src.input_ctrl import InputCtrl
from src.humanizer import Humanizer


def record(name: str, config_path='config/config_default.yaml',
           out_dir='routes'):
    import yaml
    import os
    with open(config_path, encoding='utf-8') as f:
        cfg = yaml.safe_load(f)
    wx, wy, ww, wh = cfg['game']['window']
    cap = Capture({'left': wx, 'top': wy, 'width': ww, 'height': wh})
    cc = cfg['char']
    sr = cc.get('search_region')
    tracker = CharacterTracker(
        search_region=tuple(sr) if sr else None,
        color=tuple(cc.get('color', (60, 60, 230))),
        tol=cc.get('tol', 60))

    try:
        import keyboard
        HAS_KB = True
    except ImportError:
        HAS_KB = False
        print('[rec] 未装 keyboard 库，改用手动标记模式（数字键在终端输入）')

    wps = []
    marks = []

    def add_mark(action, extra=None):
        w = dict(last_pos) if last_pos else {'x': 0, 'y': 0}
        w['action'] = action
        if extra:
            w.update(extra)
        wps.append(w)
        print(f'[rec] + {action} @ ({w["x"]},{w["y"]})')

    if HAS_KB:
        keyboard.add_hotkey('f9', lambda: add_mark('portal', {'keys': ['up'], 'wait': 1.5}))
        keyboard.add_hotkey('f10', lambda: add_mark('wait', {'wait': 2.0}))
        keyboard.add_hotkey('f11', lambda: add_mark('attack', {'times': 5}))
        import threading
        threading.Thread(target=keyboard.wait, daemon=True).start()
        print('[rec] F9=传送门/绳 F10=等待 F11=攻击点 | Ctrl+C 结束并保存')

    last_pos = None
    t0 = time.time()
    try:
        while True:
            me = tracker.locate(cap.frame())
            if me:
                last_pos = {'x': me[0], 'y': me[1]}
                # 每 0.5s 自动落一个 walk 航点（相邻 >40px 才记，防密）
                if (not wps or wps[-1].get('action') != 'walk'
                        or abs(wps[-1]['x'] - me[0]) > 40):
                    wps.append({'x': me[0], 'y': me[1], 'action': 'walk'})
            time.sleep(0.5)
    except KeyboardInterrupt:
        pass

    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, f'{name}.json')
    route = {'name': name, 'waypoints': wps, 'loop': True}
    with open(out, 'w', encoding='utf-8') as f:
        json.dump(route, f, ensure_ascii=False, indent=2)
    print(f'[rec] 已保存 {len(wps)} 航点 → {out}')


if __name__ == '__main__':
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument('name', help='路线名, 如 火焰之地_巡环')
    ap.add_argument('--config', default='config/config_default.yaml')
    args = ap.parse_args()
    record(args.name, args.config)
