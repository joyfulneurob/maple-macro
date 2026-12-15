# -*- coding: utf-8 -*-
"""
gui.py — maple-macro 可点击图形界面（tkinter）
三层结构（tk 部分可被整体跳过，逻辑层可独立测试）:
  EngineController  引擎控制层: 子线程跑 combat/route/macro，queue 回传日志
  build_gui()       界面层: 按钮点击 → 控制层；queue → 日志框
  gui_main()        入口: 读配置 → 建窗 → mainloop
启动: python -m src.main gui   （或 python -m src.gui）
"""
import os
import queue
import sys
import threading
import time

import yaml

import src.main as cli

CONFIG_DIR = 'config'
MACROS_DIR = 'macros'


def _resource_root():
    """三态资源根（本地直接安装核心）:
    ① 冻结 exe 同目录有 config/ → 用它（用户可改配置/宏/模板，覆盖内嵌默认）
    ② 无外置 config → 用 PyInstaller 解包目录 sys._MEIPASS（--add-data 内嵌资源）
    ③ 源码运行 → 当前目录（python -m src.main gui 在项目根跑）
    """
    if getattr(sys, 'frozen', False):
        exe_dir = os.path.dirname(os.path.abspath(sys.executable))
        if os.path.isdir(os.path.join(exe_dir, CONFIG_DIR)):
            return exe_dir
        base = getattr(sys, '_MEIPASS', exe_dir)
        if os.path.isdir(os.path.join(base, CONFIG_DIR)):
            return base
        return exe_dir
    return os.getcwd()


