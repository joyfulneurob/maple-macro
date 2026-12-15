# -*- coding: utf-8 -*-
"""
tests/make_fixture.py — 生成合成测试帧（无游戏也能全链路自测）
画一张 1024x768 的"游戏画面"：
  - 角色红条（组队血条）在下半区
  - 3 只"怪物"（灰块+名字框）
  - HP/MP 条（左上）
  - 每帧怪物位置/血条长度按剧本动
"""
import os
import sys

import numpy as np
import cv2

sys.path.insert(0, '.')


def base_frame(char_x=512, mob_specs=None, hp=1.0, mp=1.0):
    """mob_specs: [(x, y), ...]"""
    frame = np.zeros((768, 1024, 3), dtype=np.uint8)
    frame[:] = (28, 28, 28)                      # 深灰背景 BGR

    # ── 角色本体（小人形）+ 头顶红条 ─────────────
    cv2.rectangle(frame, (char_x - 12, 500), (char_x + 12, 560),
                  (200, 160, 60), -1)            # 身体
    cv2.rectangle(frame, (char_x - 16, 484), (char_x + 16, 494),
                  (60, 60, 230), -1)             # 组队红条 ← tracker 目标
    cv2.rectangle(frame, (char_x - 6, 466), (char_x + 6, 484),
                  (170, 190, 235), -1)           # 头

    # ── 怪物（mxd_bot 同思路：名字标签 + 身体块）──
    # 名字条必须带纹理（纯色模板方差为0，TM_CCOEFF_NORMED 会得0分）
    for (mx, my) in (mob_specs or []):
        rng = np.random.RandomState(12345)     # 每只怪同图案 → 模板通用
        cv2.rectangle(frame, (mx - 18, my), (mx + 18, my + 36),
                      (90, 90, 200), -1)         # 紫身
        cv2.rectangle(frame, (mx - 20, my - 10), (mx + 20, my - 2),
                      (250, 250, 250), -1)       # 名字白条 ← 模板目标
        # 名字点阵（固定 seed → 每只怪相同图案，模板可稳定匹配全部怪）
        for _ in range(28):
            dx = rng.randint(-17, 18)
            dy = rng.randint(-9, 8)
            frame[my - 10 + dy, mx + dx] = (20, 20, 20)

    # ── HP / MP 条（左上）────────────────────────
    bx, by, bw, bh = 200, 40, 240, 12
    cv2.rectangle(frame, (bx, by), (bx + bw, by + bh), (40, 40, 40), -1)
    fill = int(bw * hp)
    if fill > 0:
        cv2.rectangle(frame, (bx, by), (bx + fill, by + bh),
                      (40, 40, 230), -1)         # HP 红
    by2 = 60
    cv2.rectangle(frame, (bx, by2), (bx + bw, by2 + bh), (40, 40, 40), -1)
    fill2 = int(bw * mp)
    if fill2 > 0:
        cv2.rectangle(frame, (bx, by2), (bx + fill2, by2 + bh),
                      (200, 60, 40), -1)         # MP 蓝
    return frame


def make_char_template():
    """截角色红条模板（tracker 不用模板，但 find_all 怪物模板需要）"""
    f = base_frame(char_x=512, mob_specs=[])
    return f[484:494, 496:528].copy()


def make_mob_template():
    """怪物名字白条模板"""
    f = base_frame(char_x=512, mob_specs=[(300, 300)])
    return f[290:298, 280:320].copy()


def install(cfg_dir='config', tpl_dir='templates/monster'):
    os.makedirs(tpl_dir, exist_ok=True)
    tpl = make_mob_template()
    path = os.path.join(tpl_dir, 'test_mob.png')
    cv2.imwrite(path, tpl)
    return path


if __name__ == '__main__':
    p = install()
    print('fixture template:', p)
