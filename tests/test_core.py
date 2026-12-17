"""核心模块、P0 回归与解压整活/抓鼠修复单元测试。"""
from __future__ import annotations

import importlib
import os
import sys
import tempfile
import time
import types
import unittest
from unittest.mock import patch

if "tkinter" not in sys.modules:
    try:
        import tkinter  # noqa: F401
    except ModuleNotFoundError:
        _fake_tk = types.ModuleType("tkinter")
        _fake_tk.Tk = object
        _fake_tk.Toplevel = object
        _fake_tk.Misc = object
        _fake_tk.Label = object
        _fake_tk.Menu = object
        _fake_tk.Event = object
        sys.modules["tkinter"] = _fake_tk


class _FakeWindow:
    def __init__(self, x: int, y: int, sw: int = 2880, sh: int = 1920) -> None:
        self._x = x
        self._y = y
        self._sw = sw
        self._sh = sh

    def winfo_x(self) -> int:
        return self._x

    def winfo_y(self) -> int:
        return self._y

    def winfo_screenwidth(self) -> int:
        return self._sw

    def winfo_screenheight(self) -> int:
        return self._sh

    def geometry(self, spec: str) -> None:
        # 解析 "+x+y"
        parts = spec.lstrip("+").split("+")
        if len(parts) == 2:
            self._x = int(parts[0])
            self._y = int(parts[1])

    def destroy(self) -> None:
        pass


