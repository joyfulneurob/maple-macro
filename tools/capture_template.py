# -*- coding: utf-8 -*-
"""
tools/capture_template.py — 模板截图工具：框选怪物/角色模板 → templates/
用法: python tools/capture_template.py
操作: 鼠标框选 → s 保存(输入名称) → q 退出
"""
import os
import sys

sys.path.insert(0, '.')

import cv2

from src.vision import Capture


def main(config_path='config/config_default.yaml', out_dir='templates'):
    import yaml
    with open(config_path, encoding='utf-8') as f:
        cfg = yaml.safe_load(f)
    wx, wy, ww, wh = cfg['game']['window']
    cap = Capture({'left': wx, 'top': wy, 'width': ww, 'height': wh})

    os.makedirs(out_dir, exist_ok=True)
    win = 'template_capture (s=save q=quit)'
    while True:
        frame = cap.frame()
        box = cv2.selectROI(win, frame, showCrosshair=True)
        cv2.destroyAllWindows()
        x, y, w, h = box
        if w == 0 or h == 0:
            continue
        tpl = frame[y:y + h, x:x + w]
        name = input('模板名称(直接回车放弃, q 退出): ').strip()
        if name == 'q':
            break
        if not name:
            continue
        path = os.path.join(out_dir, f'{name}.png')
        cv2.imwrite(path, tpl)
        print(f'[tpl] 已保存 {path} ({w}x{h})')


if __name__ == '__main__':
    main()
