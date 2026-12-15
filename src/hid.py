# -*- coding: utf-8 -*-
"""
hid.py — 统一输入后端：CH9329 串口 HID / VirtualHID(回环测试)
对外暴露统一接口 InputBackend:
    key_down/up/press/combo, mouse_abs/click, release_all, close
"""
import time
import random

# ── 修饰键 ─────────────────────────────────────────────────
MOD_LCTRL, MOD_LSHIFT, MOD_LALT, MOD_LGUI = 0x01, 0x02, 0x04, 0x08
MOD_RCTRL, MOD_RSHIFT, MOD_RALT, MOD_RGUI = 0x10, 0x20, 0x40, 0x80

MOUSE_LEFT, MOUSE_RIGHT, MOUSE_MIDDLE = 0x01, 0x02, 0x04

# ── HID Usage 键码表 ────────────────────────────────────────
KEYMAP = {
    'a': 0x04, 'b': 0x05, 'c': 0x06, 'd': 0x07, 'e': 0x08, 'f': 0x09,
    'g': 0x0A, 'h': 0x0B, 'i': 0x0C, 'j': 0x0D, 'k': 0x0E, 'l': 0x0F,
    'm': 0x10, 'n': 0x11, 'o': 0x12, 'p': 0x13, 'q': 0x14, 'r': 0x15,
    's': 0x16, 't': 0x17, 'u': 0x18, 'v': 0x19, 'w': 0x1A, 'x': 0x1B,
    'y': 0x1C, 'z': 0x1D,
    '1': 0x1E, '2': 0x1F, '3': 0x20, '4': 0x21, '5': 0x22,
    '6': 0x23, '7': 0x24, '8': 0x25, '9': 0x26, '0': 0x27,
    'enter': 0x28, 'esc': 0x29, 'backspace': 0x2A, 'tab': 0x2B,
    'space': 0x2C, 'minus': 0x2D, 'equal': 0x2E,
    'leftbracket': 0x2F, 'rightbracket': 0x30, 'backslash': 0x31,
    'semicolon': 0x33, 'quote': 0x34, 'grave': 0x35, 'comma': 0x36,
    'period': 0x37, 'slash': 0x38, 'capslock': 0x39,
    'f1': 0x3A, 'f2': 0x3B, 'f3': 0x3C, 'f4': 0x3D, 'f5': 0x3E,
    'f6': 0x3F, 'f7': 0x40, 'f8': 0x41, 'f9': 0x42, 'f10': 0x43,
    'f11': 0x44, 'f12': 0x45,
    'insert': 0x49, 'home': 0x4A, 'pageup': 0x4B,
    'delete': 0x4C, 'end': 0x4D, 'pagedown': 0x4E,
    'right': 0x4F, 'left': 0x50, 'down': 0x51, 'up': 0x52,
    'numlock': 0x53, 'kp_0': 0x62, 'kp_1': 0x59, 'kp_2': 0x5A,
    'kp_3': 0x5B, 'kp_4': 0x5C, 'kp_5': 0x5D, 'kp_6': 0x5E,
    'kp_7': 0x5F, 'kp_8': 0x60, 'kp_9': 0x61,
}
# 修饰键按名字单独映射（值即 bitmask，>0x80 段）
MODMAP = {
    'ctrl': MOD_LCTRL, 'lctrl': MOD_LCTRL, 'rctrl': MOD_RCTRL,
    'shift': MOD_LSHIFT, 'lshift': MOD_LSHIFT, 'rshift': MOD_RSHIFT,
    'alt': MOD_LALT, 'lalt': MOD_LALT, 'ralt': MOD_RALT,
    'gui': MOD_LGUI, 'lgui': MOD_LGUI, 'rgui': MOD_RGUI,
}

SCREEN_W, SCREEN_H = 1920, 1080


def keycode(name: str):
    """返回 (code, is_modifier)。未识别键抛 KeyError。"""
    k = name.lower()
    # 别名规范化：与 hid_software.VK_ALIAS 共用（page_down → pagedown 等）
    try:
        from src.hid_software import VK_ALIAS
        k = VK_ALIAS.get(k, k)
    except ImportError:
        pass
    if k in MODMAP:
        return MODMAP[k], True
    if k in KEYMAP:
        return KEYMAP[k], False
    raise KeyError(f'unknown key: {name}')


