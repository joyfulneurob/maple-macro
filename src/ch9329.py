# -*- coding: utf-8 -*-
"""
ch9329.py — CH9329 串口转 USB HID 协议封装（沁恒 WCH CH9329/CH9329F）
协议帧: 帧头(57 AB) + 命令码 + 数据长度 + 数据 + 校验和(累加和低8位)
硬件接线见 hardware/WIRING.md
"""
import serial
import time

# ── 修饰键 bitmask ──────────────────────────────────────────
MOD_LCTRL, MOD_LSHIFT, MOD_LALT, MOD_LGUI = 0x01, 0x02, 0x04, 0x08
MOD_RCTRL, MOD_RSHIFT, MOD_RALT, MOD_RGUI = 0x10, 0x20, 0x40, 0x80

# ── HID Usage ID 键码表（CH9329 用标准 USB HID 键码）──────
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
    'ctrl': MOD_LCTRL, 'shift': MOD_LSHIFT, 'alt': MOD_LALT,
}

MOUSE_LEFT, MOUSE_RIGHT, MOUSE_MIDDLE = 0x01, 0x02, 0x04


def _frame(cmd: int, data: bytes) -> bytes:
    """组装 57 AB cmd len data checksum 帧"""
    ck = (cmd + len(data) + sum(data)) & 0xFF
    return bytes([0x57, 0xAB, cmd, len(data)]) + data + bytes([ck])


class CH9329:
    def __init__(self, port: str, baud: int = 9600):
        self.ser = serial.Serial(port, baud, timeout=0.5)
        self._mod = 0
        self._keys = [0] * 6

    # ── 内部：发送 8 字节键盘报告 ──────────────────────────
    def _kbd_report(self):
        data = bytes([self._mod, 0x00] + self._keys)
        self.ser.write(_frame(0x02, data))
        time.sleep(0.002)  # 串口节奏，防止丢帧

    # ── 键盘 API ───────────────────────────────────────────
    def key_down(self, key: str):
        code = KEYMAP[key.lower()]
        if code < 0x80:                      # 普通键入 slot
            for i in range(6):
                if self._keys[i] == 0:
                    self._keys[i] = code
                    break
        else:                                # 修饰键
            self._mod |= code
        self._kbd_report()

    def key_up(self, key: str):
        code = KEYMAP[key.lower()]
        if code < 0x80:
            for i in range(6):
                if self._keys[i] == code:
                    self._keys[i] = 0
        else:
            self._mod &= ~code
        self._kbd_report()

    def press(self, key: str, hold: float = 0.05):
        self.key_down(key)
        time.sleep(hold)
        self.key_up(key)

    def combo(self, *keys: str, hold: float = 0.05):
        """组合键：combo('ctrl','a')"""
        for k in keys:
            self.key_down(k)
        time.sleep(hold)
        for k in reversed(keys):
            self.key_up(k)

    def release_all(self):
        self._mod, self._keys = 0, [0] * 6
        self._kbd_report()

    # ── 鼠标 API（绝对坐标 0-4095 映射全屏）───────────────
    def mouse_abs(self, x: int, y: int, button: int = 0x00,
                  screen_w: int = 1920, screen_h: int = 1080):
        ax = int(x / screen_w * 4095) & 0x0FFF
        ay = int(y / screen_h * 4095) & 0x0FFF
        data = bytes([ax & 0xFF, ax >> 8, ay & 0xFF, ay >> 8, button])
        self.ser.write(_frame(0x05, data))

    def mouse_button_down(self, x, y, button=MOUSE_LEFT,
                          screen_w=1920, screen_h=1080):
        self.mouse_abs(x, y, button, screen_w, screen_h)

    def mouse_button_up(self, x, y,
                        screen_w=1920, screen_h=1080):
        self.mouse_abs(x, y, 0x00, screen_w, screen_h)

    def click(self, x, y, button=MOUSE_LEFT, hold=0.04,
              screen_w=1920, screen_h=1080):
        self.mouse_button_down(x, y, button, screen_w, screen_h)
        time.sleep(hold)
        self.mouse_button_up(x, y, screen_w, screen_h)

    def close(self):
        self.release_all()
        self.ser.close()


if __name__ == '__main__':
    # 自检：print hello + 屏幕中央点一下。运行前把光标放在记事本里。
    dev = CH9329('/dev/tty.usbserial-0001')   # ← 改成你的串口号
    for ch in 'hello':
        dev.press(ch)
    dev.click(960, 540)
    dev.close()
    print('OK: HID 报文已发出')
