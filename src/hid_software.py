# -*- coding: utf-8 -*-
"""
hid_software.py — 纯软件输入后端（无需买任何硬件）
四通道（按隐蔽性从高到低）:
  sendinput_sc  SendInput 扫描码模式（推荐默认）
  sendinput_vk  SendInput 虚拟键码模式（兼容降级）
  postmessage   PostMessage 后台模式（窗口可被遮挡, 但多数游戏不收）
  interception  Interception 驱动级（需装驱动, 可选, 未装时自动报错）
接口与 CH9329/VirtualHID 完全同构 → 上层零改动。
"""
import ctypes
import ctypes.wintypes as wt
import time

from src.hid import VirtualHID, MODMAP, KEYMAP

# ═══ 1. Win32 常量 ════════════════════════════════════════
INPUT_KEYBOARD = 1
INPUT_MOUSE = 0
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_SCANCODE = 0x0008
KEYEVENTF_EXTENDEDKEY = 0x0001
KEYEVENTF_UNICODE = 0x0004
MOUSEEVENTF_MOVE = 0x0001
MOUSEEVENTF_ABSOLUTE = 0x8000
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
MOUSEEVENTF_RIGHTDOWN = 0x0008
MOUSEEVENTF_RIGHTUP = 0x0010
MOUSEEVENTF_MIDDLEDOWN = 0x0020
MOUSEEVENTF_MIDDLEUP = 0x0040
SM_CXSCREEN = 0
SM_CYSCREEN = 1

# ── 虚拟键码表（我们的语义名 → Windows VK）─────────────
VK = {
    **{k: v for k, v in {  # 字母 = VK 码与 HID 码同序
        'a': 0x41, 'b': 0x42, 'c': 0x43, 'd': 0x44, 'e': 0x45,
        'f': 0x46, 'g': 0x47, 'h': 0x48, 'i': 0x49, 'j': 0x4A,
        'k': 0x4B, 'l': 0x4C, 'm': 0x4D, 'n': 0x4E, 'o': 0x4F,
        'p': 0x50, 'q': 0x51, 'r': 0x52, 's': 0x53, 't': 0x54,
        'u': 0x55, 'v': 0x56, 'w': 0x57, 'x': 0x58, 'y': 0x59,
        'z': 0x5A, '1': 0x31, '2': 0x32, '3': 0x33, '4': 0x34,
        '5': 0x35, '6': 0x36, '7': 0x37, '8': 0x38, '9': 0x39,
        '0': 0x30, 'space': 0x20, 'enter': 0x0D, 'esc': 0x1B,
        'backspace': 0x08, 'tab': 0x09, 'capslock': 0x14,
    }.items()},
    'lctrl': 0xA2, 'rctrl': 0xA3, 'lshift': 0xA0, 'rshift': 0xA1,
    'lalt': 0xA4, 'ralt': 0xA5, 'lgui': 0x5B, 'rgui': 0x5C,
    'f1': 0x70, 'f2': 0x71, 'f3': 0x72, 'f4': 0x73, 'f5': 0x74,
    'f6': 0x75, 'f7': 0x76, 'f8': 0x77, 'f9': 0x78, 'f10': 0x79,
    'f11': 0x7A, 'f12': 0x7B,
    'insert': 0x2D, 'home': 0x24, 'pageup': 0x21, 'delete': 0x2E,
    'end': 0x23, 'pagedown': 0x22, 'up': 0x26, 'down': 0x28,
    'left': 0x25, 'right': 0x27, 'numlock': 0x90,
    'kp_0': 0x60, 'kp_1': 0x61, 'kp_2': 0x62, 'kp_3': 0x63,
    'kp_4': 0x64, 'kp_5': 0x65, 'kp_6': 0x66, 'kp_7': 0x67,
    'kp_8': 0x68, 'kp_9': 0x69,
    'minus': 0xBD, 'equal': 0xBB, 'leftbracket': 0xDB,
    'rightbracket': 0xDD, 'backslash': 0xDC, 'semicolon': 0xBA,
    'quote': 0xDE, 'grave': 0xC0, 'comma': 0xBC, 'period': 0xBE,
    'slash': 0xBF,
}
# 语义别名 → VK 表里的规范名
VK_ALIAS = {'ctrl': 'lctrl', 'shift': 'lshift', 'alt': 'lalt',
            'gui': 'lgui',
            # 下划线写法别名（配置/宏里常见）
            'page_down': 'pagedown', 'page_up': 'pageup',
            'pgdn': 'pagedown', 'pgup': 'pageup',
            'caps_lock': 'capslock', 'num_lock': 'numlock',
            'scroll_lock': 'scrolllock', 'scrolllock': 'scrolllock'}