# ── 第 1 层 引擎控制（无 tk 依赖，单元测试直达） ───────────
class EngineController:
    """后台线程跑引擎主循环；GUI 只调 start/pause/resume/stop。"""

    def __init__(self, config_path, log=None):
        self.config_path = config_path
        self.log = log or (lambda msg: print(msg, flush=True))
        self.thread = None
        self.stopped = threading.Event()   # 整个引擎结束
        self.paused = threading.Event()    # set = 暂停
        self._env = None
        self._runner = None
        self._rt = None

    # -- 状态查询（按钮 enable/disable 依据） --
    def is_alive(self):
        return self.thread is not None and self.thread.is_alive()

    def is_paused(self):
        return self.paused.is_set()

    # -- 主入口: mode ∈ combat / route / macro --
    def start(self, mode, macro_path=None):
        if self.is_alive():
            self.log('[gui] 引擎已在运行，先停止再启动')
            return False
        self.stopped.clear()
        self.paused.clear()
        self.thread = threading.Thread(
            target=self._work, args=(mode, macro_path),
            name='maple-engine', daemon=True)
        self.thread.start()
        return True

    def pause(self):
        self.paused.set()
        if self._runner is not None:
            self._runner.pause()
        if self._rt is not None:
            self._rt.paused = True
        self.log('[runtime] 已暂停（引擎循环挂起）')

    def resume(self):
        self.paused.clear()
        if self._runner is not None:
            self._runner.resume()
        if self._rt is not None:
            self._rt.paused = False
        self.log('[runtime] 已继续')

    def stop(self):
        self.stopped.set()
        self.paused.clear()
        if self._runner is not None:
            self._runner.stop()          # running=False + release_all
        if self._rt is not None:
            self._rt.halt()              # stop=True
        if self.is_alive():
            self.thread.join(timeout=5)
        if self.is_alive():
            self.log('[gui] 引擎线程 5s 未退出（可能在长 sleep），进程退出时随 daemon 终结')
        self._teardown()
        return not self.is_alive()

    # -- 后备: 安全退出（强制断链） --
    def hard_stop(self):
        self.stopped.set()
        if self._env and self._env.get('ic'):
            try:
                self._env['ic'].release_all()
            except Exception:
                pass
        if self._runner is not None:
            self._runner.running = False
        if self._rt is not None:
            self._rt.stop = True
        if self.is_alive():
            self.thread.join(timeout=3)

    def _teardown(self):
        be = self._env and self._env.get('backend')
        if be:
            try:
                be.close()
            except Exception:
                pass
        self._env = None
        self._runner = None
        self._rt = None

    # -- 线程主体 --
    def _work(self, mode, macro_path):
        self.log(f'[gui] 引擎启动 mode={mode}')
        try:
            cfg = cli.load_config(self.config_path)
        except Exception as e:
            self.log(f'[gui] 配置读取失败: {e}')
            return
        try:
            if mode == 'macro':
                self._work_macro(cfg, macro_path)
            else:
                self._work_vision(cfg, mode)
        except Exception as e:
            self.log(f'[gui] 引擎异常: {type(e).__name__}: {e}')
        finally:
            self.log('[gui] 引擎已结束')
            self._teardown()

    def _work_macro(self, cfg, macro_path):
        from src.hid import open_backend
        from src.humanizer import Humanizer
        from src.input_ctrl import InputCtrl
        from src.macro_engine_compat import MacroRunner, load_macro
        from src.vision import Capture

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
            wx, wy, ww, wh = cfg['game']['window']
            vision = (Capture({'left': wx, 'top': wy,
                               'width': ww, 'height': wh}),)
        runner = MacroRunner(ic, steps, conditions, vision)
        self._runner = runner
        runner.start()
        self.log(f'[macro] 运行中 name={name} steps={len(steps)}')
        while not self.stopped.is_set() and runner.running:
            time.sleep(0.5)
        runner.stop()
        backend.close()
        self.log(f"[macro] 停止 loops={runner.stats['loops']} "
                 f"potions={runner.stats['potions']}")

    def _work_vision(self, cfg, mode):
        env = cli.build_env(cfg)
        self._env = env
        rt = cli.Runtime()
        rt.paused = self.paused.is_set()
        self._rt = rt
        watcher = cli.PotionWatcher(env['det'], cfg.get('potions'), env['ic'])
        frame = env['cap'].frame()
        env['stuck'].set_baseline(frame)
        t0 = time.time()
        max_sec = cfg['safety'].get('max_hours', 6) * 3600
        self.log(f"[gui] mode={mode} backend={cfg['backend']['type']} "
                 f"window={env['window']}")
        # 主循环与 cli.run_combat 同构 + 停止信号
        from src.combat import CombatState
        while not rt.stop and not self.stopped.is_set():
            if time.time() - t0 > max_sec:
                self.log(f"[safety] 达到 {max_sec/3600:.0f}h 上限，自动停止")
                break
            while rt.paused and not rt.stop and not self.stopped.is_set():
                time.sleep(0.3)
            frame = env['cap'].frame()
            watcher.tick(frame)
            if env['stuck'].tick(frame):
                self.log('[stuck] 画面无变化 → 自救跳')
                env['ic'].jump()
                time.sleep(2.0)
                continue
            state = env['combat'].step(frame)
            if state == CombatState.IDLE:
                d = 'right' if env['ic'].hum.rng.random() < 0.5 else 'left'
                env['ic'].wobble_walk(d, 1.2)
                time.sleep(env['ic'].hum.gap_time())
            afk = env['ic'].hum.should_afk()
            if afk:
                self.log(f'[human] 随机休息 {afk:.1f}s')
                time.sleep(afk)
        env['ic'].release_all()
        self.log(f"[combat] 结束 stats={env['combat'].stats}")
        if mode == 'route':
            self.log('[gui] 路线模式请用 combat 界面或 CLI route（见 USAGE §4.3）')


