# -*- coding: utf-8 -*-
"""
win32_target.py — 游戏窗口自动定位（Windows）
FindWindow / 枚举找冒险岛窗口 → 返回客户区矩形喂给 Capture，
PostMessage 后端也能直接拿 hwnd。
非 Windows 平台全部安全降级（返回 None），不阻塞测试。
"""
import sys

IS_WIN = sys.platform == 'win32'

# 冒险岛客户端窗口类候选（经典端游 WndClass，实际以 SPY++ 实测为准）
WND_CLASSES = ['MapleStoryClass', 'MapleStory', 'MxdClient']
WND_TITLES = ['冒险岛', 'MapleStory', 'MapleStoryArtale']


def find_game_window():
    """返回 (hwnd, (x, y, w, h) 客户区) 或 (None, None)。"""
    if not IS_WIN:
        return None, None
    import ctypes
    import ctypes.wintypes as wt
    user32 = ctypes.windll.user32

    found = {}

    @ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND,
                        ctypes.POINTER(wt.LPARAM))
    def enum_proc(hwnd, lparam):
        length = user32.GetWindowTextLengthW(hwnd)
        if length == 0:
            return True
        buf = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buf, length + 1)
        title = buf.value
        cls = ctypes.create_unicode_buffer(256)
        user32.GetClassNameW(hwnd, cls, 256)
        # 标题或类名命中即候选
        if any(t in title for t in WND_TITLES) or \
                cls.value in WND_CLASSES:
            if user32.IsWindowVisible(hwnd):
                found['hwnd'] = hwnd
        return True

    user32.EnumWindows(enum_proc, 0)
    hwnd = found.get('hwnd')
    if not hwnd:
        return None, None

    # 客户区坐标（客户区≠窗口框，图色识别必须用客户区）
    class RECT(ctypes.Structure):
        _fields_ = [('left', wt.LONG), ('top', wt.LONG),
                    ('right', wt.LONG), ('bottom', wt.LONG)]

    pt = wt.POINT(0, 0)
    user32.ClientToScreen(hwnd, ctypes.byref(pt))
    rect = RECT()
    user32.GetClientRect(hwnd, ctypes.byref(rect))
    region = (pt.x, pt.y, rect.right - rect.left,
              rect.bottom - rect.top)
    return hwnd, region


def locate_or_default(region=None):
    """自动定位失败时退回手工配置的 region。"""
    hwnd, auto = find_game_window()
    if auto:
        return hwnd, auto, 'auto'
    return None, tuple(region) if region else None, 'manual'