# ── HID Usage → Windows Set1 扫描码 ──────────────────────
# 关键事实：Set1 扫描码是 QWERTY 物理布局码，与 HID 码顺序不同，
# 不能用偏移推导——必须逐键写死。扩展键带 0xE000 前缀（用 flag 表达）。
SC = {
    # 数字行（物理 1..0）
    '1': 0x02, '2': 0x03, '3': 0x04, '4': 0x05, '5': 0x06,
    '6': 0x07, '7': 0x08, '8': 0x09, '9': 0x0A, '0': 0x0B,
    # QWERTY 第一行
    'q': 0x10, 'w': 0x11, 'e': 0x12, 'r': 0x13, 't': 0x14,
    'y': 0x15, 'u': 0x16, 'i': 0x17, 'o': 0x18, 'p': 0x19,
    # home 行
    'a': 0x1E, 's': 0x1F, 'd': 0x20, 'f': 0x21, 'g': 0x22,
    'h': 0x23, 'j': 0x24, 'k': 0x25, 'l': 0x26,
    # bottom 行
    'z': 0x2C, 'x': 0x2D, 'c': 0x2E, 'v': 0x2F, 'b': 0x30,
    'n': 0x31, 'm': 0x32,
    # 控制键
    'enter': 0x1C, 'esc': 0x01, 'backspace': 0x0E, 'tab': 0x0F,
    'space': 0x39, 'capslock': 0x3A,
    # F 区
    'f1': 0x3B, 'f2': 0x3C, 'f3': 0x3D, 'f4': 0x3E, 'f5': 0x3F,
    'f6': 0x40, 'f7': 0x41, 'f8': 0x42, 'f9': 0x43, 'f10': 0x44,
    'f11': 0x57, 'f12': 0x58,
    # 导航区（扩展键 E0 前缀）
    'insert': 0xE052, 'home': 0xE047, 'pageup': 0xE049,
    'delete': 0xE053, 'end': 0xE04F, 'pagedown': 0xE051,
    'up': 0xE048, 'down': 0xE050, 'left': 0xE04B, 'right': 0xE04D,
    # 修饰键
    'lctrl': 0x1D, 'rctrl': 0xE01D, 'lshift': 0x2A, 'rshift': 0x36,
    'lalt': 0x38, 'ralt': 0xE038, 'lgui': 0xE05B, 'rgui': 0xE05C,
    # 小键盘
    'numlock': 0x45,
    'kp_0': 0x52, 'kp_1': 0x4F, 'kp_2': 0x50, 'kp_3': 0x51,
    'kp_4': 0x4B, 'kp_5': 0x4C, 'kp_6': 0x4D, 'kp_7': 0x47,
    'kp_8': 0x48, 'kp_9': 0x49,
    # 符号
    'minus': 0x0C, 'equal': 0x0D, 'leftbracket': 0x1A,
    'rightbracket': 0x1B, 'backslash': 0x2B, 'semicolon': 0x27,
    'quote': 0x28, 'grave': 0x29, 'comma': 0x33, 'period': 0x34,
    'slash': 0x35,
}
# 修饰键语义名 → 扫描码
SC_MOD = {'ctrl': SC['lctrl'], 'shift': SC['lshift'],
          'alt': SC['lalt'], 'gui': SC['lgui'],
          'lctrl': SC['lctrl'], 'rctrl': SC['rctrl'],
          'lshift': SC['lshift'], 'rshift': SC['rshift'],
          'lalt': SC['lalt'], 'ralt': SC['ralt'],
          'lgui': SC['lgui'], 'rgui': SC['rgui']}