# ════════════════════════════════════════════════════════════
# 虚拟后端：无硬件时回环测试用，记录全部输入事件
# ════════════════════════════════════════════════════════════
class VirtualHID:
    """实现与 CH9329 完全相同的接口；事件写入 self.events 供断言。"""

    def __init__(self):
        self.events = []          # ('kbd', mod, keys) / ('mouse', x, y, btn)
        self.state = {'mod': 0, 'keys': [0] * 6}
        self.last_mouse = None

    # 内部 ──────────────────────────────────────────────
    def _kbd_report(self):
        self.events.append(('kbd', self.state['mod'], list(self.state['keys'])))

    # 键盘 ──────────────────────────────────────────────
    def key_down(self, key: str):
        code, is_mod = keycode(key)
        if is_mod:
            self.state['mod'] |= code
        else:
            for i in range(6):
                if self.state['keys'][i] == 0:
                    self.state['keys'][i] = code
                    break
            else:
                return  # 6 键 rollover 满，忽略
        self._kbd_report()

    def key_up(self, key: str):
        code, is_mod = keycode(key)
        if is_mod:
            self.state['mod'] &= ~code
        else:
            for i in range(6):
                if self.state['keys'][i] == code:
                    self.state['keys'][i] = 0
                    break
        self._kbd_report()

    def press(self, key: str, hold: float = 0.05):
        self.key_down(key)
        time.sleep(hold)
        self.key_up(key)

    def combo(self, *keys, hold: float = 0.05):
        for k in keys:
            self.key_down(k)
        time.sleep(hold)
        for k in reversed(keys):
            self.key_up(k)

    def release_all(self):
        self.state = {'mod': 0, 'keys': [0] * 6}
        self._kbd_report()

    # 鼠标 ──────────────────────────────────────────────
    def mouse_abs(self, x: int, y: int, button: int = 0x00):
        self.last_mouse = (x, y, button)
        self.events.append(('mouse', x, y, button))

    def click(self, x, y, button=MOUSE_LEFT, hold=0.04):
        self.mouse_abs(x, y, button)
        time.sleep(hold)
        self.mouse_abs(x, y, 0x00)

    def close(self):
        pass

    def __repr__(self):
        return f'<VirtualHID events={len(self.events)}>'


# ════════════════════════════════════════════════════════════
# CH9329 真实后端
# ════════════════════════════════════════════════════════════
def _frame(cmd: int, data: bytes) -> bytes:
    """57 AB cmd len data checksum(累加和低8位)"""
    ck = (cmd + len(data) + sum(data)) & 0xFF
    return bytes([0x57, 0xAB, cmd, len(data)]) + data + bytes([ck])


class CH9329:
    """串口→USB HID。游戏PC视角 = 一把真实 USB 键盘 + 鼠标。"""

    CMD_KBD = 0x02        # 键盘数据 8字节
    CMD_MOUSE_ABS = 0x05  # 鼠标绝对移动 5字节

    def __init__(self, port: str, baud: int = 9600,
                 screen_w: int = SCREEN_W, screen_h: int = SCREEN_H):
        import serial
        self.ser = serial.Serial(port, baud, timeout=0.5)
        self.screen_w, self.screen_h = screen_w, screen_h
        self.state = {'mod': 0, 'keys': [0] * 6}

    # 内部 ──────────────────────────────────────────────
    def _kbd_report(self):
        data = bytes([self.state['mod'], 0x00] + self.state['keys'])
        self.ser.write(_frame(self.CMD_KBD, data))
        time.sleep(0.003)           # 串口节奏防丢帧

    # 键盘（与 VirtualHID 同构）────────────────────────
    def key_down(self, key: str):
        code, is_mod = keycode(key)
        if is_mod:
            self.state['mod'] |= code
        else:
            for i in range(6):
                if self.state['keys'][i] == 0:
                    self.state['keys'][i] = code
                    break
            else:
                return
        self._kbd_report()

    def key_up(self, key: str):
        code, is_mod = keycode(key)
        if is_mod:
            self.state['mod'] &= ~code
        else:
            for i in range(6):
                if self.state['keys'][i] == code:
                    self.state['keys'][i] = 0
                    break
        self._kbd_report()

    def press(self, key: str, hold: float = 0.05):
        self.key_down(key)
        time.sleep(hold)
        self.key_up(key)

    def combo(self, *keys, hold: float = 0.05):
        for k in keys:
            self.key_down(k)
        time.sleep(hold)
        for k in reversed(keys):
            self.key_up(k)

    def release_all(self):
        self.state = {'mod': 0, 'keys': [0] * 6}
        self._kbd_report()

    # 鼠标（绝对坐标 0-4095 全屏）──────────────────────
    def mouse_abs(self, x: int, y: int, button: int = 0x00):
        ax = int(x / self.screen_w * 4095) & 0x0FFF
        ay = int(y / self.screen_h * 4095) & 0x0FFF
        data = bytes([ax & 0xFF, ax >> 8, ay & 0xFF, ay >> 8, button])
        self.ser.write(_frame(self.CMD_MOUSE_ABS, data))
        time.sleep(0.003)

    def click(self, x, y, button=MOUSE_LEFT, hold=0.04):
        self.mouse_abs(x, y, button)
        time.sleep(hold)
        self.mouse_abs(x, y, 0x00)

    def close(self):
        self.release_all()
        self.ser.close()

    def __repr__(self):
        return f'<CH9329 {self.ser.port}>'


def open_backend(cfg: dict):
    """按配置选择后端。cfg: backend=virtual/ch9329/软件后端"""
    kind = cfg.get('backend', 'virtual')
    if kind == 'virtual':
        return VirtualHID()
    if kind == 'ch9329':
        return CH9329(cfg['port'], cfg.get('baud', 9600),
                      cfg.get('screen_w', SCREEN_W),
                      cfg.get('screen_h', SCREEN_H))
    # 纯软件后端（免硬件）：sendinput_sc / sendinput_vk / postmessage / interception
    from src.hid_software import SOFTWARE_BACKENDS
    if kind in SOFTWARE_BACKENDS:
        return SOFTWARE_BACKENDS[kind](cfg)
    raise ValueError(f'unknown backend: {kind}')