class TestP0FixesAndMischief(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self._env_patch = patch.dict(os.environ, {"XIAOHEI_PET_DIR": self._tmp.name})
        self._env_patch.start()
        import xiaohei.config as config
        import xiaohei.storage as storage
        import xiaohei.app as app_mod

        importlib.reload(config)
        importlib.reload(storage)
        importlib.reload(app_mod)
        self.config = config
        self.storage = storage
        self.app_mod = app_mod

    def tearDown(self) -> None:
        self._env_patch.stop()
        self._tmp.cleanup()

    def test_paw_swipe_frame_mapping_fixed(self) -> None:
        from xiaohei.behavior import BehaviorEngine

        engine = BehaviorEngine(now=100.0)
        engine.behavior = "paw_swipe"
        self.assertEqual(engine.pick_frame_index(state="idle", t=1.0, frame_count=7), 6)

    def test_storage_persists_affection_feeds_combo_and_prefs(self) -> None:
        stats = self.storage.read_stats()
        stats["affection"] = 55
        stats["feeds_today"] = 3
        stats["last_feed_date"] = "2026-12-10"
        stats["pomodoro_cycles"] = 2
        stats["max_combo"] = 12
        self.storage.write_stats(stats)

        loaded = self.storage.read_stats()
        self.assertEqual(loaded["affection"], 55)
        self.assertEqual(loaded["feeds_today"], 3)
        self.assertEqual(loaded["max_combo"], 12)

        prefs = self.storage.read_prefs()
        prefs["sound"] = False
        prefs["dnd"] = True
        prefs["mischief"] = False
        self.storage.write_prefs(prefs)
        loaded_prefs = self.storage.read_prefs()
        self.assertFalse(loaded_prefs["sound"])
        self.assertTrue(loaded_prefs["dnd"])
        self.assertFalse(loaded_prefs["mischief"])

    def test_renderer_squish_box_chasing_and_sparkles(self) -> None:
        from xiaohei.renderer import (
            composite_frame,
            compute_squish_scale,
            get_font,
            load_idle_frames,
            to_bgra,
        )

        sx, sy = compute_squish_scale(0.18)
        self.assertGreater(sx, 1.0)
        self.assertLess(sy, 1.0)

        frames = load_idle_frames()
        self.assertEqual(len(frames), 7)
        self.assertIs(get_font("missing.ttf", 14), get_font("missing.ttf", 14))

        canvas = composite_frame(
            cat=frames[0],
            state="idle",
            t=0.5,
            step="专注 24:30",
            progress={"current": 30, "total": 1500, "label": "#1"},
            prefs=self.config.DEFAULT_PREFS,
            say_text="吓一跳吧！",
            squish_progress=0.2,
            chasing=True,
            box_state="hiding",
            sparkles=[{"x": 110, "y": 90, "vx": 20, "vy": -40, "t0": time.time(), "size": 8, "color": (255, 210, 70)}],
            hearts=[{"x": 110, "y": 90, "t0": time.time(), "size": 14}],
        )
        self.assertEqual(canvas.size, (self.config.WIN_W, self.config.WIN_H))
        self.assertEqual(len(to_bgra(canvas)), self.config.WIN_W * self.config.WIN_H * 4)

    def test_mouse_hunt_catches_cornered_mouse_at_200_dpi(self) -> None:
        """回归：200% 高 DPI 下即使老鼠逃到屏幕最左上角，猫也必须能抓到老鼠。"""
        from xiaohei.behavior import BehaviorEngine
        from xiaohei.toys import MouseSprite

        PetApp = self.app_mod.PetApp
        dummy = object.__new__(PetApp)
        dummy.dpi_scale = 2.0
        dummy.phys_w = 440
        dummy.phys_h = 440
        dummy.root = _FakeWindow(x=0, y=0, sw=2880, sh=1920)
        dummy.perched = False
        dummy.phys_state = "ground"
        dummy.pounce_state = "idle"
        dummy.pounce_until = 0.0
        dummy.pounce_cooldown_until = 0.0
        dummy.facing = 1
        dummy.behavior_engine = BehaviorEngine()
        dummy.prefs = dict(self.config.DEFAULT_PREFS)
        dummy.prefs["mischief"] = False  # 测试中不创建真实 Win32 爪印窗口
        dummy.paw_prints = []
        dummy._last_paw_print_at = 0.0
        dummy._chasing_this_tick = False
        dummy.squish_started_at = 0.0
        dummy.hearts = []
        dummy.sparkles = []
        dummy.say_text = ""
        dummy.say_until = 0.0
        dummy.stats = self.storage.read_stats()
        dummy.affection = 0
        dummy.sound = type("S", (), {"play": lambda _self, _k: True})()

        # 构造一只被逼在左上安全边界的老鼠
        mouse = object.__new__(MouseSprite)
        mouse.dpi_scale = 2.0
        mouse.size = 128
        mouse.margin_x = dummy.phys_w // 3
        mouse.margin_y = dummy.phys_h // 3
        mouse.x = float(mouse.margin_x)
        mouse.y = float(mouse.margin_y)
        mouse.vx = -2.0
        mouse.vy = -1.0
        mouse.facing = -1
        mouse.state = "roaming"
        mouse.hide_until = 0.0
        mouse.hwnd = 0
        mouse.renderer = None
        mouse._image = None
        mouse._win = None

        dummy.mouse = mouse
        dummy.mouse_active = True
        dummy.mouse_caught_until = 0.0

        # 模拟 40 帧追逐，必须成功抓到老鼠
        caught = False
        for _ in range(80):
            now = time.time()
            if dummy.pounce_state == "windup" and now >= dummy.pounce_until:
                dummy.pounce_state = "pouncing"
                dummy.pounce_until = now + 0.35
            dummy._update_mouse_hunt()
            if mouse.state == "caught":
                caught = True
                break
        self.assertTrue(caught, "200% DPI 下猫应当能够抓到角落里的老鼠")
        self.assertEqual(self.storage.read_stats()["mice_caught"], 1)

    def test_pat_combo_and_no_status_clobber(self) -> None:
        PetApp = self.app_mod.PetApp
        self.storage.write_status("running", "跑测试中", step="pytest", progress={"current": 1, "total": 2})

        dummy = object.__new__(PetApp)
        dummy.pat_times = []
        dummy.pat_combo = 0
        dummy._last_pat_at = 0.0
        dummy.squish_started_at = 0.0
        dummy.stats = self.storage.read_stats()
        dummy.affection = 0
        dummy.mood = "normal"
        dummy.mood_since = time.time()
        dummy.hearts = []
        dummy.sparkles = []
        dummy.say_text = ""
        dummy.say_until = 0.0
        dummy.sound = type("S", (), {"play": lambda _self, _k: True})()

        for _ in range(5):
            dummy._pat()

        saved_stats = self.storage.read_stats()
        self.assertEqual(saved_stats["total_pats"], 5)
        self.assertEqual(saved_stats["max_combo"], 5)
        self.assertGreater(saved_stats["affection"], 0)
        self.assertIn("x5", dummy.say_text)

        st, _msg, step, prog = self.storage.read_status()
        self.assertEqual(st, "running")
        self.assertEqual(step, "pytest")
        self.assertEqual(prog, {"current": 1, "total": 2})

    def test_quit_app_disposes_all_toys_paw_prints_renderer_and_lock(self) -> None:
        PetApp = self.app_mod.PetApp
        destroyed: list[str] = []

        class _FakeObj:
            def __init__(self, name: str) -> None:
                self.name = name

            def destroy(self) -> None:
                destroyed.append(self.name)

            def dispose(self) -> None:
                destroyed.append(self.name)

            def release(self) -> None:
                destroyed.append(self.name)

        dummy = object.__new__(PetApp)
        dummy.laser_dot = _FakeObj("laser")
        dummy.mouse = _FakeObj("mouse")
        dummy.wand_sprite = _FakeObj("wand")
        dummy.paw_prints = [_FakeObj("paw1"), _FakeObj("paw2")]
        dummy.renderer = _FakeObj("renderer")
        dummy._instance_lock = _FakeObj("lock")
        dummy.root = _FakeObj("root")

        dummy._quit_app()
        self.assertEqual(
            destroyed,
            ["laser", "mouse", "wand", "paw1", "paw2", "renderer", "lock", "root"],
        )



    def test_cat_rig_loads_steps_and_renders_all_expressions(self) -> None:
        from xiaohei.rig import CatRig

        rig = CatRig(size=self.config.CAT_SIZE)
        self.assertTrue(rig.available, "assets/rig/ 图层应当可正常加载")
        self.assertEqual(len(rig.eyes), 2)

        for _ in range(15):
            rig.step(
                dt=1.0 / self.config.ANIM_FPS,
                t=0.5,
                target_gaze_x=0.85,
                target_gaze_y=-0.3,
                mood="happy",
                state="idle",
                phys_state="dragged",
                drag_vx=450.0,
                ear_twitch_side=-1,
            )

        self.assertGreater(rig.gaze_x, 0.5)
        self.assertLess(rig.gaze_y, -0.1)
        self.assertNotEqual(rig.head_tilt, 0.0)
        self.assertNotEqual(rig.tail_angle, 0.0)

        self.assertGreater(rig.dangle_blend, 0.5)
        rig.blink_amount = 0.5
        for expr in ("normal", "blink", "yawn", "lick"):
            img = rig.render(t=0.5, expression=expr, state="idle", stretch=(expr == "normal"))
            self.assertEqual(img.size, (self.config.CAT_SIZE, self.config.CAT_SIZE))
            self.assertEqual(img.mode, "RGBA")
            self.assertIsNotNone(img.getbbox())

        # 验证奔跑与趴睡姿态权重切换与网格渲染
        for _ in range(25):
            rig.step(dt=1.0 / self.config.ANIM_FPS, t=1.2, target_gaze_x=-0.5, target_gaze_y=0.0,
                     state="idle", phys_state="ground", chasing=True, pounce_state="pouncing")
        self.assertGreater(rig.run_blend, 0.7)
        self.assertIsNotNone(rig.render(t=1.2, expression="normal", state="idle").getbbox())

        for _ in range(35):
            rig.step(dt=1.0 / self.config.ANIM_FPS, t=2.0, target_gaze_x=0.0, target_gaze_y=0.0,
                     state="sleeping", phys_state="ground", chasing=False)
        self.assertGreater(rig.sleep_blend, 0.7)
        self.assertIsNotNone(rig.render(t=2.0, expression="blink", state="sleeping").getbbox())



    def test_wand_spring_physics_catch_tug_and_break(self) -> None:
        """v6 逗猫棒：弹簧绳摆物理、慢停捕获进入拔河、用力拽开挣脱并爆羽毛。"""
        from xiaohei.behavior import BehaviorEngine
        from xiaohei.toys import WandSprite

        PetApp = self.app_mod.PetApp
        dummy = object.__new__(PetApp)
        dummy.dpi_scale = 1.0
        dummy.phys_w = 220
        dummy.phys_h = 220
        dummy.root = _FakeWindow(x=400, y=500, sw=1920, sh=1080)
        dummy.perched = False
        dummy.state = "idle"
        dummy.phys_state = "ground"
        dummy.phys_vy = 0.0
        dummy.pounce_state = "idle"
        dummy.pounce_until = 0.0
        dummy.facing = 1
        dummy.behavior_engine = BehaviorEngine()
        dummy.prefs = dict(self.config.DEFAULT_PREFS)
        dummy.prefs["mischief"] = False
        dummy.paw_prints = []
        dummy._last_paw_print_at = 0.0
        dummy._chasing_this_tick = False
        dummy.squish_started_at = 0.0
        dummy.hearts = []
        dummy.sparkles = []
        dummy.say_text = ""
        dummy.say_until = 0.0
        dummy.last_interact = time.time()
        dummy.stats = self.storage.read_stats()
        dummy.affection = 0
        dummy.sound = type("S", (), {"play": lambda _self, _k: True})()

        wand = object.__new__(WandSprite)
        wand.dpi_scale = 1.0
        wand.size = self.config.WAND_CANVAS_SIZE
        wand.rod_len = float(self.config.WAND_ROD_LEN)
        wand.string_len = float(self.config.WAND_STRING_LEN)
        wand.handle_x = 520.0
        wand.handle_y = 540.0
        wand.rod_x = 490.0
        wand.rod_y = 510.0
        wand.tip_x = 510.0
        wand.tip_y = 595.0
        wand.tip_vx = 0.0
        wand.tip_vy = 0.0
        wand.cursor_vx = 0.0
        wand.cursor_vy = 0.0
        wand.cursor_speed = 0.0
        wand.tension = 0.0
        wand.grabbed = False
        wand.feathers = []
        wand._win_x = 390
        wand._win_y = 410
        wand._phase = 0.0
        wand.hwnd = 0
        wand.renderer = None
        wand._win = None

        dummy.wand_active = True
        dummy.wand_sprite = wand
        dummy.wand_state = "idle"
        dummy.wand_tug_start = 0.0
        dummy.wand_cooldown_until = 0.0
        dummy.wand_excitement = 0.6
        dummy.wand_jump_cooldown_until = 0.0
        dummy._wand_stalk_said_at = 0.0
        dummy._tug_lean = 0.0
        dummy.cursor_x = 520
        dummy.cursor_y = 540

        # 慢速悬停在猫身旁，应成功捕获并进入拔河
        dummy._update_wand(1.0 / 30.0)
        self.assertEqual(dummy.wand_state, "tug")
        self.assertEqual(self.storage.read_stats()["wand_catches"], 1)

        # 拔河中渲染验证
        tug_img = wand.render_frame()
        self.assertEqual(tug_img.size, (self.config.WAND_CANVAS_SIZE, self.config.WAND_CANVAS_SIZE))
        self.assertIsNotNone(tug_img.getbbox())

        # 光标大幅拉远超过挣脱阈值，应挣脱并爆羽毛粒子
        dummy.cursor_x = 860
        dummy.cursor_y = 520
        dummy._update_wand(1.0 / 30.0)
        self.assertEqual(dummy.wand_state, "idle")
        self.assertGreaterEqual(len(wand.feathers), 5)

    def test_yarn_ball_desktop_physics_rally_and_tangle_render(self) -> None:
        """v6 毛线球：全桌面抛掷物理、拖尾更新、猫追球回传连击与缠线渲染。"""
        from xiaohei.behavior import BehaviorEngine
        from xiaohei.renderer import composite_frame, load_idle_frames
        from xiaohei.toys import YarnBallSprite

        PetApp = self.app_mod.PetApp
        dummy = object.__new__(PetApp)
        dummy.dpi_scale = 1.0
        dummy.phys_w = 220
        dummy.phys_h = 220
        dummy.floor_y = 820
        dummy.root = _FakeWindow(x=400, y=820, sw=1920, sh=1080)
        dummy.perched = False
        dummy.state = "idle"
        dummy.phys_state = "ground"
        dummy.pounce_state = "idle"
        dummy.pounce_until = 0.0
        dummy.facing = 1
        dummy.behavior_engine = BehaviorEngine()
        dummy.prefs = dict(self.config.DEFAULT_PREFS)
        dummy.prefs["mischief"] = False
        dummy.paw_prints = []
        dummy._last_paw_print_at = 0.0
        dummy._chasing_this_tick = False
        dummy.squish_started_at = 0.0
        dummy.hearts = []
        dummy.sparkles = []
        dummy.say_text = ""
        dummy.say_until = 0.0
        dummy.last_interact = time.time()
        dummy.stats = self.storage.read_stats()
        dummy.affection = 0
        dummy.sound = type("S", (), {"play": lambda _self, _k: True})()
        dummy.cursor_x = 1200
        dummy.cursor_y = 600

        ball = object.__new__(YarnBallSprite)
        ball.dpi_scale = 1.0
        ball.size = self.config.YARN_CANVAS_SIZE
        ball.ball_size = self.config.YARN_BALL_SIZE
        ball.radius = ball.ball_size * 0.5
        ball.cx = 540.0
        ball.cy = 920.0
        ball.vx = -60.0
        ball.vy = 0.0
        ball.rot = 0.0
        ball.color_idx = 0
        ball.dragging = False
        ball.thrown_by_user = True
        ball.last_throw_at = time.time()
        ball._on_user_throw = None
        ball._on_color_change = None
        ball.tail = [(ball.cx - i * 5.5, ball.cy + 10.0) for i in range(self.config.YARN_TAIL_NODES)]
        ball.hwnd = 0
        ball.renderer = None
        ball._win = None

        dummy.yarn_active = True
        dummy.yarn_ball = ball
        dummy.yarn_play_until = 0.0
        dummy.yarn_groom_until = 0.0
        dummy.yarn_rally = 0
        dummy.yarn_tangled_until = 0.0
        dummy._yarn_tangle_cooldown_until = 0.0
        dummy._yarn_tangle_squish_at = 0.0

        # 玩家扔球到猫附近：猫应接球并向右侧光标 (1200, 600) 拍回，累计传球连击
        dummy._update_yarn(1.0 / 30.0)
        self.assertEqual(dummy.yarn_rally, 1)
        self.assertEqual(self.storage.read_stats()["yarn_rally_max"], 1)
        self.assertGreater(ball.vx, 100.0)
        self.assertFalse(ball.thrown_by_user)

        # 验证换色与球体/拖尾渲染
        old_color = ball.color_name
        new_color = ball.cycle_color()
        self.assertNotEqual(old_color, new_color)
        ball_img = ball.render_frame()
        self.assertEqual(ball_img.size, (self.config.YARN_CANVAS_SIZE, self.config.YARN_CANVAS_SIZE))
        self.assertIsNotNone(ball_img.getbbox())

        # 验证缠线彩蛋与拔河后仰渲染
        frames = load_idle_frames()
        tangled_canvas = composite_frame(
            cat=frames[0],
            state="idle",
            t=0.8,
            tangled_color=ball.color_rgb,
            tug_lean=0.75,
        )
        self.assertEqual(tangled_canvas.size, (self.config.WIN_W, self.config.WIN_H))



    def test_v7_fur_color_uniformity_across_all_sprites(self) -> None:
        """v7 全姿态毛色统一回归：10 张校准精灵的毛色均值应与 sit_whole.png 偏差 ≤ 2.5。"""
        from PIL import Image

        def avg_fur_rgb(path: str) -> tuple[float, float, float]:
            im = Image.open(path).convert("RGBA")
            px = list(im.getdata())
            rs, gs, bs = [], [], []
            for r, g, b, a in px:
                if a > 200 and max(r, g, b) < 115 and (max(r, g, b) - min(r, g, b)) < 25:
                    rs.append(r)
                    gs.append(g)
                    bs.append(b)
            n = max(1, len(rs))
            return (sum(rs) / n, sum(gs) / n, sum(bs) / n)

        ref = avg_fur_rgb(os.path.join(self.config.BASE_DIR, "assets", "rig", "sit_whole.png"))
        targets = [
            os.path.join(self.config.FRAMES_DIR, "frame_5_wave.png"),
            os.path.join(self.config.FRAMES_DIR, "frame_6_paw.png"),
            os.path.join(self.config.BASE_DIR, "assets", "rig", "pose_run.png"),
            os.path.join(self.config.BASE_DIR, "assets", "rig", "pose_run_0.png"),
            os.path.join(self.config.BASE_DIR, "assets", "rig", "pose_run_1.png"),
            os.path.join(self.config.BASE_DIR, "assets", "rig", "pose_run_2.png"),
            os.path.join(self.config.BASE_DIR, "assets", "rig", "pose_run_3.png"),
            os.path.join(self.config.BASE_DIR, "assets", "rig", "pose_dangle.png"),
            os.path.join(self.config.BASE_DIR, "assets", "rig", "pose_sleep.png"),
            os.path.join(self.config.BASE_DIR, "assets", "rig", "pose_stretch.png"),
        ]
        for path in targets:
            cur = avg_fur_rgb(path)
            for c in range(3):
                self.assertLessEqual(
                    abs(cur[c] - ref[c]),
                    2.5,
                    f"{os.path.basename(path)} 通道 {c} 偏差过大: {cur} vs {ref}",
                )

    def test_v7_storage_multitype_prefs(self) -> None:
        prefs = self.storage.read_prefs()
        prefs["pet_scale"] = 1.25
        prefs["pomodoro_focus_min"] = 45
        prefs["pomodoro_break_min"] = 10
        prefs["mouse_auto_respawn"] = False
        self.storage.write_prefs(prefs)

        loaded = self.storage.read_prefs()
        self.assertAlmostEqual(loaded["pet_scale"], 1.25, places=2)
        self.assertEqual(loaded["pomodoro_focus_min"], 45)
        self.assertEqual(loaded["pomodoro_break_min"], 10)
        self.assertFalse(loaded["mouse_auto_respawn"])

    def test_v7_snacks_fishbone_treat_and_catnip(self) -> None:
        from xiaohei.behavior import BehaviorEngine
        from xiaohei.renderer import composite_frame, load_idle_frames

        PetApp = self.app_mod.PetApp
        dummy = object.__new__(PetApp)
        dummy.fish_state = None
        dummy.current_snack = "fish"
        dummy.fish_x = 0.0
        dummy.fish_y = 0.0
        dummy.eating_until = 0.0
        dummy.full_until = 0.0
        dummy.fishbone_until = 0.0
        dummy.catnip_until = 0.0
        dummy._catnip_sparkle_at = 0.0
        dummy.feeds_today = 0
        dummy.last_feed_date = time.strftime("%Y-%m-%d")
        dummy.stats = self.storage.read_stats()
        dummy.affection = 0
        dummy.mood = "normal"
        dummy.mood_since = time.time()
        dummy.squish_started_at = 0.0
        dummy.hearts = []
        dummy.sparkles = []
        dummy.say_text = ""
        dummy.say_until = 0.0
        dummy.last_interact = time.time()
        dummy.behavior_engine = BehaviorEngine()
        dummy.sound = type("S", (), {"play": lambda _self, _k: True})()

        # 小鱼干 -> 鱼骨
        dummy._feed_snack("fish")
        dummy.fish_state = "eating"
        dummy.eating_until = time.time() - 1.0
        dummy._update_fish()
        self.assertGreater(dummy.fishbone_until, time.time())
        self.assertEqual(dummy.affection, 5)

        # 猫条 -> +7 好感 + 额外爱心
        dummy._feed_snack("treat")
        dummy.fish_state = "eating"
        dummy.eating_until = time.time() - 1.0
        dummy._update_fish()
        self.assertEqual(dummy.affection, 12)
        self.assertGreaterEqual(len(dummy.hearts), 3)

        # 猫薄荷 -> 15 秒上头状态
        dummy._feed_snack("catnip")
        dummy.fish_state = "eating"
        dummy.eating_until = time.time() - 1.0
        dummy._update_fish()
        self.assertGreater(dummy.catnip_until, time.time() + 10.0)
        self.assertEqual(dummy.affection, 18)

        # 渲染三款视觉元素（猫条 / 猫薄荷 / 鱼骨 / 专注眼镜）
        frames = load_idle_frames()
        for snack in ("treat", "catnip"):
            im = composite_frame(
                cat=frames[0], state="idle", t=1.2,
                fish_pos=(90, 120), snack_type=snack,
                fishbone_alpha=0.8, focus_glasses=True, catnip_active=(snack == "catnip"),
            )
            self.assertEqual(im.size, (self.config.WIN_W, self.config.WIN_H))

    def test_v7_pomodoro_custom_pause_and_skip(self) -> None:
        from xiaohei.behavior import BehaviorEngine

        PetApp = self.app_mod.PetApp
        dummy = object.__new__(PetApp)
        dummy.prefs = dict(self.config.DEFAULT_PREFS)
        dummy.prefs["pomodoro_focus_min"] = 15
        dummy.prefs["pomodoro_break_min"] = 10
        dummy.step = ""
        dummy.progress = None
        dummy.pomodoro_mode = None
        dummy.pomodoro_end_at = 0.0
        dummy.pomodoro_paused = False
        dummy.pomodoro_remaining = 0.0
        dummy.pomodoro_cycles = 0
        dummy.stats = self.storage.read_stats()
        dummy.behavior_engine = BehaviorEngine()
        dummy.squish_started_at = 0.0
        dummy.hearts = []
        dummy.sparkles = []
        dummy.say_text = ""
        dummy.say_until = 0.0
        dummy.phys_state = "ground"
        dummy.last_interact = time.time()
        dummy.sound = type("S", (), {"play": lambda _self, _k: True})()

        dummy._start_pomodoro("focus")
        self.assertEqual(dummy.pomodoro_mode, "focus")
        step_txt, prog = dummy._resolve_strip_display(time.time())
        self.assertIn("专注", step_txt)
        self.assertEqual(prog["total"], 15 * 60)

        dummy._toggle_pomodoro_pause()
        self.assertTrue(dummy.pomodoro_paused)
        step_paused, _ = dummy._resolve_strip_display(time.time())
        self.assertIn("暂停", step_paused)

        dummy._skip_pomodoro_phase()
        self.assertEqual(dummy.pomodoro_mode, "break")
        self.assertEqual(dummy.pomodoro_cycles, 1)
        self.assertEqual(self.storage.read_stats()["pomodoro_cycles"], 1)

    def test_v7_laser_pin_local_dart_and_box_ambush(self) -> None:
        from xiaohei.behavior import BehaviorEngine
        from xiaohei.toys import WandSprite

        PetApp = self.app_mod.PetApp
        dummy = object.__new__(PetApp)
        dummy.t0 = time.time()
        dummy.dpi_scale = 1.0
        dummy.phys_w = 220
        dummy.phys_h = 220
        dummy.root = _FakeWindow(x=400, y=400, sw=1920, sh=1080)
        dummy.perched = False
        dummy.state = "idle"
        dummy.phys_state = "ground"
        dummy.pounce_state = "idle"
        dummy.pounce_until = 0.0
        dummy.facing = 1
        dummy.behavior_engine = BehaviorEngine()
        dummy.prefs = dict(self.config.DEFAULT_PREFS)
        dummy.prefs["mischief"] = False
        dummy.paw_prints = []
        dummy._last_paw_print_at = 0.0
        dummy._chasing_this_tick = False
        dummy.squish_started_at = 0.0
        dummy.hearts = []
        dummy.sparkles = []
        dummy.say_text = ""
        dummy.say_until = 0.0
        dummy.last_interact = time.time()
        dummy.stats = self.storage.read_stats()
        dummy.affection = 0
        dummy.sound = type("S", (), {"play": lambda _self, _k: True})()

        class _FakeLaser:
            def __init__(self) -> None:
                self.hwnd = 0
                self.pinned = False

            def set_pinned(self, p: bool) -> None:
                self.pinned = p

            def move(self, _x: int, _y: int) -> None:
                pass

        fake_dot = _FakeLaser()
        dummy.laser_active = True
        dummy.laser_dot = fake_dot
        dummy.laser_target_x = 510.0
        dummy.laser_target_y = 510.0
        dummy.cursor_x = 510
        dummy.cursor_y = 510
        dummy.laser_caught_until = 0.0
        dummy.laser_pinned_until = 0.0
        dummy.laser_streak = 0

        # 命中红点 -> 压住红点 + 统计递增
        dummy._update_laser_chase()
        self.assertTrue(fake_dot.pinned)
        self.assertEqual(dummy.laser_streak, 1)
        self.assertEqual(self.storage.read_stats()["laser_catches"], 1)

        # 松爪后近距离窜逃（180~340px 内）
        dummy.laser_pinned_until = time.time() - 0.1
        dummy._update_laser_chase()
        self.assertFalse(fake_dot.pinned)
        dist = ((dummy.laser_target_x - 510.0) ** 2 + (dummy.laser_target_y - 510.0) ** 2) ** 0.5
        self.assertGreaterEqual(dist, 175.0)
        self.assertLessEqual(dist, 345.0)

        # 纸箱埋伏：逗猫棒羽毛靠近纸箱 -> 破箱突袭
        wand = object.__new__(WandSprite)
        wand.dpi_scale = 1.0
        wand.size = self.config.WAND_CANVAS_SIZE
        wand.rod_len = float(self.config.WAND_ROD_LEN)
        wand.string_len = float(self.config.WAND_STRING_LEN)
        wand.handle_x = 560.0
        wand.handle_y = 500.0
        wand.rod_x = 540.0
        wand.rod_y = 480.0
        wand.tip_x = 560.0
        wand.tip_y = 520.0
        wand.tip_vx = 0.0
        wand.tip_vy = 0.0
        wand.cursor_vx = 0.0
        wand.cursor_vy = 0.0
        wand.cursor_speed = 0.0
        wand.tension = 0.0
        wand.grabbed = False
        wand.feathers = []
        wand._win_x = 400
        wand._win_y = 400
        wand._phase = 0.0
        wand.hwnd = 0
        wand.renderer = None
        wand._win = None

        dummy.box_active = True
        dummy.box_pop_until = 0.0
        dummy.wand_active = True
        dummy.wand_sprite = wand
        dummy.wand_state = "idle"
        dummy.wand_tug_start = 0.0
        dummy.wand_cooldown_until = 0.0
        dummy.wand_excitement = 0.0
        dummy.wand_jump_cooldown_until = 0.0
        dummy._wand_stalk_said_at = 0.0
        dummy._tug_lean = 0.0
        dummy.cursor_x = 560
        dummy.cursor_y = 500

        dummy._update_wand(1.0 / 30.0)
        self.assertFalse(dummy.box_active, "逗猫棒靠近纸箱应触发埋伏破箱而出")
        self.assertEqual(dummy.pounce_state, "pouncing")



    def test_v8_mouse_five_states_cursor_herding_and_render(self) -> None:
        """v8 活体老鼠：玩家光标快速扫过触发受惊起跳 -> Z字逃窜，且 5 种状态与鼠洞探头均可正常渲染。"""
        from xiaohei.toys import MouseSprite

        m = object.__new__(MouseSprite)
        m.dpi_scale = 1.0
        m.size = 88
        m.margin_x = 40
        m.margin_y = 40
        m.x = 600.0
        m.y = 500.0
        m.vx = 2.0
        m.vy = 0.0
        m.facing = 1
        m.state = "roaming"
        m.hide_until = 0.0
        m.hwnd = 0
        m.renderer = None
        m._win = None
        m._ensure_anim_fields()

        # 猫在远处，但玩家光标高速扫过老鼠附近 -> 触发 startled
        st1 = m.update(
            cat_cx=50, cat_cy=50, screen_w=1920, screen_h=1080,
            cursor_x=630.0, cursor_y=540.0, cursor_speed=450.0,
        )
        self.assertEqual(st1, "startled")
        self.assertGreater(len(m._dust), 0)

        # 受惊结束后转入 fleeing 逃窜
        m._startle_until = time.time() - 0.1
        st2 = m.update(
            cat_cx=50, cat_cy=50, screen_w=1920, screen_h=1080,
            cursor_x=630.0, cursor_y=540.0, cursor_speed=450.0,
        )
        self.assertEqual(st2, "fleeing")

        # 5 种状态均能产出有效 RGBA 帧
        now = time.time()
        for st in ("sniffing", "darting", "startled", "fleeing", "hiding"):
            m.state = st
            if st == "hiding":
                m.hide_until = now + 0.3
            im = m.render_frame(now)
            self.assertEqual(im.size, (88, 88))
            self.assertIsNotNone(im.getbbox(), f"老鼠状态 {st} 渲染不应为空")



    def test_v10_mouse_all_frames_color_and_size_uniformity(self) -> None:
        """v10 老鼠全姿态一致性回归：坐姿与 4 帧奔跑必须同尺寸(128x128)且毛色 RGB 通道偏差 ≤ 2.0。"""
        from PIL import Image

        def mouse_fur_rgb(path: str) -> tuple[tuple[int, int], tuple[float, float, float]]:
            im = Image.open(path).convert("RGBA")
            px = list(im.getdata())
            rs, gs, bs = [], [], []
            for r, g, b, a in px:
                mx = max(r, g, b)
                mn = min(r, g, b)
                if a > 200 and 30 < mx < 130 and (mx - mn) < 22:
                    rs.append(r)
                    gs.append(g)
                    bs.append(b)
            n = max(1, len(rs))
            return im.size, (sum(rs) / n, sum(gs) / n, sum(bs) / n)

        names = ["mouse_sit_notail.png", "mouse_run_0.png", "mouse_run_1.png", "mouse_run_2.png", "mouse_run_3.png"]
        ref_size, ref_rgb = mouse_fur_rgb(os.path.join(self.config.FRAMES_DIR, "mouse_run_0.png"))
        self.assertEqual(ref_size, (128, 128))
        for name in names:
            sz, rgb = mouse_fur_rgb(os.path.join(self.config.FRAMES_DIR, name))
            self.assertEqual(sz, ref_size, f"{name} 尺寸与基准不一致: {sz} vs {ref_size}")
            for c in range(3):
                self.assertLessEqual(
                    abs(rgb[c] - ref_rgb[c]),
                    2.0,
                    f"{name} 通道 {c} 毛色偏差过大: {rgb} vs {ref_rgb}",
                )



    def test_v11_zoned_petting_wardrobe_unlock_and_mouse_callouts(self) -> None:
        """v11 分部位撸猫、好感度换装解锁、头晕/叼鼠渲染与老鼠戏精气泡测试。"""
        from PIL import Image
        from xiaohei.behavior import BehaviorEngine
        from xiaohei.renderer import composite_frame, load_idle_frames
        from xiaohei.toys import MouseSprite

        PetApp = self.app_mod.PetApp
        dummy = object.__new__(PetApp)
        dummy.prefs = dict(self.config.DEFAULT_PREFS)
        dummy.prefs["mischief"] = False
        dummy.pat_times = []
        dummy.pat_combo = 0
        dummy._last_pat_at = 0.0
        dummy.squish_started_at = 0.0
        dummy.stats = self.storage.read_stats()
        dummy.affection = 5
        dummy.mood = "normal"
        dummy.mood_since = time.time()
        dummy.hearts = []
        dummy.sparkles = []
        dummy.say_text = ""
        dummy.say_until = 0.0
        dummy._last_render_key = None
        dummy.behavior_engine = BehaviorEngine()
        dummy.sound = type("S", (), {"play": lambda _self, _k: True})()

        # 扯尾巴 -> 生气 + 尾巴台词
        dummy._pat(zone="tail")
        self.assertEqual(dummy.mood, "annoyed")
        self.assertIn(dummy.say_text, self.config.QUIPS["pat_tail"])

        # 戳肚子 -> 伸爪踢人 + 肚子台词
        dummy._pat(zone="belly")
        self.assertEqual(dummy.behavior_engine.behavior, "paw_swipe")
        self.assertIn(dummy.say_text, self.config.QUIPS["pat_belly"])

        # 头饰换装解锁校验：好感 5 可戴小领结(0)，但不能戴墨镜(30)
        self.assertTrue(dummy._equip_accessory("bowtie"))
        self.assertEqual(self.storage.read_prefs()["accessory"], "bowtie")
        self.assertFalse(dummy._equip_accessory("sunglasses"))
        dummy.affection = 120
        self.assertTrue(dummy._equip_accessory("santa_hat"))
        self.assertEqual(self.storage.read_prefs()["accessory"], "santa_hat")

        # 渲染全套头饰、叼鼠、头晕
        frames = load_idle_frames()
        mouse_im = Image.open(os.path.join(self.config.FRAMES_DIR, "mouse_sit_notail.png")).convert("RGBA")
        for acc_key, _lbl, _req in self.config.ACCESSORIES:
            im = composite_frame(
                cat=frames[0], state="idle", t=0.6,
                accessory=acc_key, carried_mouse=mouse_im, dizzy_active=True,
            )
            self.assertEqual(im.size, (self.config.WIN_W, self.config.WIN_H))

        # 老鼠文字气泡与符号气泡均能正常渲染
        m = object.__new__(MouseSprite)
        m.dpi_scale = 1.0
        m.size = 120
        m.facing = 1
        m.vx = 4.0
        m.vy = 0.0
        m.state = "fleeing"
        m.hwnd = 0
        m.renderer = None
        m._ensure_anim_fields()
        now = time.time()
        m._trigger_callout("cornered", now, force_text=True)
        self.assertEqual(m._bubble_mode, "text")
        self.assertIn(m._bubble_text, self.config.MOUSE_QUIPS["cornered"])
        self.assertIsNotNone(m.render_frame(now).getbbox())


    def test_v12_app_icon_and_build_scripts(self) -> None:
        """v12: 小黑多尺寸 .ico 图标与双模式打包脚本验证。"""
        from PIL import Image
        icon_path = self.config.APP_ICON
        self.assertTrue(os.path.isfile(icon_path), f"Missing icon: {icon_path}")
        with Image.open(icon_path) as ico:
            self.assertEqual(ico.format, "ICO")
            sizes = ico.info.get("sizes") or set()
            for req in ((16, 16), (32, 32), (48, 48), (256, 256)):
                self.assertIn(req, sizes, f"ICO missing size {req}")

        base = self.config.BASE_DIR
        for fname, flag in (("build.bat", "--onedir"), ("build_onefile.bat", "--onefile")):
            fpath = os.path.join(base, fname)
            self.assertTrue(os.path.isfile(fpath), f"Missing build script: {fname}")
            with open(fpath, "r", encoding="utf-8") as _f:
                content = _f.read()
            self.assertIn(flag, content)
            self.assertIn('--icon "assets/xiaohei.ico"', content)
            self.assertIn('--add-data "assets;assets"', content)
            self.assertIn("pet.py", content)

    def test_v13_dance_and_fishing_consistency_and_loop(self) -> None:
        """v13 搞笑跳舞 4 帧 + 持竿钓鱼 2 姿态毛色一致性、音频与渲染全链路回归测试。"""
        import numpy as np
        from PIL import Image
        from xiaohei.renderer import composite_frame
        from xiaohei.rig import CatRig

        def fur_mean(path: str):
            arr = np.array(Image.open(path).convert("RGBA"))
            r, g, b = arr[..., 0].astype(float), arr[..., 1].astype(float), arr[..., 2].astype(float)
            lum = 0.299 * r + 0.587 * g + 0.114 * b
            sat = np.maximum(np.maximum(r, g), b) - np.minimum(np.minimum(r, g), b)
            fm = (arr[..., 3] > 200) & (lum >= 24) & (lum <= 115) & (sat <= 26)
            return arr[fm][:, :3].mean(axis=0)

        ref_rgb = fur_mean(os.path.join(self.config.RIG_DIR, "sit_whole.png"))
        new_sprites = (
            "pose_dance_0.png", "pose_dance_1.png", "pose_dance_2.png", "pose_dance_3.png",
            "pose_fish_wait.png", "pose_fish_pull.png",
        )
        for fn in new_sprites:
            p = os.path.join(self.config.RIG_DIR, fn)
            self.assertTrue(os.path.isfile(p), f"Missing v13 sprite: {fn}")
            with Image.open(p) as im:
                self.assertEqual(im.size, (320, 320))
            diff = float(np.max(np.abs(fur_mean(p) - ref_rgb)))
            self.assertLessEqual(diff, 2.0, f"{fn} fur color diff {diff:.2f} > 2.0")

        for wav in ("dance_beat.wav", "fish_splash.wav"):
            self.assertTrue(os.path.isfile(os.path.join(self.config.SOUNDS_DIR, wav)))

        rig = CatRig()
        self.assertEqual(len(rig.dance_frames), 4)
        self.assertIsNotNone(rig.pose_fish_wait)
        self.assertIsNotNone(rig.pose_fish_pull)

        # 验证跳舞与钓鱼 4 阶段（左右朝向）均能无报错合成完整画布
        rig.step(dt=0.1, t=0.5, target_gaze_x=0.0, target_gaze_y=0.0, dancing=True)
        rig.dance_blend = 1.0
        d_frame = composite_frame(cat=rig.render(t=0.5), state="idle", t=0.5, dancing=True)
        self.assertEqual(d_frame.size, (self.config.WIN_W, self.config.WIN_H))

        rig.dance_blend = 0.0
        for ph, catch in (("wait", None), ("bite", None), ("pull", None), ("celebrate", "koi"), ("celebrate", "slipper")):
            for fac in (-1, 1):
                rig.step(dt=0.1, t=0.8, target_gaze_x=0.0, target_gaze_y=0.0, fishing_phase=ph)
                f_frame = composite_frame(
                    cat=rig.render(t=0.8), state="idle", t=0.8, facing=fac,
                    fishing_phase=ph, fishing_catch=catch,
                )
                self.assertEqual(f_frame.size, (self.config.WIN_W, self.config.WIN_H))

    def test_v14_autoplay_clock_butterfly_and_dnd(self) -> None:
        """v14 自主生活 AI：3 时段生物钟权重、发光小蝴蝶渲染与运动、防打扰开关验证。"""
        from xiaohei.app import PetApp
        from xiaohei.toys import ButterflySprite
        from xiaohei.win32_platform import is_foreground_fullscreen

        # 非 Windows 下全屏检测应安全返回 False
        self.assertFalse(is_foreground_fullscreen())

        # 生物钟验证：深夜（23/0/3点）绝不应随机触发搞笑跳舞
        dummy = object.__new__(PetApp)
        for night_h in (23, 0, 3):
            picks = {dummy._pick_autoplay_activity(night_h) for _ in range(80)}
            self.assertNotIn("auto_dance", picks)
            self.assertNotIn("butterfly", picks)
            self.assertTrue(picks.issubset({"patrol", "auto_box", "auto_peek"}))

        # 白天精力期应能覆盖巡逻/追蝴蝶/钓鱼/跳舞
        day_picks = {dummy._pick_autoplay_activity(10) for _ in range(180)}
        for expected in ("patrol", "butterfly", "auto_fish", "auto_dance"):
            self.assertIn(expected, day_picks)

        # 发光小蝴蝶渲染与飞行步进
        bf = object.__new__(ButterflySprite)
        bf.dpi_scale = 1.0
        bf.size = 48
        bf.x = 300.0
        bf.y = 600.0
        bf.base_y = 600.0
        bf.vx = 2.0
        bf.vy = 0.0
        bf.phase = 0.0
        bf.state = "flutter"
        bf.color = (255, 214, 92)
        bf.created_at = 0.0
        bf.hwnd = 0
        bf.renderer = None
        im = bf.render_frame(now=0.25)
        self.assertEqual(im.size, (48, 48))
        self.assertIsNotNone(im.getbbox())

        # 偏好项默认值与选项校验
        self.assertEqual(self.config.DEFAULT_PREFS["autoplay_level"], "normal")
        self.assertEqual(len(self.config.AUTOPLAY_LEVEL_CHOICES), 3)

    def test_v15_audit_fixes_imports_facing_and_guards(self) -> None:
        """v15 全面体检回归：ButterflySprite 导入、巡逻朝向、偏好校验与 64 位 ctypes 声明。"""
        import xiaohei.app as app_mod
        from xiaohei.storage import _sanitize_prefs

        self.assertTrue(hasattr(app_mod, "ButterflySprite"))
        self.assertEqual(_sanitize_prefs({"autoplay_level": "bad_val"})["autoplay_level"], "normal")
        self.assertEqual(_sanitize_prefs({"autoplay_level": "lively"})["autoplay_level"], "lively")

        base = self.config.BASE_DIR
        with open(os.path.join(base, "xiaohei", "app.py"), "r", encoding="utf-8") as f:
            app_src = f.read()
        self.assertNotIn("self.facing = -1 if dx > 0 else 1", app_src)
        self.assertIn("dancing_active or fish_phase is not None or frame_idx not in (5, 6)", app_src)

        with open(os.path.join(base, "xiaohei", "win32_platform.py"), "r", encoding="utf-8") as f:
            w_src = f.read()
        for sym in ("GetModuleHandleW.restype", "DefWindowProcW.argtypes", "CreateWindowExW.restype", "GetForegroundWindow.restype"):
            self.assertIn(sym, w_src)

    def test_v16_autoplay_all_states_exit_cleanly(self) -> None:
        """v16 回归：自主钻纸箱、自主栖息与自主巡逻到时必须彻底退出，不得卡死状态。"""
        from xiaohei.app import PetApp

        app = object.__new__(PetApp)
        app.prefs = {"autoplay_level": "off", "dnd": False}
        app.box_active = True
        app.box_pop_until = 0.0
        app._auto_box_until = 100.0
        app._auto_peek_until = 0.0
        app._auto_perch_until = 100.0
        app._auto_patrol_until = 100.0
        app.edge_peeking = False
        app.perched = True
        app.phys_state = "ground"
        app.phys_vy = 0.0
        app.auto_patrol_target_x = 500.0
        app.butterfly = None
        app.fishing_active = False
        app.squish_started_at = 0.0
        app.sparkles = []
        app.say_text = ""
        app.say_until = 0.0
        app.say = lambda text, duration=2.0: setattr(app, "say_text", text)

        app._update_autoplay(dt=0.033, now=101.0)

        self.assertFalse(app.box_active, "自主钻纸箱到时未退出 box_active")
        self.assertEqual(app._auto_box_until, 0.0)
        self.assertFalse(app.perched, "自主栖息到时未退出 perched")
        self.assertEqual(app.phys_state, "falling")
        self.assertIsNone(app.auto_patrol_target_x, "自主巡逻超时未清理目标")

    def test_v17_edge_case_fixes(self) -> None:
        """v17 回归：咬钩点击不叠加摸头、整活偷看自动收回、栖息窗口关闭后重力回落。"""
        from xiaohei.app import PetApp

        app = object.__new__(PetApp)
        app._suppress_next_release = True
        patted = []
        app._pat = lambda zone="head": patted.append(zone)
        app.on_release(None)
        self.assertFalse(app._suppress_next_release)
        self.assertEqual(patted, [])

        base = self.config.BASE_DIR
        with open(os.path.join(base, "xiaohei", "app.py"), "r", encoding="utf-8") as f:
            app_src = f.read()
        self.assertIn("self._auto_peek_until = time.time() + random.uniform(7.0, 10.0)", app_src)
        self.assertIn("if self.root.winfo_y() < self.floor_y - 12:", app_src)

    def test_agent_status_bridge_msg_bubble_multimonitor_and_hook(self) -> None:
        """外部 Agent 状态桥回归：msg 同步弹气泡、多进程监控匹配、Antigravity Hook 协议校验。"""
        import json as _json
        import subprocess
        import sys as _sys

        from xiaohei.app import PetApp
        from xiaohei.win32_platform import SessionMonitor

        # 1. 验证 _poll_status() 会把外部上报的 msg 弹成头顶气泡，且重复轮询不重复触发
        class _DummyRoot:
            def __init__(self) -> None:
                self.titles: list[str] = []
                self.after_calls: list[int] = []

            def title(self, t: str) -> None:
                self.titles.append(t)

            def after(self, ms: int, _cb) -> None:
                self.after_calls.append(ms)

        class _DummySound:
            def __init__(self) -> None:
                self.done_count = 0

            def play_done_chime(self) -> None:
                self.done_count += 1

        app = object.__new__(PetApp)
        app._boot = False
        app.state = "idle"
        app.last_state = "idle"
        app.msg = ""
        app.step = ""
        app.progress = None
        app.prefs = dict(self.config.DEFAULT_PREFS)
        app.root = _DummyRoot()
        app.sound = _DummySound()
        app.last_interact = 0.0
        app.last_agent_write = 0.0
        app.auto_mode = True
        said: list[tuple[str, float]] = []
        app.say = lambda text, duration=2.8: said.append((text, duration))

        self.storage.write_status(
            "running",
            "正在生成方案",
            step="绘制架构图",
            progress={"current": 2, "total": 4, "percent": 50},
        )
        app._poll_status()
        self.assertEqual(app.state, "running")
        self.assertEqual(app.step, "绘制架构图")
        self.assertEqual(len(said), 1)
        self.assertEqual(said[0][0], "正在生成方案")

        # 再次轮询无变化时不得重复弹气泡
        app._poll_status()
        self.assertEqual(len(said), 1)

        # 切换为 done 时弹新气泡并响完成提示音
        self.storage.write_status("done", "任务完成啦！", progress={"current": 4, "total": 4, "percent": 100})
        app._poll_status()
        self.assertEqual(app.sound.done_count, 1)
        self.assertEqual(len(said), 2)
        self.assertEqual(said[1][0], "任务完成啦！")

        # 内部回落占位文案 idle/"待命" 不应弹气泡
        self.storage.write_status("idle", "待命")
        app._poll_status()
        self.assertEqual(len(said), 2)

        # 2. 验证 SessionMonitor 多进程前缀大小写不敏感匹配
        mon = SessionMonitor("WorkBuddy,Antigravity,Doubao")
        self.assertTrue(mon._matches_exe(b"WorkBuddy-app.exe"))
        self.assertTrue(mon._matches_exe(b"WorkBuddy.exe"))
        self.assertTrue(mon._matches_exe(b"Antigravity.exe"))
        self.assertTrue(mon._matches_exe(b"doubao.exe"))
        self.assertFalse(mon._matches_exe(b"notepad.exe"))

        # 3. 验证 Antigravity Hook 脚本对 PreInvocation / PreToolUse / Stop 的输入输出协议
        hook_script = os.path.join(self.config.BASE_DIR, "hooks", "antigravity_pet_hook.py")
        self.assertTrue(os.path.isfile(hook_script))
        env = dict(os.environ)
        env["XIAOHEI_PET_DIR"] = self.config.USER_PET_DIR

        p1 = subprocess.run(
            [_sys.executable, hook_script],
            input=_json.dumps({"hookEventName": "PreInvocation", "invocationNum": 0, "lastUserInput": "修一下小黑气泡bug"}),
            text=True,
            capture_output=True,
            env=env,
            check=True,
        )
        self.assertEqual(_json.loads(p1.stdout), {})
        st, msg, step, _ = self.storage.read_status()
        self.assertEqual(st, "thinking")
        self.assertIn("Antigravity", msg)
        self.assertIn("修一下小黑气泡bug", step)

        p2 = subprocess.run(
            [_sys.executable, hook_script],
            input=_json.dumps({
                "hookEventName": "PreToolUse",
                "toolCall": {"name": "run_command", "args": {"toolSummary": "Run unit tests"}},
            }),
            text=True,
            capture_output=True,
            env=env,
            check=True,
        )
        self.assertEqual(_json.loads(p2.stdout), {"decision": "allow"})
        st, msg, step, _ = self.storage.read_status()
        self.assertEqual(st, "running")
        self.assertEqual(step, "Run unit tests")

        p3 = subprocess.run(
            [_sys.executable, hook_script],
            input=_json.dumps({"hookEventName": "Stop", "terminationReason": "NO_TOOL_CALL"}),
            text=True,
            capture_output=True,
            env=env,
            check=True,
        )
        self.assertEqual(_json.loads(p3.stdout), {"decision": ""})
        st, msg, _step, _ = self.storage.read_status()
        self.assertEqual(st, "done")
        self.assertIn("搞定", msg)

    def test_clickable_bubble_storage_renderer_and_execution(self) -> None:
        """可点击气泡：status.json action 读写、renderer 角标差异、点击执行 copy/focus/open。"""
        from xiaohei.app import PetApp
        from xiaohei.renderer import composite_frame, load_idle_frames

        # 1. storage action 持久化与校验
        self.storage.write_status(
            "failed",
            "构建失败",
            step="点击气泡查看日志",
            action={"type": "copy", "target": "ERR_42", "label": "复制错误"},
        )
        act = self.storage.read_status_action()
        self.assertEqual(act, {"type": "copy", "target": "ERR_42", "label": "复制错误"})

        # 非法 action 类型应返回 None
        self.storage.write_status("done", "完成", action={"type": "evil", "target": "rm -rf"})
        self.assertIsNone(self.storage.read_status_action())

        # 2. renderer 可点击气泡渲染与普通气泡存在可见像素差异（蓝色角标与边框）
        frames = load_idle_frames()
        normal_img = composite_frame(cat=frames[0], state="idle", t=0.0, say_text="构建失败", say_clickable=False)
        click_img = composite_frame(cat=frames[0], state="idle", t=0.0, say_text="构建失败", say_clickable=True)
        self.assertEqual(click_img.size, (self.config.WIN_W, self.config.WIN_H))
        self.assertNotEqual(normal_img.tobytes(), click_img.tobytes())

        # 3. PetApp._poll_status 绑定 _say_action，on_release 命中气泡区域执行动作而非摸头
        class _DummyRoot:
            def __init__(self) -> None:
                self.copied: list[str] = []
                self.titles: list[str] = []

            def title(self, t: str) -> None:
                self.titles.append(t)

            def after(self, _ms: int, _cb) -> None:
                pass

            def winfo_x(self) -> int:
                return 100

            def winfo_y(self) -> int:
                return 100

            def clipboard_clear(self) -> None:
                self.copied.clear()

            def clipboard_append(self, text: str) -> None:
                self.copied.append(text)

            def update(self) -> None:
                pass

        app = object.__new__(PetApp)
        app._boot = False
        app.state = "idle"
        app.last_state = "idle"
        app.msg = ""
        app.step = ""
        app.progress = None
        app.status_action = None
        app._say_action = None
        app.say_text = ""
        app.say_until = 0.0
        app.prefs = dict(self.config.DEFAULT_PREFS)
        app.root = _DummyRoot()
        app.sound = type("S", (), {"play": lambda _s, _k: True, "play_done_chime": lambda _s: True})()
        app.last_interact = 0.0
        app.last_agent_write = 0.0
        app.auto_mode = True
        app.phys_w = 220
        app.phys_h = 220
        app.phys_state = "ground"
        app.box_active = False
        app.facing = 1
        app.squish_started_at = 0.0
        app._drag = {"moved": False, "speed": 0.0, "last_t": None}
        patted: list[str] = []
        app._pat = lambda zone="head": patted.append(zone)

        self.storage.write_status(
            "failed",
            "单测失败",
            action={"type": "copy", "target": "AssertionError: boom", "label": "报错"},
        )
        app._poll_status()
        self.assertEqual(app.say_text, "单测失败")
        self.assertEqual(app._say_action["type"], "copy")

        # 点击气泡区域（y=30 -> ry=30/220 < 0.40）应执行复制动作，不触发摸头
        click_evt = types.SimpleNamespace(x=110, y=30)
        app.on_release(click_evt)
        self.assertEqual(patted, [])
        self.assertEqual(app.root.copied, ["AssertionError: boom"])
        self.assertIsNone(app._say_action)
        self.assertIn("已复制", app.say_text)

    def test_fullscreen_autohide_boss_key_and_hotkeys(self) -> None:
        """全屏自动避让、老板键隐藏/显示与全局快捷键开关回归。"""
        from xiaohei.app import PetApp

        self.assertTrue(self.config.DEFAULT_PREFS["auto_hide_fullscreen"])
        self.assertTrue(self.config.DEFAULT_PREFS["global_hotkeys"])
        self.assertIn("Ctrl+Alt+H", self.config.HOTKEY_HINT)

        class _DummyRoot:
            def __init__(self) -> None:
                self.hidden = False
                self.topmost_calls = 0

            def withdraw(self) -> None:
                self.hidden = True

            def deiconify(self) -> None:
                self.hidden = False

            def attributes(self, key: str, val) -> None:
                if key == "-topmost" and val:
                    self.topmost_calls += 1

            def after(self, _ms: int, _cb) -> None:
                pass

        app = object.__new__(PetApp)
        app.root = _DummyRoot()
        app.prefs = dict(self.config.DEFAULT_PREFS)
        app._manual_hidden = False
        app._fullscreen_hidden = False
        app._window_hidden = False
        app._fullscreen_check_at = 0.0
        app._last_render_key = ("dummy",)
        app.say_text = ""
        app.say_until = 0.0
        app._say_action = None
        app.hotkey_manager = None

        # 1. 全屏检测触发自动隐藏
        with patch.object(self.app_mod, "is_foreground_fullscreen", return_value=True):
            app._check_fullscreen_hide(now=10.0)
        self.assertTrue(app._fullscreen_hidden)
        self.assertTrue(app._window_hidden)
        self.assertTrue(app.root.hidden)

        # 退出全屏后自动恢复
        with patch.object(self.app_mod, "is_foreground_fullscreen", return_value=False):
            app._check_fullscreen_hide(now=12.0)
        self.assertFalse(app._fullscreen_hidden)
        self.assertFalse(app._window_hidden)
        self.assertFalse(app.root.hidden)

        # 2. 老板键手动隐藏后，即使退出全屏也保持隐藏，再次按键才恢复
        app._toggle_hide()
        self.assertTrue(app._manual_hidden)
        self.assertTrue(app.root.hidden)
        with patch.object(self.app_mod, "is_foreground_fullscreen", return_value=False):
            app._check_fullscreen_hide(now=15.0)
        self.assertTrue(app.root.hidden)

        app._toggle_hide()
        self.assertFalse(app._manual_hidden)
        self.assertFalse(app.root.hidden)
        self.assertIn("回来", app.say_text)

        # 3. 关闭 auto_hide_fullscreen 偏好时应立即解除全屏隐藏
        app._fullscreen_hidden = True
        app._apply_visibility()
        self.assertTrue(app.root.hidden)
        app._set_pref_value("auto_hide_fullscreen", False)
        self.assertFalse(app._fullscreen_hidden)
        self.assertFalse(app.root.hidden)

    def test_achievements_and_fishing_codex(self) -> None:
        """成就系统、垂钓图鉴统计、奖励好感与重复检测幂等性测试。"""
        from xiaohei.achievements import (
            ACHIEVEMENT_DEFS,
            ACHIEVEMENT_REWARD_AFFECTION,
            FISHING_CODEX_ITEMS,
            check_new_achievements,
            evaluate_achievements,
            evaluate_fishing_codex,
        )
        from xiaohei.app import PetApp

        self.assertEqual(len(FISHING_CODEX_ITEMS), 4)
        self.assertEqual(len(ACHIEVEMENT_DEFS), 10)

        # 1. 初始状态全部未解锁
        stats = self.storage.read_stats()
        self.assertTrue(all(not a["unlocked"] for a in evaluate_achievements(stats)))
        self.assertTrue(all(not c["collected"] for c in evaluate_fishing_codex(stats)))

        # 2. 达成初次撸猫 + 锦鲤附体
        stats["total_pats"] = 1
        stats["catches_koi"] = 1
        newly = check_new_achievements(stats)
        newly_ids = {item["id"] for item in newly}
        self.assertEqual(newly_ids, {"first_pat", "first_koi"})
        # 幂等：再次检测不再重复解锁
        self.assertEqual(check_new_achievements(stats), [])

        # 3. 集齐 4 种垂钓战利品解锁全图鉴钓王
        stats["catches_fish"] = 2
        stats["catches_slipper"] = 1
        stats["catches_can"] = 1
        codex = evaluate_fishing_codex(stats)
        self.assertTrue(all(c["collected"] for c in codex))
        newly2 = check_new_achievements(stats)
        self.assertEqual([item["id"] for item in newly2], ["fishing_collector"])

        # 4. PetApp._check_achievements 发放好感奖励并支持级联解锁 best_friend
        app = object.__new__(PetApp)
        app.stats = self.storage.read_stats()
        app.stats["total_pats"] = 1
        app.stats["affection"] = 96
        app.affection = 96
        app.sparkles = []
        app.hearts = []
        app.say_text = ""
        app.say_until = 0.0
        app._say_action = None
        app.sound = type("S", (), {"play": lambda _s, _k: True, "play_done_chime": lambda _s: True})()

        unlocked = app._check_achievements(save=True)
        unlocked_ids = {item["id"] for item in unlocked}
        self.assertEqual(unlocked_ids, {"first_pat", "best_friend"})
        self.assertEqual(app.affection, 96 + 2 * ACHIEVEMENT_REWARD_AFFECTION)
        self.assertIn("成就", app.say_text)

        # 5. 验证 settings_ui.py 已接入新偏好开关与成就图鉴模块
        with open(os.path.join(self.config.BASE_DIR, "xiaohei", "settings_ui.py"), "r", encoding="utf-8") as f:
            ui_src = f.read()
        for token in (
            "auto_hide_fullscreen",
            "global_hotkeys",
            "HOTKEY_HINT",
            "evaluate_achievements",
            "evaluate_fishing_codex",
            "_toggle_hide",
        ):
            self.assertIn(token, ui_src)

    def test_agent_linkage_v2_multisource_inbox_hooks_and_mcp(self) -> None:
        """Agent 联动 v2：多源优先级仲裁、TTL 清理、事件收件箱去重、code/rerun 动作、Hook 与 MCP。"""
        import json as _json
        import subprocess
        import sys as _sys

        import xiaohei.agent_bridge as bridge
        from xiaohei.app import PetApp
        from xiaohei.renderer import composite_frame, load_idle_frames

        t = 1000.0
        # 1. 多源优先级仲裁与轮切
        bridge.upsert_source_status("running", "pytest 执行中", step="3/10", source="cli", now=t)
        bridge.upsert_source_status(
            "waiting",
            "等你拍板啦~",
            action={"type": "focus", "target": "Antigravity", "label": "切回"},
            source="antigravity",
            now=t + 2,
        )
        snap = bridge.read_agent_snapshot(now=t + 3)
        self.assertEqual(snap["source"], "antigravity")
        self.assertEqual(snap["state"], "waiting")
        self.assertEqual(snap["active_count"], 2)
        self.assertEqual(bridge.cycle_active_source("antigravity", now=t + 3), "cli")

        # 2. 事件收件箱去重与清空
        bridge.clear_events()
        bridge.upsert_source_status("done", "构建成功", source="cli", now=t + 10)
        bridge.upsert_source_status("done", "构建成功", source="cli", now=t + 12)
        bridge.upsert_source_status(
            "failed", "测试报错",
            action={"type": "code", "target": "app.py:42", "label": "跳报错"},
            source="claude_code", now=t + 20,
        )
        evs = bridge.read_events(limit=10)
        self.assertEqual(len(evs), 2)
        self.assertEqual(evs[0]["action"]["type"], "code")
        bridge.clear_events()
        self.assertEqual(bridge.read_events(limit=10), [])

        # 3. 过期清理
        self.assertEqual(bridge.read_agent_snapshot(now=t + 3000.0)["active_count"], 0)

        # 4. 渲染状态色气泡 + 来源徽标 + 多任务底带角标
        frames = load_idle_frames()
        im_idle = composite_frame(cat=frames[0], state="idle", t=0.0, say_text="你好")
        im_wait = composite_frame(
            cat=frames[0], state="waiting", t=0.0, say_text="等你拍板",
            say_clickable=True, say_source="antigravity", active_agent_count=2,
        )
        im_fail = composite_frame(
            cat=frames[0], state="failed", t=0.0, say_text="构建失败",
            say_clickable=True, say_source="claude_code", active_agent_count=1,
        )
        self.assertNotEqual(im_idle.tobytes(), im_wait.tobytes())
        self.assertNotEqual(im_wait.tobytes(), im_fail.tobytes())

        # 5. PetApp 等待超时提醒、code/rerun 动作执行、点击底带切换来源
        app = object.__new__(PetApp)
        app.prefs = dict(self.config.DEFAULT_PREFS)
        app.prefs["waiting_remind_sec"] = 30
        app.state = "waiting"
        app.say_text = ""
        app.say_until = 0.0
        app._say_action = None
        app.status_action = {"type": "focus", "target": "Antigravity", "label": "切回"}
        app.squish_started_at = 0.0
        app.sound = type("S", (), {"play": lambda _s, _k: True})()
        app._waiting_since = 0.0
        app._waiting_reminded = False
        self.assertFalse(app._check_waiting_reminder(now=100.0))
        self.assertTrue(app._check_waiting_reminder(now=131.0))
        self.assertFalse(app._check_waiting_reminder(now=140.0))

        with patch("xiaohei.app.shutil.which", return_value="code"), patch("xiaohei.app.subprocess.Popen") as mp:
            self.assertTrue(app._execute_say_action({"type": "code", "target": "app.py:88", "label": "app.py"}))
            mp.assert_called_once_with(["code", "-g", "app.py:88"])
        if hasattr(os, "startfile"):
            with patch("xiaohei.app.shutil.which", return_value=None), patch("xiaohei.app.os.startfile") as ms:
                self.assertTrue(app._execute_say_action({"type": "code", "target": r"C:\demo\app.py:88:4", "label": "app.py"}))
                ms.assert_called_once_with(r"C:\demo\app.py")
        with patch("xiaohei.app.subprocess.Popen") as mp:
            self.assertTrue(app._execute_say_action({"type": "rerun", "target": "pytest", "cwd": ".", "label": "重跑"}))
            mp.assert_called_once_with("pytest", shell=True, cwd=".")

        bridge.upsert_source_status("running", "任务A", source="cli")
        bridge.upsert_source_status("waiting", "任务B", source="claude_code")
        app.active_source = "claude_code"
        app.active_agent_count = 2
        app.phys_w = 220
        app.phys_h = 220
        app.phys_state = "ground"
        app.box_active = False
        app.facing = 1
        app._drag = {"moved": False, "speed": 0.0, "last_t": None}
        app.root = type("R", (), {"winfo_x": lambda _s: 0, "winfo_y": lambda _s: 0})()
        app.on_release(types.SimpleNamespace(x=110, y=205))
        self.assertEqual(app.active_source, "cli")

        # 6. Claude Code / Antigravity Hook 与 MCP Server 协议校验
        base = self.config.BASE_DIR
        cc_hook = os.path.join(base, "hooks", "claude_code_pet_hook.py")
        ag_hook = os.path.join(base, "hooks", "antigravity_pet_hook.py")
        cc_example = os.path.join(base, "hooks", "claude_code_hooks.example.json")
        with open(cc_example, "r", encoding="utf-8") as f:
            cc_example_txt = f.read()
        self.assertIn("<PATH_TO_REPO>", cc_example_txt)
        self.assertNotIn("D:\\\\", cc_example_txt)
        env = dict(os.environ)
        env["XIAOHEI_PET_DIR"] = self.config.USER_PET_DIR
        subprocess.run(
            [_sys.executable, cc_hook],
            input=_json.dumps({"hook_event_name": "Notification", "message": "需要确认"}),
            text=True, encoding="utf-8", capture_output=True, env=env, check=True,
        )
        self.assertEqual(bridge.read_agent_snapshot()["sources"]["claude_code"]["state"], "waiting")

        import pet_ctl
        importlib.reload(pet_ctl)
        settings_file = os.path.join(self._tmp.name, "claude_settings.json")
        pet_ctl.install_claude_hooks(settings_file, cc_hook)
        pet_ctl.install_claude_hooks(settings_file, cc_hook)
        with open(settings_file, "r", encoding="utf-8") as f:
            merged = _json.load(f)
        self.assertEqual(len(merged["hooks"]["Stop"]), 1)

        ag_file = os.path.join(self._tmp.name, "ag_hooks.json")
        pet_ctl.install_antigravity_hooks(ag_file, ag_hook)
        with open(ag_file, "r", encoding="utf-8") as f:
            ag_merged = _json.load(f)
        self.assertIn("xiaohei-pet", ag_merged)

        # pet_ctl prefs 修改单个布尔开关不得抹除 pet_scale / accessory 等非布尔配置
        prefs = self.storage.read_prefs()
        prefs["pet_scale"] = 1.25
        prefs["accessory"] = "sunglasses"
        self.storage.write_prefs(prefs)
        pet_ctl.cmd_prefs("auto_hide_fullscreen", "false")
        reloaded = self.storage.read_prefs()
        self.assertFalse(reloaded["auto_hide_fullscreen"])
        self.assertAlmostEqual(reloaded["pet_scale"], 1.25)
        self.assertEqual(reloaded["accessory"], "sunglasses")

        import pet_mcp
        init_resp = pet_mcp.handle_rpc_request({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
        self.assertEqual(init_resp["result"]["serverInfo"]["name"], "xiaohei-desktop-pet")
        list_resp = pet_mcp.handle_rpc_request({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        self.assertIn("pet_notify", [tool["name"] for tool in list_resp["result"]["tools"]])
        bad_resp = pet_mcp.handle_rpc_request(
            {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "pet_set_status", "arguments": {"state": "running", "total": "abc"}}}
        )
        self.assertTrue(bad_resp["result"].get("isError"))


if __name__ == "__main__":
    unittest.main()