def vk_of(name: str) -> int:
    k = name.lower()
    k = VK_ALIAS.get(k, k)
    if k in VK:
        return VK[k]
    if k in MODMAP:                    # ctrl/shift/alt → 左版本
        return VK['l' + k]
    raise KeyError(f'no VK for {name}')


def scancode_of(name: str) -> int:
    k = name.lower()
    k = VK_ALIAS.get(k, k)
    if k in SC_MOD:
        return SC_MOD[k]
    if k in SC:
        return SC[k]
    raise KeyError(f'no scancode for {name}')


# ═══ 2. SendInput 结构定义 ════════════════════════════════
class KEYBDINPUT(ctypes.Structure):
    _fields_ = [('wVk', wt.WORD), ('wScan', wt.WORD),
                ('dwFlags', wt.DWORD), ('time', wt.DWORD),
                ('dwExtraInfo', ctypes.POINTER(wt.ULONG))]


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [('dx', wt.LONG), ('dy', wt.LONG),
                ('dwFlags', wt.DWORD), ('time', wt.DWORD),
                ('dwExtraInfo', ctypes.POINTER(wt.ULONG))]


class _INPUTunion(ctypes.Union):
    _fields_ = [('mi', MOUSEINPUT), ('ki', KEYBDINPUT),
                ('pad', ctypes.c_byte * 40)]


class INPUT(ctypes.Structure):
    _fields_ = [('type', wt.DWORD), ('union', _INPUTunion)]


_user32 = ctypes.windll.user32 if hasattr(ctypes, 'windll') else None


def send_input(*inputs):
    n = len(inputs)
    arr = (INPUT * n)(*inputs)
    ret = _user32.SendInput(n, arr, ctypes.sizeof(INPUT))
    if ret != n:
        raise OSError(f'SendInput failed: {ret}/{n}')


def screen_size():
    w = _user32.GetSystemMetrics(SM_CXSCREEN)
    h = _user32.GetSystemMetrics(SM_CYSCREEN)
    return w, h


# ═══ 3. 后端 A: SendInput 扫描码模式（默认）══════════════
class SendInputSC:
    """
    KEYEVENTF_SCANCODE: 系统按键分发按"硬件扫描码"路径走。
    DirectInput 游戏读 GetDeviceState/缓冲数据时能收到（VK 模式可能丢）。
    """
    NAME = 'sendinput_sc'
    NEEDS_HW = False

    def __init__(self, screen_w=None, screen_h=None):
        if _user32 is None:
            raise OSError('Windows only')
        self.sw, self.sh = screen_w, screen_h
        if not self.sw:
            self.sw, self.sh = screen_size()
        self.state = {'mod': 0, 'keys': [0] * 6}   # 兼容调试观测
        self.events = []                            # 回环记录（测试用）

    # 键盘 ──────────────────────────────────────────────
    def _sc_flags(self, sc: int, down: bool) -> int:
        flags = KEYEVENTF_SCANCODE
        if sc & 0xE000:                            # 扩展键
            flags |= KEYEVENTF_EXTENDEDKEY
        if not down:
            flags |= KEYEVENTF_KEYUP
        return flags

    def key_down(self, key: str):
        sc = scancode_of(key)
        i = INPUT(type=INPUT_KEYBOARD)
        i.union.ki = KEYBDINPUT(0, sc & 0xFF,
                                self._sc_flags(sc, True), 0, None)
        self.events.append(('kbd_down', key, sc))
        send_input(i)

    def key_up(self, key: str):
        sc = scancode_of(key)
        i = INPUT(type=INPUT_KEYBOARD)
        i.union.ki = KEYBDINPUT(0, sc & 0xFF,
                                self._sc_flags(sc, False), 0, None)
        self.events.append(('kbd_up', key, sc))
        send_input(i)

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
        for k in ('ctrl', 'shift', 'alt', 'gui'):
            self.key_up(k)

    # 鼠标（绝对坐标）───────────────────────────────────
    def mouse_abs(self, x: int, y: int, button: int = 0x00):
        nx = int(x * 65535 / max(self.sw - 1, 1))
        ny = int(y * 65535 / max(self.sh - 1, 1))
        flags = MOUSEEVENTF_MOVE | MOUSEEVENTF_ABSOLUTE
        btn_map = {0x01: (MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP),
                   0x02: (MOUSEEVENTF_RIGHTDOWN, MOUSEEVENTF_RIGHTUP),
                   0x04: (MOUSEEVENTF_MIDDLEDOWN, MOUSEEVENTF_MIDDLEUP)}
        if button in btn_map:
            down, up = btn_map[button]
            for f in (down, up):                   # 按下+抬起一次发完
                i = INPUT(type=INPUT_MOUSE)
                i.union.mi = MOUSEINPUT(nx, ny, 0, f | MOUSEEVENTF_ABSOLUTE
                                        | MOUSEEVENTF_MOVE, 0, None)
                send_input(i)
                time.sleep(0.01)
        else:                                      # 纯移动
            i = INPUT(type=INPUT_MOUSE)
            i.union.mi = MOUSEINPUT(nx, ny, 0, flags, 0, None)
            send_input(i)
        self.events.append(('mouse', x, y, button))
        self.last_mouse = (x, y, button)

    def click(self, x, y, button=0x01, hold=0.04):
        self.mouse_abs(x, y, button)
        time.sleep(hold)

    def close(self):
        self.release_all()

    def __repr__(self):
        return f'<SendInputSC {self.sw}x{self.sh} events={len(self.events)}>'


