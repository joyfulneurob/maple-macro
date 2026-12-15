# -*- coding: utf-8 -*-
"""
vision.py — 截图与识别：怪物模板匹配 / 角色定位 / 血条比例 / 卡死检测
纯外置：mss 截图（同机）或采集卡帧（双机），不读内存。
"""
import time
import numpy as np
import cv2

try:
    import mss
    HAS_MSS = True
except ImportError:
    HAS_MSS = False


# ═══ 截图源 ═════════════════════════════════════════════════
class Capture:
    """同机 mss 截图。region 为游戏窗口 (x,y,w,h)。"""

    def __init__(self, region=None):
        if not HAS_MSS:
            raise RuntimeError('pip install mss')
        self.sct = mss.mss()
        self.region = region          # None = 全屏

    def frame(self) -> np.ndarray:
        mon = self.region or self.sct.monitors[1]
        img = np.array(self.sct.grab(mon))
        return img[:, :, :3]          # BGR


class FrameSource:
    """外部帧源（测试/双机采集卡推流）。实现 get() 返回 BGR ndarray。"""

    def __init__(self, getter):
        self._get = getter

    def frame(self):
        return self._get()


# ═══ 识别器 ═════════════════════════════════════════════════
class Detector:
    """模板匹配全家桶。模板图路径约定 templates/<类别>/<名>.png"""

    def __init__(self, frame_src):
        self.src = frame_src
        self._cache = {}             # path -> ndarray

    def _tpl(self, path):
        if path not in self._cache:
            t = cv2.imread(path, cv2.IMREAD_COLOR)
            if t is None:
                raise FileNotFoundError(f'template missing: {path}')
            self._cache[path] = t
        return self._cache[path]

    # ── 单模板最优匹配 ───────────────────────────────
    def find(self, tpl_path: str, threshold=0.80, frame=None):
        """返回 (x, y, score) 或 None。坐标为模板中心。"""
        img = frame if frame is not None else self.src.frame()
        tpl = self._tpl(tpl_path)
        res = cv2.matchTemplate(img, tpl, cv2.TM_CCOEFF_NORMED)
        _, max_v, _, max_loc = cv2.minMaxLoc(res)
        if max_v < threshold:
            return None
        h, w = tpl.shape[:2]
        return (max_loc[0] + w // 2, max_loc[1] + h // 2, float(max_v))

    # ── 多目标匹配（怪物群）────────────────────────────
    def find_all(self, tpl_path: str, threshold=0.78, frame=None,
                 nms=14):
        """返回 [(x, y, score)]，按分数降序。nms 去重半径像素。"""
        img = frame if frame is not None else self.src.frame()
        tpl = self._tpl(tpl_path)
        res = cv2.matchTemplate(img, tpl, cv2.TM_CCOEFF_NORMED)
        ys, xs = np.where(res >= threshold)
        cands = sorted(zip(xs, ys, res[ys, xs]), key=lambda t: -t[2])
        kept = []
        for x, y, s in cands:
            if all((x - kx) ** 2 + (y - ky) ** 2 > nms ** 2
                   for kx, ky, _ in kept):
                h, w = tpl.shape[:2]
                kept.append((int(x + w // 2), int(y + h // 2), float(s)))
        return kept

    # ── 血条比例 ─────────────────────────────────────
    @staticmethod
    def bar_ratio(frame, roi, bar_color, tol=40):
        """
        roi=(x,y,w,h) 帧内坐标; bar_color=BGR 元组。
        返回 0.0~1.0（条满→1）。
        """
        x, y, w, h = roi
        img = frame[y:y + h, x:x + w]
        if img.size == 0:
            return 1.0
        diff = np.abs(img.astype(int) - np.array(bar_color, dtype=int))
        mask = (diff[:, :, 0] < tol) & (diff[:, :, 1] < tol) & (diff[:, :, 2] < tol)
        cols = mask.sum(axis=0)
        filled = int((cols > h * 0.3).sum())
        return filled / max(w, 1)


# ═══ 卡死检测 ═══════════════════════════════════════════════
class StuckDetector:
    """
    连续 N 帧画面几乎不变 → 判定卡死。
    用灰度缩略图的均方差做帧差；必须先 set_baseline 再 tick。
    """

    # ── 帧差：按"变化像素占比"而非绝对均值（抗小物体/静态背景误判）──
    def __init__(self, samples=4, pixel_diff=25, motion_ratio=0.001):
        """
        samples: 连续无变化帧数阈值
        pixel_diff: 单像素灰度差超过该值才算"变化"
        motion_ratio: 相邻帧变化像素占比低于该值视为"无变化"
        连续 samples 帧两两都无变化 → 判定卡死。
        """
        self.samples = samples
        self.pixel_diff = pixel_diff
        self.motion_ratio = motion_ratio
        self._hist = []

    def _gray(self, frame):
        return cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

    def set_baseline(self, frame):
        self._hist = [self._gray(frame)]

    def tick(self, frame) -> bool:
        """推进一帧；返回 True = 判定卡死。"""
        g = self._gray(frame)
        self._hist.append(g)
        if len(self._hist) > self.samples:
            self._hist.pop(0)
        if len(self._hist) < self.samples:
            return False
        for i in range(1, len(self._hist)):
            d = cv2.absdiff(self._hist[i - 1], self._hist[i])
            ratio = float((d > self.pixel_diff).mean())
            if ratio >= self.motion_ratio:        # 有一帧动过 → 不算卡死
                return False
        return True


# ═══ 角色追踪（血条红条定位法）══════════════════════════════
class CharacterTracker:
    """
    冒险岛组队时头顶有红色血条（mxd_bot 同款方案）。
    在窗口下半区找红色横条 → 角色屏幕坐标。
    """

    def __init__(self, search_region=None, color=(60, 60, 230),
                 tol=60, min_w=18, max_w=80, min_h=4, max_h=20):
        self.region = search_region   # (x,y,w,h) 搜索区，None=整帧
        self.color, self.tol = color, tol
        self.dims = (min_w, max_w, min_h, max_h)

    def locate(self, frame):
        """返回 (x, y) 角色头顶红条中心或 None。"""
        if self.region:
            x, y, w, h = self.region
            sub = frame[y:y + h, x:x + w]
        else:
            sub = frame
        diff = np.abs(sub.astype(int) - np.array(self.color, dtype=int))
        mask = ((diff[:, :, 0] < self.tol) & (diff[:, :, 1] < self.tol)
                & (diff[:, :, 2] < self.tol)).astype(np.uint8) * 255
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL,
                                       cv2.CHAIN_APPROX_SIMPLE)
        min_w, max_w, min_h, max_h = self.dims
        best = None
        for c in contours:
            x2, y2, w2, h2 = cv2.boundingRect(c)
            if not (min_w <= w2 <= max_w and min_h <= h2 <= max_h):
                continue
            # 取最下方（角色在画面下方区域）且宽度合适的
            cand = (x2 + w2 // 2, y2 + h2 // 2)
            if best is None or cand[1] > best[1]:
                best = cand
        if best is None:
            return None
        if self.region:
            return (best[0] + self.region[0], best[1] + self.region[1])
        return best
