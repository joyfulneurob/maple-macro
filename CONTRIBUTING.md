# 贡献指南

- 提 PR 前必须跑 `python tests/run_tests.py`，98 项全绿。
- 新增输入后端：实现 InputBackend 接口（key_down/key_up/press/combo/release_all/
  mouse_abs/click/close + events/last_mouse 测试属性），注册进 SOFTWARE_BACKENDS，
  并补测试（参照 tests/run_tests.py 第 10 节的 FakeUser32 桩手法）。
- 所有游戏动作延迟必须过 humanizer——禁止裸 sleep 后直接发键。
- 架构铁律：纯外置。不读内存、不注入、不 Hook 的 PR 才会被接受。
- Bug 报告附：系统版本 / backend.type / log.save_debug_images 截图。