# ═══ 4. 后端 B: SendInput VK 模式（降级兼容）════════════
class SendInputVK(SendInputSC):
    NAME = 'sendinput_vk'

    def key_down(self, key: str):
        vk = vk_of(key)
        i = INPUT(type=INPUT_KEYBOARD)
        i.union.ki = KEYBDINPUT(vk, 0, 0, 0, None)
        self.events.append(('kbd_down', key, vk))
        send_input(i)

    def key_up(self, key: str):
        vk = vk_of(key)
        i = INPUT(type=INPUT_KEYBOARD)
        i.union.ki = KEYBDINPUT(vk, 0, KEYEVENTF_KEYUP, 0, None)
        self.events.append(('kbd_up', key, vk))
        send_input(i)


# ═══ 5. 后端 C: PostMessage 后台模式 ═════════════════════
class PostMessageBackend:
    """
    后台键盘: WM_KEYDOWN/UP 到指定 hwnd —— 窗口可被遮挡。
    注意: 多数 DirectInput 游戏不收消息级按键, 冒险岛实测为准。
    价值: 提供第二输入面（V2EX 案例里 joyToKey 的教训是模拟手柄
    也被抓, 说明消息级并非豁免, 但作为兼容通道保留）。
    """
    NAME = 'postmessage'
    NEEDS_HW = False

    def __init__(self, hwnd: int):
        self.hwnd = hwnd
        self.events = []
        self.last_mouse = None

    def key_down(self, key: str):
        vk = vk_of(key)
        lparam = (scancode_of(key) & 0xFF) << 16 | 1     # repeat=1
        _user32.PostMessageW(self.hwnd, 0x0100, vk, lparam)  # WM_KEYDOWN
        self.events.append(('kbd_down', key, vk))

    def key_up(self, key: str):
        vk = vk_of(key)
        lparam = (scancode_of(key) & 0xFF) << 16 | 0xC0000001
        _user32.PostMessageW(self.hwnd, 0x0101, vk, lparam)  # WM_KEYUP
        self.events.append(('kbd_up', key, vk))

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
        for k in ('ctrl', 'shift', 'alt', 'gui'):
            self.key_up(k)

    def mouse_abs(self, x: int, y: int, button: int = 0x00):
        lparam = y << 16 | (x & 0xFFFF)
        msgs = {0x01: (0x0201, 0x0202),      # LBUTTONDOWN/UP
                0x02: (0x0204, 0x0205),      # RIGHT
                0x04: (0x0207, 0x0208)}      # MIDDLE
        if button in msgs:
            down, up = msgs[button]
            wp = 0x0001 if button == 0x01 else 0x0002
            _user32.PostMessageW(self.hwnd, down, wp, lparam)
            time.sleep(0.02)
            _user32.PostMessageW(self.hwnd, up, 0, lparam)
        else:
            _user32.PostMessageW(self.hwnd, 0x0200, 0, lparam)  # WM_MOUSEMOVE
        self.events.append(('mouse', x, y, button))
        self.last_mouse = (x, y, button)

    def click(self, x, y, button=0x01, hold=0.04):
        self.mouse_abs(x, y, button)
        time.sleep(hold)

    def close(self):
        self.release_all()

    def __repr__(self):
        return f'<PostMessage hwnd={self.hwnd} events={len(self.events)}>'