# ── 第 2 层 界面（tk 部分整体可独立） ─────────────────────
def build_gui(root, config_path, macro_files):
    import tkinter as tk
    from tkinter import ttk, scrolledtext

    q = queue.Queue()
    ctl = EngineController(config_path, log=lambda m: q.put(m))

    root.title('maple-macro 挂机控制台')
    root.geometry('620x470')
    root.minsize(560, 420)

    top = ttk.Frame(root, padding=8)
    top.pack(fill='x')
    ttk.Label(top, text='模式:').pack(side='left')
    mode = tk.StringVar(value='combat')
    for text, val in (('原地战斗', 'combat'), ('纯宏回放', 'macro')):
        ttk.Radiobutton(top, text=text, value=val,
                        variable=mode).pack(side='left', padx=6)

    mid = ttk.Frame(root, padding=(8, 0))
    mid.pack(fill='x')
    ttk.Label(mid, text='宏文件:').pack(side='left')
    macro_box = ttk.Combobox(mid, textvariable=tk.StringVar(),
                             values=macro_files, state='readonly',
                             width=28)
    if macro_files:
        macro_box.current(0)
    macro_box.pack(side='left', padx=6)

    btns = ttk.Frame(root, padding=8)
    btns.pack(fill='x')
    b_start = ttk.Button(btns, text='▶ 启动')
    b_pause = ttk.Button(btns, text='⏸ 暂停', state='disabled')
    b_stop = ttk.Button(btns, text='■ 停止', state='disabled')
    b_exit = ttk.Button(btns, text='退出程序')
    b_start.pack(side='left', padx=4)
    b_pause.pack(side='left', padx=4)
    b_stop.pack(side='left', padx=4)
    b_exit.pack(side='right', padx=4)

    log = scrolledtext.ScrolledText(root, height=18, state='disabled',
                                    font=('Menlo', 11))
    log.pack(fill='both', expand=True, padx=8, pady=6)
    log.tag_config('err', foreground='#c62828')

    # -- 按钮状态机 --
    def refresh():
        alive = ctl.is_alive()
        b_start['state'] = 'disabled' if alive else 'normal'
        b_pause['state'] = 'normal' if alive else 'disabled'
        b_stop['state'] = 'normal' if alive else 'disabled'
        b_pause['text'] = '▶ 继续' if ctl.is_paused() else '⏸ 暂停'
        root.after(200, refresh)

    def on_start():
        m = mode.get()
        mp = None
        if m == 'macro':
            mp = macro_box.get()
            if not mp:
                q.put('[gui] 请先在 macros/ 放 YAML 宏（见 macros/example.yaml）')
                return
            mp = os.path.join(MACROS_DIR, mp)
            if not os.path.exists(mp):
                q.put(f'[gui] 宏文件不存在: {mp}')
                return
        q.put(f'[gui] start mode={m}' + (f' macro={mp}' if mp else ''))
        ctl.start(m, mp)

    def on_pause():
        if ctl.is_paused():
            ctl.resume()
        else:
            ctl.pause()

    def on_stop():
        ctl.stop()
        q.put('[gui] 已停止，按键全部释放')

    def on_exit():
        if ctl.is_alive():
            ctl.hard_stop()
        root.destroy()

    b_start['command'] = on_start
    b_pause['command'] = on_pause
    b_stop['command'] = on_stop
    b_exit['command'] = on_exit

    # -- 日志泵: queue → 文本框 --
    def pump():
        try:
            while True:
                msg = q.get_nowait()
                log['state'] = 'normal'
                log.insert('end', msg + '\n',
                           'err' if ('失败' in msg or '异常' in msg) else None)
                log.see('end')
                log['state'] = 'disabled'
        except queue.Empty:
            pass
        root.after(150, pump)

    refresh()
    pump()
    root.protocol('WM_DELETE_WINDOW', on_exit)
    return ctl


# ── 第 3 层 入口 ───────────────────────────────────────────
def gui_main(config_path=None):
    global MACROS_DIR
    root_dir = _resource_root()          # 本地直接安装: exe旁/内嵌/源码 三态
    if config_path is None:
        default = os.path.join(root_dir, CONFIG_DIR, 'config_default.yaml')
        custom = os.path.join(root_dir, CONFIG_DIR, 'config_custom.yaml')
        config_path = custom if os.path.exists(custom) else default

    macros_dir = os.path.join(root_dir, MACROS_DIR)
    macro_files = []
    if os.path.isdir(macros_dir):
        macro_files = sorted(f for f in os.listdir(macros_dir)
                             if f.endswith(('.yaml', '.yml')))
        # 宏下拉显示文件名；启动时拼资源根绝对路径（不依赖 cwd）
        MACROS_DIR = macros_dir
    if not macro_files:
        print(f'[gui] {macros_dir}/ 下没有宏文件（纯宏模式将不可选）')

    try:
        import tkinter as tk
    except ImportError as e:
        print('[gui] 本机 Python 未带 Tk 图形库，GUI 无法启动。解决办法：')
        print('  Windows/官方 python.org 安装包: 自带 _tkinter，通常不会遇到')
        print('  Homebrew Python (macOS): brew install python-tk@3.15')
        print('  Ubuntu/Debian:            sudo apt install python3-tk')
        print('  或不用 GUI：python -m src.main combat / macro 模式（docs/USAGE.md）')
        raise SystemExit(f'no tkinter: {e}')

    root = tk.Tk()
    build_gui(root, config_path, macro_files)
    root.mainloop()


if __name__ == '__main__':
    gui_main()