# ═══ 6. 后端 D: Interception 驱动级（可选进阶）══════════
class InterceptionBackend:
    """
    Interception 驱动在内核插入键盘栈, 效果=真键盘优先级。
    需要单独安装驱动（闭源, 淘宝级方案常用）:
      install-service Driver  ->  https://github.com/oblitum/Interception
    未装驱动时构造抛错, 用户按 docs/SOFTWARE_INPUT.md §4 安装后启用。
    """
    NAME = 'interception'
    NEEDS_HW = False

    def __init__(self, device_id=1):
        try:
            import interception as ic   # pip install interception
        except ImportError:
            raise OSError(
                'Interception 未安装: pip install interception 并按 '
                'docs/SOFTWARE_INPUT.md §4 装驱动 (需管理员)')
        self.ctx = ic.auto_capture_devices(
            keyboard=True, mouse=False) if hasattr(ic, 'auto_capture_devices') \
            else None
        self.dev = device_id
        self.events = []
        self.last_mouse = None
        self._stroke_fn = ic.stroke

    def key_down(self, key: str):
        sc = scancode_of(key)
        stroke = self._stroke_fn(0, sc & 0xFF, 0)     # down
        self._send(stroke)
        self.events.append(('kbd_down', key, sc))

    def key_up(self, key: str):
        sc = scancode_of(key)
        stroke = self._stroke_fn(1, sc & 0xFF, 0)     # up
        self._send(stroke)
        self.events.append(('kbd_up', key, sc))

    def _send(self, stroke):
        import interception as ic
        ic.send(self.ctx, self.dev, stroke)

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
        pass

    def mouse_abs(self, x: int, y: int, button: int = 0x00):
        # Interception 用相对移动; 由 input_ctrl 的贝塞尔逐点驱动
        raise NotImplementedError(
            'Interception 鼠标用相对移动模式, 详见 docs/SOFTWARE_INPUT.md §5')

    def click(self, x, y, button=0x01, hold=0.04):
        raise NotImplementedError('同上')

    def close(self):
        pass


# ═══ 7. 工厂：注册进 hid.open_backend ════════════════════
# 注意：统一为「cfg dict → backend 实例」的工厂签名，与 hid.open_backend 对齐
SOFTWARE_BACKENDS = {
    'sendinput_sc': lambda cfg: SendInputSC(cfg.get('screen_w'),
                                            cfg.get('screen_h')),
    'sendinput_vk': lambda cfg: SendInputVK(cfg.get('screen_w'),
                                            cfg.get('screen_h')),
    'postmessage': lambda cfg: PostMessageBackend(cfg['hwnd']),
    'interception': lambda cfg: InterceptionBackend(cfg.get('device_id', 1)),
}


def open_software_backend(cfg: dict):
    kind = cfg.get('backend', 'sendinput_sc')
    if kind not in SOFTWARE_BACKENDS:
        raise ValueError(f'unknown software backend: {kind}')
    return SOFTWARE_BACKENDS[kind](cfg)
