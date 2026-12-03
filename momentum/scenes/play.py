"""The campaign gameplay scene."""
from __future__ import annotations

import math
import random
from collections import deque

import pygame

from .. import config
from ..app import Scene
from ..level import Goal, Level
from ..levels import LEVELS
from ..physics import MATERIAL_ORDER, MATERIALS, Ball, simulate_preview
from ..render import assets
from ..render.ambient import Ambient
from ..render.assets import blit_glow, draw_ball, glow
from ..render.camera import Camera
from ..render.particles import Particles
from ..render.terrain import TerrainRenderer
from ..render.ui import (Button, ease_back, ease_in_out, ease_out, gem_icon, keycap,
                         lerp_col, panel, star_icon, text)

W, H = config.WIDTH, config.HEIGHT
DT = config.PHYS_DT
MAX_DRAG = 230.0
MAX_SPEED = 1450.0
SPIN_STEP = 14.0

SURFACE_DUST = {
    "rock": None, "metal": (170, 180, 200), "neon": (255, 120, 240), "ice": (220, 245, 255),
    "snow": (255, 255, 255), "sand": (236, 196, 130), "wood": (170, 120, 70),
    "glass": (200, 240, 255), "belt": (150, 150, 160), "bouncy": (255, 200, 90),
    "bumper": (255, 120, 200),
}

GOLF_TERMS = {-3: "ALBATROSS", -2: "EAGLE", -1: "BIRDIE", 0: "PAR", 1: "BOGEY",
              2: "DOUBLE BOGEY", 3: "TRIPLE BOGEY"}


def fmt_time(t):
    m = int(t // 60)
    s = t - m * 60
    return f"{m}:{s:04.1f}"


class PlayScene(Scene):
    def __init__(self, app, index):
        super().__init__(app)
        self.index = index
        self.data = LEVELS[index]
        self.level = Level(self.data)
        self.world = self.level.world
        self.wi = self.level.world_index
        self.theme = config.WORLDS[self.wi]
        self.music = self.theme["music"]
        self.bg = app.background_for(self.wi)
        self.terrain = TerrainRenderer(self.level, self.theme)
        self.cam = Camera(self.level.w, self.level.h)
        self.cam.shake_scale = app.settings.get("shake", 0.8)
        self.parts = Particles()
        self.ambient = Ambient(self.theme["particles"])
        sx, sy = self.level.start
        self.ball = Ball(sx, sy, self.level.start_material)
        self.world.balls.append(self.ball)
        self.skins = {m: app.skin(m, self.wi) for m in MATERIAL_ORDER}
        if "vignette" not in app.cache:
            app.cache["vignette"] = assets.vignette(W, H, 0.6)
        self.vignette = app.cache["vignette"]
        self.shadow_img = self._shadow_sprite()
        self.state = "intro"
        self.state_t = 0.0
        self.strokes = 0
        self.gems = 0
        self.time = 0.0
        self.last_shot = (sx, sy, self.ball.mat.key)
        self.aim = None
        self.spin_level = 0
        self.preview = None
        self.preview_key = None
        self.trail = deque(maxlen=28)
        self.hitstop = 0.0
        self.accum = 0.0
        self.toasts = []
        self.flying = []
        self.frames = []
        self.rec_events = []
        self.shot_stats = self._new_shot_stats()
        self.paused = False
        self.pause_buttons = []
        self.pause_focus = 0
        self.results = None
        self.result_buttons = []
        self.result_focus = 0
        self.replay_t = 0.0
        self.replay_i = 0
        self.replay_ev = 0
        self.impact_g = 0.0
        self.impact_g_t = 0.0
        self.agl = 0.0
        self.agl_tick = 0
        self.ready_anim = 0.0
        self.fan_streaks = {id(f): [] for f in self.world.fans}
        self.portal_motes = []
        self.light = None
        if self.theme["lighting"]:
            self.light = pygame.Surface((W, H), pygame.SRCALPHA)
            self.light_hole = self._light_hole(220)
            self.light_hole_small = self._light_hole(110)
        self.cam.snap(self.level.goal.x, self.level.goal.y)
        self.minimap = None
        self.show_map = False
        self.drive_hint = 0.0
        self.mat_flash = 0.0
        self.goal_t = 0.0
        self.capture_from = None
        self.callouts = []
        self._shadow = None
        self.flash = 0.0
        self.flash_img = pygame.Surface((W, H))
        self.flash_img.fill((255, 255, 255))

    @staticmethod
    def _new_shot_stats():
        return {"bounces": 0, "walls": 0, "skips": 0, "air": 0.0, "max_speed": 0.0}

    # ------------------------------------------------------------ helpers
    def _shadow_sprite(self):
        s = pygame.Surface((96, 24), pygame.SRCALPHA)
        s.fill((0, 0, 0, 0))
        for i in range(10):
            k = i / 10
            layer = pygame.Surface((96, 24), pygame.SRCALPHA)
            pygame.draw.ellipse(layer, (0, 0, 0, int(30 + 14 * k)),
                                (k * 30, k * 7, 96 - k * 60, 24 - k * 14))
            s.blit(layer, (0, 0))
        return s

    def _light_hole(self, r):
        s = pygame.Surface((r * 2, r * 2), pygame.SRCALPHA)
        s.fill((0, 0, 0, 0))
        for i in range(24, 0, -1):
            k = i / 24
            a = int(255 * (1 - k) ** 1.4 * 0.95)
            pygame.draw.circle(s, (0, 0, 0, a), (r, r), int(r * k))
        return s

    def pan_of(self, x):
        return max(-1.0, min(1.0, ((x - self.cam.ox) / W - 0.5) * 1.6))

    def screen_of(self, x, y):
        return x - self.cam.ox, y - self.cam.oy

    def is_ready(self):
        b = self.ball
        if self.state != "play" or not b.alive:
            return False
        if b.stuck is not None:
            return True
        sp = b.speed()
        if sp < 45:
            return True
        if (self.world.time - b.touch_time) < 0.1:
            # speed relative to the surface (moving platforms, belts)
            rel = math.hypot(b.vx - b.svx, b.vy - b.svy)
            if rel < 110 or sp < 110:
                return True
        if b.water_frac > 0 and sp < 170:
            return True
        return False

    def toast(self, msg, color=config.ACCENT, size=46, life=1.6, sub=None):
        self.toasts.append({"text": msg, "color": color, "size": size, "t": 0.0,
                            "life": life, "sub": sub})
        if len(self.toasts) > 3:
            self.toasts.pop(0)

    # ------------------------------------------------------------ input
    def handle(self, ev):
        app = self.app
        if self.paused:
            self._handle_pause(ev)
            return
        if self.state == "results":
            self._handle_results(ev)
            return
        if self.state == "replay":
            if ev.type in (pygame.KEYDOWN, pygame.MOUSEBUTTONDOWN):
                self._end_replay()
            return
        if self.state == "intro":
            if ev.type in (pygame.KEYDOWN, pygame.MOUSEBUTTONDOWN):
                if ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE:
                    self._open_pause()
                    return
                self._start_play()
            return
        if ev.type == pygame.KEYDOWN:
            k = ev.key
            if k in (pygame.K_ESCAPE, pygame.K_p):
                if self.aim:
                    self.aim = None
                else:
                    self._open_pause()
            elif k == pygame.K_r:
                app.go(lambda: PlayScene(app, self.index))
            elif k in (pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4):
                self._switch_material(k - pygame.K_1)
            elif k in (pygame.K_q,):
                self._spin(-1)
            elif k in (pygame.K_e,):
                self._spin(1)
            elif k == pygame.K_TAB:
                self.show_map = True
        elif ev.type == pygame.KEYUP:
            if ev.key == pygame.K_TAB:
                self.show_map = False
        elif ev.type == pygame.MOUSEBUTTONDOWN:
            if ev.button == 1:
                slot = self._slot_at(ev.pos)
                if slot is not None:
                    self._switch_material(slot)
                    return
                if self.is_ready():
                    self.aim = {"start": ev.pos, "cur": ev.pos}
                    self.preview_key = None
            elif ev.button == 3:
                self.aim = None
            elif ev.button == 4:
                self._spin(1)
            elif ev.button == 5:
                self._spin(-1)
        elif ev.type == pygame.MOUSEMOTION:
            if self.aim:
                self.aim["cur"] = ev.pos
        elif ev.type == pygame.MOUSEBUTTONUP:
            if ev.button == 1 and self.aim:
                self._release_aim()
        elif ev.type == pygame.MOUSEWHEEL:
            pass

    def _spin(self, d):
        old = self.spin_level
        self.spin_level = max(-3, min(3, self.spin_level + d))
        if old != self.spin_level:
            self.app.audio.play("hover", 0.6)
            self.preview_key = None

    def _slot_at(self, pos):
        for i, r in self._slot_rects():
            if r.collidepoint(pos):
                return i
        return None

    def _slot_rects(self):
        mats = [m for m in MATERIAL_ORDER if m in self.level.materials]
        if len(mats) <= 1:
            return []
        out = []
        x = 26
        for m in mats:
            out.append((MATERIAL_ORDER.index(m), pygame.Rect(x, H - 92, 66, 66)))
            x += 76
        return out

    def _switch_material(self, idx):
        if idx >= len(MATERIAL_ORDER):
            return
        key = MATERIAL_ORDER[idx]
        if key not in self.level.materials or key == self.ball.mat.key:
            return
        b = self.ball
        if not b.alive or self.state not in ("play",):
            return
        b.set_material(key)
        self.mat_flash = 1.0
        ui = config.MATERIAL_UI[key]
        self.parts.ring(b.x, b.y, ui["glow"], 18, 70, 0.35, 4)
        self.parts.sparkle(b.x, b.y, ui["glow"], 10, 160)
        self.app.audio.play("switch", 0.8, self.pan_of(b.x))
        self.preview_key = None
        self._rec_event("switch", b.x, b.y, key)

    def _aim_vector(self):
        a = self.aim
        dx = a["start"][0] - a["cur"][0]
        dy = a["start"][1] - a["cur"][1]
        d = math.hypot(dx, dy)
        power = min(1.0, d / MAX_DRAG)
        if d < 1e-6:
            return 0.0, 0.0, 0.0
        return dx / d, dy / d, power

    def _launch_velocity(self):
        ux, uy, power = self._aim_vector()
        speed = power * MAX_SPEED
        vx, vy = ux * speed, uy * speed
        side = 1.0 if vx >= 0 else -1.0
        w = self.spin_level * SPIN_STEP * side
        return vx, vy, w, power

    def _release_aim(self):
        vx, vy, w, power = self._launch_velocity()
        self.aim = None
        if power < 0.05 or self.state != "play":
            return
        b = self.ball
        b.stuck = None
        b.vx, b.vy, b.w = vx, vy, w
        b.bounces = 0
        b.skips = 0
        b.air_time = 0.0
        self.strokes += 1
        self.last_shot = (b.x, b.y, b.mat.key)
        self.shot_stats = self._new_shot_stats()
        self.frames = []
        self.rec_events = []
        self._rec_event("launch", b.x, b.y, power)
        self.app.audio.play("launch", 0.4 + 0.5 * power, self.pan_of(b.x))
        self.parts.ring(b.x, b.y, (255, 255, 255), 20, 60 + 60 * power, 0.3, 3)
        self.cam.add_trauma(0.12 * power)
        self.drive_hint = 0.0

    # ------------------------------------------------------------ pause
    def _open_pause(self):
        app = self.app
        self.paused = True
        self.aim = None
        app.audio.silence_loops()
        app.audio.play("click", 0.6)
        cx = W // 2 - 190
        items = [("RESUME", self._close_pause), ("RESTART LEVEL", lambda: app.go(
            lambda: PlayScene(app, self.index))), ("SETTINGS", self._pause_settings),
                 ("LEVEL SELECT", self._to_select), ("MAIN MENU", self._to_title)]
        self.pause_buttons = [Button((cx, 250 + i * 70, 380, 56), lab, act, size=26)
                              for i, (lab, act) in enumerate(items)]
        self.pause_focus = 0

    def _close_pause(self):
        self.paused = False
        self.app.audio.play("back", 0.6)

    def _pause_settings(self):
        from .settings import SettingsScene
        app = self.app
        scene = self
        app.set_scene(SettingsScene(app, back=lambda: app.set_scene(scene)))

    def _to_select(self):
        from .select import SelectScene
        app = self.app
        app.go(lambda: SelectScene(app, self.wi))

    def _to_title(self):
        from .title import TitleScene
        app = self.app
        app.go(lambda: TitleScene(app))

    def _menu_nav(self, ev, buttons, focus):
        if ev.type == pygame.KEYDOWN:
            if ev.key in (pygame.K_DOWN, pygame.K_s):
                focus = (focus + 1) % len(buttons)
                self.app.audio.play("hover", 0.5)
            elif ev.key in (pygame.K_UP, pygame.K_w):
                focus = (focus - 1) % len(buttons)
                self.app.audio.play("hover", 0.5)
            elif ev.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER):
                b = buttons[focus]
                if b.enabled and b.action:
                    self.app.audio.play("click", 0.7)
                    b.action()
        elif ev.type == pygame.MOUSEMOTION:
            for i, b in enumerate(buttons):
                if b.contains(ev.pos) and i != focus:
                    focus = i
                    self.app.audio.play("hover", 0.4)
        elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
            for i, b in enumerate(buttons):
                if b.contains(ev.pos) and b.enabled and b.action:
                    self.app.audio.play("click", 0.7)
                    b.action()
                    break
        for i, b in enumerate(buttons):
            b.focused = i == focus
        return focus

    def _handle_pause(self, ev):
        if ev.type == pygame.KEYDOWN and ev.key in (pygame.K_ESCAPE, pygame.K_p):
            self._close_pause()
            return
        self.pause_focus = self._menu_nav(ev, self.pause_buttons, self.pause_focus)

    # ------------------------------------------------------------ states
    def enter(self):
        self.app.audio.silence_loops()
        try:
            pygame.mouse.set_cursor(pygame.SYSTEM_CURSOR_CROSSHAIR)
        except Exception:
            pass

    def exit(self):
        try:
            pygame.mouse.set_cursor(pygame.SYSTEM_CURSOR_ARROW)
        except Exception:
            pass
        self.app.audio.silence_loops()
        self.app.music and self.app.music.duck(1.0)

    def _start_play(self):
        self.state = "play"
        self.state_t = 0.0

    def _die(self, reason):
        b = self.ball
        if self.state != "play":
            return
        b.alive = False
        self.state = "dead"
        self.state_t = 0.0
        self.aim = None
        col = config.MATERIAL_UI[b.mat.key]["color"]
        self.parts.burst(b.x, b.y, col, 46, 560)
        self.cam.add_trauma(0.55)
        self.app.audio.play("death", 0.9, self.pan_of(b.x))
        self.hitstop = 0.08

    def _respawn(self):
        x, y, m = self.last_shot
        b = self.ball
        b.alive = True
        b.x, b.y = x, y
        b.vx = b.vy = b.w = 0.0
        b.stuck = None
        b.set_material(m)
        b.sq = b.sq_v = 0.0
        self.strokes += 1
        self.state = "play"
        self.state_t = 0.0
        self.trail.clear()
        self.parts.ring(x, y, (255, 255, 255), 50, 10, 0.4, 3)
        self.parts.text(x, y - 50, "+1 PENALTY", config.DANGER, 26)
        self.app.audio.play("switch", 0.7, self.pan_of(x))

    def _capture(self):
        g = self.level.goal
        b = self.ball
        self.state = "goal"
        self.state_t = 0.0
        g.captured = True
        self.capture_from = (b.x, b.y)
        self.aim = None
        self.app.audio.play("goal", 1.0, self.pan_of(g.x))
        self.parts.confetti(g.x, g.y, 110)
        self.parts.ring(g.x, g.y, config.ACCENT, 20, 220, 0.7, 6)
        self.parts.sparkle(g.x, g.y, (255, 255, 255), 30, 400)
        self.cam.add_trauma(0.35)
        self.flash = 0.55
        self._rec_event("goal", g.x, g.y, 0)
        self.app.music and self.app.music.duck(0.35)
        # style callouts
        st = self.shot_stats
        calls = []
        if self.strokes == 1:
            calls.append(("HOLE IN ONE!", config.ACCENT))
        if st["skips"] >= 1:
            calls.append((f"STONE SKIPPER x{st['skips']}", config.ACCENT2))
        if st["walls"] >= 1 and st["bounces"] >= 2:
            calls.append(("BANK SHOT", (255, 140, 220)))
        if st["bounces"] >= 5:
            calls.append((f"TRICK SHOT  {st['bounces']} BOUNCES", (160, 255, 160)))
        if st["air"] >= 1.6:
            calls.append((f"HANG TIME {st['air']:.1f}s", (190, 200, 255)))
        self.callouts = calls
        for i, (c, col) in enumerate(calls[:2]):
            self.toast(c, col, 40 if i == 0 else 30, 2.2)

    def _finish(self):
        par = self.level.par
        gems_total = len(self.level.gems)
        diff = self.strokes - par
        term = "HOLE IN ONE" if self.strokes == 1 else GOLF_TERMS.get(diff, f"+{diff}")
        score = 2500 + self.gems * 1000 + max(0, -diff) * 1500 + (750 if diff <= 0 else 0)
        score += int(max(0.0, 900 - self.time * 6))
        score += 400 * len(getattr(self, "callouts", []))
        score = max(0, score - max(0, diff) * 400)
        beaten = self.app.save.record(self.level.id, self.strokes, self.gems, self.time, score)
        medals = [True, self.strokes <= par, self.gems >= gems_total]
        self.results = {"term": term, "score": score, "beaten": beaten, "medals": medals,
                        "t": 0.0, "shown": 0, "par": par, "diff": diff}
        self.state = "results"
        self.state_t = 0.0
        app = self.app
        has_next = self.index + 1 < len(LEVELS)
        bx = W // 2 - 300
        acts = []
        if has_next:
            acts.append(("NEXT LEVEL", self._next))
        else:
            acts.append(("FINISH", self._ending))
        acts += [("WATCH REPLAY", self._start_replay), ("RETRY", lambda: app.go(
            lambda: PlayScene(app, self.index))), ("LEVEL SELECT", self._to_select)]
        self.result_buttons = []
        for i, (lab, act) in enumerate(acts):
            self.result_buttons.append(Button((bx + (i % 2) * 310, 520 + (i // 2) * 64, 290, 54),
                                              lab, act, size=22))
        self.result_focus = 0

    def _ending(self):
        from .ending import EndingScene
        app = self.app
        app.go(lambda: EndingScene(app))

    def _next(self):
        from .select import SelectScene
        app = self.app
        nxt = self.index + 1
        if nxt < len(LEVELS):
            if LEVELS[nxt]["world"] != self.wi:
                app.go(lambda: SelectScene(app, LEVELS[nxt]["world"], unlocked_world=True))
            else:
                app.go(lambda: PlayScene(app, nxt))

    def _handle_results(self, ev):
        if self.results is None or self.results["t"] < 0.8:
            return
        if ev.type == pygame.KEYDOWN:
            if ev.key == pygame.K_r:
                self._start_replay()
                return
            if ev.key == pygame.K_t:
                app = self.app
                app.go(lambda: PlayScene(app, self.index))
                return
            if ev.key == pygame.K_ESCAPE:
                self._to_select()
                return
        self.result_focus = self._menu_nav(ev, self.result_buttons, self.result_focus)

    # ------------------------------------------------------------ replay
    def _rec_event(self, kind, x, y, data):
        self.rec_events.append((self.world.time, kind, x, y, data))

    def _start_replay(self):
        if len(self.frames) < 2:
            return
        self.state = "replay"
        self.state_t = 0.0
        self.replay_t = self.frames[0][0]
        self.replay_i = 0
        self.replay_ev = 0
        self.trail.clear()
        self.parts.clear()
        self.app.audio.play("click", 0.6)

    def _end_replay(self):
        self.state = "results"
        self.results["t"] = 5.0
        self.trail.clear()
        for k in self.world.kinematics:
            k.update(self.world.time, 0.0)

    # ------------------------------------------------------------ update
    def update(self, dt):
        app = self.app
        self.cam.shake_scale = app.settings.get("shake", 0.8)
        if self.paused:
            mp = pygame.mouse.get_pos()
            for b in self.pause_buttons:
                b.update(dt, mp)
            return
        self.state_t += dt
        self.bg.update(dt)
        st = self.state
        b = self.ball
        if st == "intro":
            g = self.level.goal
            hold, travel = 0.7, 2.2
            k = ease_in_out((self.state_t - hold) / travel)
            tx = g.x + (b.x - g.x) * k
            ty = g.y + (b.y - g.y) * k
            self.cam.snap(tx, ty)
            if self.state_t > hold + travel + 0.4:
                self._start_play()
        elif st in ("play", "dead", "goal"):
            self._simulate(dt)
            if st == "dead" and self.state_t > 1.0:
                self._respawn()
            if st == "goal" and self.state_t > 1.9:
                self._finish()
            if self.state in ("play", "dead"):
                self.time += dt
            tx, ty = (b.x, b.y)
            if self.state == "goal":
                tx, ty = self.level.goal.x, self.level.goal.y
            self.cam.follow(tx, ty, dt, b.vx, b.vy, stiffness=4.2)
        elif st == "results":
            self.results["t"] += dt
            self._simulate_world_only(dt)
            mp = pygame.mouse.get_pos()
            for bt in self.result_buttons:
                bt.update(dt, mp)
            self._results_sounds()
        elif st == "replay":
            self._update_replay(dt)
        self.cam.update(dt)
        self.parts.update(dt)
        for wt in self.world.waters:
            wt.update_waves(dt)
        b.update_squash(dt)
        self.ambient.update(dt, self.cam.x, self.cam.y)
        for bm in self.level.bumpers:
            bm.flash = max(0.0, bm.flash - dt * 4)
        for pd in self.level.pads:
            pd.flash = max(0.0, pd.flash - dt * 4)
        for t in self.toasts:
            t["t"] += dt
        self.toasts = [t for t in self.toasts if t["t"] < t["life"]]
        for f in self.flying:
            f["t"] += dt
        self.flying = [f for f in self.flying if f["t"] < 0.8]
        self.impact_g_t = max(0.0, self.impact_g_t - dt)
        self.flash = max(0.0, self.flash - dt * 2.2)
        self.mat_flash = max(0.0, self.mat_flash - dt * 3)
        self.ready_anim += ((1.0 if self.is_ready() and not self.aim else 0.0) - self.ready_anim) * \
            min(1.0, dt * 8)
        self._update_fx(dt)
        self._update_audio(dt)
        if self.aim:
            self._update_preview()
        if self.state == "play" and self.is_ready() and self.strokes >= 1:
            self.drive_hint += dt

    def _simulate(self, dt):
        keys = pygame.key.get_pressed()
        scale = 1.0
        if self.state == "play" and not self.aim and (keys[pygame.K_SPACE] or keys[pygame.K_f]) \
                and not self.is_ready():
            scale = 3.0
        if self.state == "goal":
            scale = 0.45
        if self.hitstop > 0:
            self.hitstop -= dt
            return
        drive = 0.0
        if self.state == "play" and self.ball.alive:
            if keys[pygame.K_a] or keys[pygame.K_LEFT]:
                drive -= 1.0
            if keys[pygame.K_d] or keys[pygame.K_RIGHT]:
                drive += 1.0
        self.ball.drive = drive
        self.accum += dt * scale
        steps = 0
        while self.accum >= DT and steps < 14:
            self.accum -= DT
            steps += 1
            self._step()
            if self.state not in ("play", "dead", "goal"):
                break
        if steps >= 14:
            self.accum = 0.0

    def _simulate_world_only(self, dt):
        # keep moving platforms and water alive behind the results card
        self.accum += dt
        while self.accum >= DT:
            self.accum -= DT
            self.world.time += DT
            for k in self.world.kinematics:
                k.update(self.world.time, DT)

    def _step(self):
        w = self.world
        b = self.ball
        g = self.level.goal
        if self.state == "goal":
            # pull the ball into the portal centre
            k = min(1.0, self.state_t / 0.8)
            fx, fy = self.capture_from
            ang = self.state_t * 14
            rad = (1 - ease_out(k)) * math.hypot(fx - g.x, fy - g.y)
            b.x = g.x + math.cos(ang) * rad
            b.y = g.y + math.sin(ang) * rad
            b.w = 40.0
            b.angle += b.w * DT
            w.time += DT
            for kin in w.kinematics:
                kin.update(w.time, DT)
            self.frames.append((w.time, b.x, b.y, b.angle, b.sq, b.sq_nx, b.sq_ny, b.mat.key, 0, 0))
            return
        if not b.alive:
            w.time += DT
            for kin in w.kinematics:
                kin.update(w.time, DT)
            return
        w.step(DT)
        sp = b.speed()
        st = self.shot_stats
        if sp > st["max_speed"]:
            st["max_speed"] = sp
        if (w.time - b.touch_time) > 0.05:
            st["air"] = max(st["air"], b.air_time)
        else:
            b.air_time = 0.0
        self.frames.append((w.time, b.x, b.y, b.angle, b.sq, b.sq_nx, b.sq_ny, b.mat.key,
                            b.vx, b.vy))
        if len(self.frames) > 60 * config.PHYS_HZ:
            self.frames = self.frames[-60 * config.PHYS_HZ:]
        self._events()
        if not b.alive:
            return
        # gems
        for gem in self.level.gems:
            if not gem.collected and (gem.x - b.x) ** 2 + (gem.y - b.y) ** 2 < (b.r + 16) ** 2:
                gem.collected = True
                gem.time = w.time
                self.gems += 1
                self.parts.sparkle(gem.x, gem.y, (120, 240, 255), 18, 300)
                self.parts.ring(gem.x, gem.y, (120, 240, 255), 10, 70, 0.4, 3)
                self.app.audio.play("gem", 0.9, self.pan_of(gem.x))
                sx, sy = self.screen_of(gem.x, gem.y)
                self.flying.append({"x": sx, "y": sy, "t": 0.0, "slot": gem.index})
                self._rec_event("gem", gem.x, gem.y, gem.index)
        # goal
        if (g.x - b.x) ** 2 + (g.y - b.y) ** 2 < Goal.RADIUS ** 2:
            self._capture()

    def _events(self):
        w = self.world
        b = self.ball
        audio = self.app.audio
        for ev in w.events:
            t = ev["type"]
            if t == "impact":
                self._on_impact(ev)
                self._rec_event("impact", ev["x"], ev["y"], (ev["speed"], ev["nx"], ev["ny"],
                                                              ev["surface"].key, b.mat.key))
            elif t == "break":
                owner = ev["owner"]
                if owner.kind == "glass":
                    (ax, ay), (bx, by) = owner.data
                    for i in range(6):
                        k = i / 5
                        self.parts.shards(ax + (bx - ax) * k, ay + (by - ay) * k, ev["vx"], ev["vy"],
                                          (190, 235, 255), 6)
                    audio.play("glass", 1.0, self.pan_of(ev["x"]))
                    self.toast("SMASH!", (190, 235, 255), 40, 1.0)
                else:
                    x, y, s = owner.data
                    self.parts.shards(x, y, ev["vx"], ev["vy"], (170, 120, 70), 22, (5, 14))
                    self.parts.dust(x, y, 0, -1, (150, 110, 70), 1.2)
                    audio.play("crate", 1.0, self.pan_of(x))
                self.cam.add_trauma(0.4)
                self.hitstop = 0.05
                self._rec_event("break", ev["x"], ev["y"], owner)
            elif t == "splash":
                wt = ev["water"]
                sp = abs(ev["speed"])
                if wt is not None:
                    wt.disturb(ev["x"], (1 if not ev["out"] else -0.6) * min(600, sp) * 0.9, 2)
                if sp > 80:
                    self.parts.splash(ev["x"], ev["y"] - b.r, sp)
                    audio.play("splash_big" if sp > 450 else "splash", min(1.0, 0.3 + sp / 900),
                               self.pan_of(ev["x"]))
                    self._rec_event("splash", ev["x"], ev["y"] - b.r, sp)
            elif t == "skip":
                self.shot_stats["skips"] += 1
                self.parts.splash(ev["x"], ev["y"] + b.r * 0.5, 200)
                audio.play("skip", 0.9, self.pan_of(ev["x"]))
                for wt in w.waters:
                    if wt.x0 <= ev["x"] <= wt.x1:
                        wt.disturb(ev["x"], 220, 2)
                self.parts.text(ev["x"], ev["y"] - 40, f"SKIP x{b.skips}", config.ACCENT2, 24)
                self._rec_event("skip", ev["x"], ev["y"], 0)
            elif t in ("hazard", "fall"):
                self._die(t)
        w.events.clear()

    def _on_impact(self, ev):
        b = self.ball
        sp = ev["speed"]
        surf = ev["surface"]
        x, y, nx, ny = ev["x"], ev["y"], ev["nx"], ev["ny"]
        audio = self.app.audio
        mat = b.mat.key
        pan = self.pan_of(x)
        if ev.get("stick"):
            audio.impact("gel", max(200, sp), pan)
            self.parts.dust(x, y, nx, ny, (120, 255, 150), 0.6)
            return
        if surf.key == "bumper":
            owner = ev["shape"].owner
            if owner:
                owner.flash = 1.0
            audio.play("bumper", 0.9, pan)
            self.parts.ring(x, y, (255, 120, 220), 6, 50, 0.3, 4)
            self.parts.sparkle(x, y, (255, 140, 230), 8, 200)
            self.cam.add_trauma(0.15)
        elif surf.key == "bouncy":
            owner = ev["shape"].owner
            if owner:
                owner.flash = 1.0
            audio.play("pad", 0.9, pan)
            self.parts.ring(x, y, (255, 210, 90), 6, 60, 0.3, 4)
        else:
            audio.impact(mat, sp, pan)
            if surf.key == "glass" and sp > 120:
                audio.play("steel", min(1.0, sp / 1400), pan, variant=2)
        if sp > 120:
            self.shot_stats["bounces"] += 1
            if abs(ny) < 0.5:
                self.shot_stats["walls"] += 1
        amt = min(1.6, sp / 700)
        dcol = SURFACE_DUST.get(surf.key) or self.theme["terrain_top"]
        if sp > 140:
            self.parts.dust(x, y, nx, ny, dcol, amt * 0.8)
        if (mat == "steel" and sp > 260) or (surf.key in ("metal", "neon") and sp > 600):
            self.parts.sparks(x, y, nx, ny, (255, 220, 150), amt)
        if sp > 500:
            self.parts.ring(x, y, lerp_col(dcol, (255, 255, 255), 0.5), 8, 30 + sp * 0.04, 0.25, 2)
        if sp > 650:
            mass_k = 1.6 if mat == "steel" else 1.0
            self.cam.add_trauma(min(0.6, (sp - 600) / 1800 * mass_k))
        if sp > 1100 and mat == "steel":
            self.hitstop = 0.045
            self.flash = max(self.flash, 0.12)
        if b.max_g > 3.0:
            self.impact_g = b.max_g
            self.impact_g_t = 1.4
        b.max_g = 0.0

    def _update_replay(self, dt):
        fr = self.frames
        self.replay_t += dt * 0.5
        t0 = fr[0][0]
        i = int((self.replay_t - t0) / DT)
        if i >= len(fr) - 1:
            if self.state_t > 0.5:
                self._end_replay()
            return
        self.replay_i = i
        f = fr[i]
        b = self.ball
        b.x, b.y, b.angle, b.sq, b.sq_nx, b.sq_ny = f[1], f[2], f[3], f[4], f[5], f[6]
        b.mat = MATERIALS[f[7]]
        b.vx, b.vy = f[8], f[9]
        for k in self.world.kinematics:
            k.update(self.replay_t, 0.0)
        # replay sounds + particles
        evs = self.rec_events
        while self.replay_ev < len(evs) and evs[self.replay_ev][0] <= self.replay_t:
            et, kind, x, y, data = evs[self.replay_ev]
            self.replay_ev += 1
            pan = self.pan_of(x)
            if kind == "impact":
                sp, nx, ny, sk, mk = data
                if sk == "bumper":
                    self.app.audio.play("bumper", 0.8, pan)
                elif sk == "bouncy":
                    self.app.audio.play("pad", 0.8, pan)
                else:
                    self.app.audio.impact(mk, sp, pan)
                if sp > 140:
                    self.parts.dust(x, y, nx, ny, SURFACE_DUST.get(sk) or self.theme["terrain_top"],
                                    min(1.6, sp / 700) * 0.8)
            elif kind == "break":
                self.app.audio.play("glass" if data.kind == "glass" else "crate", 1.0, pan)
                self.parts.shards(x, y, 0, 0, (190, 235, 255) if data.kind == "glass"
                                  else (170, 120, 70), 30)
            elif kind == "splash":
                self.parts.splash(x, y, data)
                self.app.audio.play("splash", 0.6, pan)
            elif kind == "gem":
                self.parts.sparkle(x, y, (120, 240, 255), 18, 300)
                self.app.audio.play("gem", 0.8, pan)
            elif kind == "goal":
                self.parts.confetti(x, y, 80)
                self.app.audio.play("goal", 0.8, pan)
            elif kind == "launch":
                self.app.audio.play("launch", 0.7, pan)
            elif kind == "switch":
                self.app.audio.play("switch", 0.6, pan)
        self.cam.follow(b.x, b.y, dt, b.vx * 0.5, b.vy * 0.5, stiffness=3.5)

    def _results_sounds(self):
        r = self.results
        for i in range(3):
            t_pop = 0.9 + i * 0.35
            if r["shown"] == i and r["t"] >= t_pop:
                r["shown"] += 1
                if r["medals"][i]:
                    self.app.audio.play(f"star{i}", 0.9)

    def _update_fx(self, dt):
        b = self.ball
        if b.alive and self.state in ("play", "goal", "replay"):
            sp = math.hypot(b.vx, b.vy)
            if sp > 260 or self.state == "goal":
                self.trail.append((b.x, b.y))
            elif self.trail:
                self.trail.popleft()
            if b.water_frac > 0.2 and sp > 120 and random.random() < 0.5:
                self.parts.bubbles(b.x, b.y, 1)
            if sp > 1100 and random.random() < 0.5:
                a = random.uniform(0, math.tau)
                self.parts.streak(b.x + math.cos(a) * 30, b.y + math.sin(a) * 30, -b.vx * 0.3,
                                  -b.vy * 0.3, (180, 200, 255), 0.25, 1)
        # fan streaks
        for fan in self.world.fans:
            lst = self.fan_streaks.setdefault(id(fan), [])
            if random.random() < 0.6:
                lst.append([0.0, random.uniform(-0.45, 0.45) * fan.width, random.uniform(0.6, 1.0)])
            spd = fan.speed * 0.55
            for s in lst:
                s[0] += spd * dt * s[2]
            lst[:] = [s for s in lst if s[0] < fan.length]
        # portal motes
        g = self.level.goal
        if random.random() < 0.5:
            a = random.uniform(0, math.tau)
            self.portal_motes.append([a, random.uniform(70, 120), random.uniform(0.6, 1.0)])
        for m in self.portal_motes:
            m[0] += dt * 3.0
            m[1] -= dt * 90 * m[2]
        self.portal_motes = [m for m in self.portal_motes if m[1] > 8]
        g.spin += dt

    def _update_audio(self, dt):
        audio = self.app.audio
        b = self.ball
        if self.state not in ("play", "goal") or not b.alive:
            audio.silence_loops()
            return
        sp = b.speed()
        grounded = (self.world.time - b.touch_time) < 0.06 and b.stuck is None
        rv = 0.0
        if grounded and sp > 25:
            rv = min(1.0, sp / 650) * (0.25 if b.mat.key == "beach" else 0.7)
            if b.touch_surface is not None and b.touch_surface.key == "ice":
                rv *= 0.3
        audio.set_loop("roll", rv)
        audio.set_loop("wind", max(0.0, min(1.0, (sp - 450) / 1300)) * 0.55)
        fv = 0.0
        for fan in self.world.fans:
            d = math.hypot(fan.x - b.x, fan.y - b.y)
            fv = max(fv, max(0.0, 1 - d / 700) * 0.6)
        audio.set_loop("fan", fv)

    def _update_preview(self):
        vx, vy, w, power = self._launch_velocity()
        key = (round(vx / 6), round(vy / 6), w, self.ball.mat.key, int(self.ball.x), int(self.ball.y))
        if key == self.preview_key:
            return
        now = self.app.time
        if self.preview is not None and now - getattr(self, "_preview_t", 0.0) < 1 / 40:
            return  # throttle: at most 40 trajectory solves per second
        self._preview_t = now
        self.preview_key = key
        g = self.ball.copy()
        g.stuck = None
        g.vx, g.vy, g.w = vx, vy, w
        guide = self.app.settings.get("guide", 1.0)
        if guide <= 0.01 or power < 0.05:
            self.preview = None
            return
        dur = 0.35 + 1.25 * guide
        pts, hit, reason = simulate_preview(self.world, g, duration=dur, dt=1 / 60, max_points=120)
        self.preview = (pts, hit, reason)

    # ------------------------------------------------------------ draw
    def draw(self, surf):
        ox, oy = self.cam.ox, self.cam.oy
        self.bg.draw(surf, ox, oy, self.level.h)
        self.terrain.draw(surf, ox, oy)
        self._draw_entities(surf, ox, oy)
        self._draw_ball(surf, ox, oy)
        self._draw_water(surf, ox, oy)
        self.parts.draw(surf, ox, oy, self.app.fonts)
        self.ambient.draw(surf)
        if self.light is not None:
            self._draw_lighting(surf, ox, oy)
        surf.blit(self.vignette, (0, 0))
        if self.flash > 0.01:
            self.flash_img.set_alpha(int(255 * self.flash))
            surf.blit(self.flash_img, (0, 0))
        if self.aim and self.state == "play":
            self._draw_aim(surf, ox, oy)
        if self.state == "replay":
            self._draw_replay_overlay(surf)
        else:
            self._draw_hud(surf)
        self._draw_toasts(surf)
        if self.show_map:
            self._draw_map(surf)
        if self.state == "intro":
            self._draw_intro(surf)
        if self.state == "results":
            self._draw_results(surf)
        if self.paused:
            self._draw_pause(surf)

    def _draw_entities(self, surf, ox, oy):
        t = self.world.time
        th = self.theme
        fonts = self.app.fonts
        replay = self.state == "replay"
        rt = self.replay_t if replay else 1e18
        # hints
        for h in self.level.hints:
            sx, sy = h.x - ox, h.y - oy
            if -400 < sx < W + 400 and -60 < sy < H + 60:
                img = fonts.render(h.text, 18, (230, 240, 255), True)
                w = img.get_width() + 40
                r = pygame.Rect(0, 0, w, 36)
                r.center = (sx, sy)
                panel(surf, r, (8, 12, 26), 170, skew=10, accent=th["accent"])
                surf.blit(img, img.get_rect(center=(r.centerx + 6, r.centery)))
                pygame.draw.line(surf, th["accent"], (sx, r.bottom), (sx, r.bottom + 14), 2)
        # magnets
        for m in self.world.magnets:
            sx, sy = m.x - ox, m.y - oy
            if -300 < sx < W + 300 and -300 < sy < H + 300:
                active = self.ball.mat.magnetic and self.ball.alive
                fc = (90, 200, 255) if active else (110, 110, 150)
                for i in range(3):
                    ph = (t * 0.8 + i / 3) % 1.0
                    r = int(m.radius * (1 - ph))
                    col = lerp_col((10, 10, 20), fc, (1 - ph) * (0.8 if active else 0.35))
                    if r > 34:
                        pygame.draw.circle(surf, col, (int(sx), int(sy)), r, 1)
                self._draw_magnet(surf, sx, sy, t, active)
        # fans
        for fan in self.world.fans:
            sx, sy = fan.x - ox, fan.y - oy
            if not (-600 < sx < W + 600 and -600 < sy < H + 600):
                continue
            dx, dy = fan.dx, fan.dy
            px, py = -dy, dx
            hw = fan.width / 2
            for s in self.fan_streaks.get(id(fan), []):
                along, across, k = s
                x0 = sx + dx * along + px * across
                y0 = sy + dy * along + py * across
                f = 1 - along / fan.length
                c = lerp_col((0, 0, 0), (200, 230, 255), f * 0.7 * k)
                L = 26 * k
                pygame.draw.line(surf, c, (x0, y0), (x0 + dx * L, y0 + dy * L), 2)
            base = [(sx + px * hw - dx * 10, sy + py * hw - dy * 10),
                    (sx - px * hw - dx * 10, sy - py * hw - dy * 10),
                    (sx - px * hw + dx * 14, sy - py * hw + dy * 14),
                    (sx + px * hw + dx * 14, sy + py * hw + dy * 14)]
            pygame.draw.polygon(surf, (36, 40, 56), base)
            pygame.draw.polygon(surf, (120, 130, 160), base, 2)
            nb = 6
            for i in range(nb):
                a = t * 22 + i * math.tau / nb
                off = math.sin(a) * hw * 0.85
                wdt = abs(math.cos(a)) * 8 + 2
                bx_, by_ = sx + px * off + dx * 2, sy + py * off + dy * 2
                pygame.draw.line(surf, (190, 200, 220), (bx_ - dx * wdt, by_ - dy * wdt),
                                 (bx_ + dx * wdt, by_ + dy * wdt), 3)
            blit_glow(surf, sx + dx * 20, sy + dy * 20, int(hw * 0.8), (90, 160, 255), 0.35)
        # moving platforms
        for mv in self.level.movers:
            k = mv.kin
            pts = [(k.to_world(*p)) for p in mv.poly]
            spts = [(x - ox, y - oy) for x, y in pts]
            xs = [p[0] for p in spts]
            if max(xs) < -50 or min(xs) > W + 50:
                continue
            top = lerp_col(th["terrain_top"], (150, 160, 190), 0.5)
            pygame.draw.polygon(surf, lerp_col(th["terrain_bottom"], (60, 64, 80), 0.5), spts)
            pygame.draw.polygon(surf, th["outline"], spts, 3)
            n = len(spts)
            for i in range(n):
                a, bb = spts[i], spts[(i + 1) % n]
                if bb[0] - a[0] > 4 and abs(bb[1] - a[1]) < abs(bb[0] - a[0]) * 0.6:
                    pygame.draw.line(surf, th["rim"], a, bb, 4)
            cxm = sum(xs) / n
            cym = sum(p[1] for p in spts) / n
            pygame.draw.circle(surf, top, (int(cxm), int(cym)), 5)
            blit_glow(surf, cxm, cym, 18, th["accent"], 0.4)
        # conveyor belts
        for belt in self.level.belts:
            (ax, ay), (bx, by) = belt.a, belt.b
            sax, say, sbx, sby = ax - ox, ay - oy, bx - ox, by - oy
            if max(sax, sbx) < -50 or min(sax, sbx) > W + 50:
                continue
            pygame.draw.line(surf, (24, 26, 34), (sax, say), (sbx, sby), 18)
            pygame.draw.line(surf, (70, 74, 90), (sax, say), (sbx, sby), 12)
            L = math.hypot(bx - ax, by - ay)
            tx, ty = (bx - ax) / L, (by - ay) / L
            off = (t * belt.speed) % 30
            d = off
            col = (255, 196, 64) if belt.speed > 0 else (64, 220, 255)
            sgn = 1 if belt.speed > 0 else -1
            while d < L:
                cx_, cy_ = sax + tx * d, say + ty * d
                pygame.draw.line(surf, col, (cx_ - tx * 5 * sgn - ty * 4, cy_ - ty * 5 * sgn + tx * 4),
                                 (cx_, cy_), 2)
                pygame.draw.line(surf, col, (cx_ - tx * 5 * sgn + ty * 4, cy_ - ty * 5 * sgn - tx * 4),
                                 (cx_, cy_), 2)
                d += 30
            for (px_, py_) in ((sax, say), (sbx, sby)):
                pygame.draw.circle(surf, (40, 44, 56), (int(px_), int(py_)), 10)
                pygame.draw.circle(surf, (150, 156, 176), (int(px_), int(py_)), 10, 2)
        # pads
        for pd in self.level.pads:
            (ax, ay), (bx, by) = pd.a, pd.b
            c = lerp_col((255, 170, 60), (255, 255, 220), pd.flash)
            pygame.draw.line(surf, (40, 30, 20), (ax - ox, ay - oy), (bx - ox, by - oy), 18)
            pygame.draw.line(surf, c, (ax - ox, ay - oy), (bx - ox, by - oy), 12)
            pygame.draw.line(surf, (255, 240, 200), (ax - ox, ay - oy - 3), (bx - ox, by - oy - 3), 2)
            blit_glow(surf, (ax + bx) / 2 - ox, (ay + by) / 2 - oy, int(40 + 40 * pd.flash),
                      (255, 170, 60), 0.4 + pd.flash)
        # bumpers
        for bm in self.level.bumpers:
            sx, sy = bm.x - ox, bm.y - oy
            if -100 < sx < W + 100 and -100 < sy < H + 100:
                pop = 1 + bm.flash * 0.15
                r = int(bm.r * pop)
                pygame.draw.circle(surf, (40, 16, 50), (int(sx), int(sy)), r + 3)
                pygame.draw.circle(surf, lerp_col((220, 60, 190), (255, 230, 250), bm.flash),
                                   (int(sx), int(sy)), r)
                pygame.draw.circle(surf, (255, 200, 245), (int(sx), int(sy)), int(r * 0.62), 3)
                pygame.draw.circle(surf, (255, 255, 255), (int(sx - r * 0.3), int(sy - r * 0.35)),
                                   max(2, r // 6))
                blit_glow(surf, sx, sy, int(r * 2.2), (255, 80, 220), 0.35 + bm.flash)
        # breakables
        for br in self.level.breakables:
            broken = br.broken and (not replay or br.break_time <= rt)
            if broken:
                continue
            if br.kind == "glass":
                (ax, ay), (bx, by) = br.data
                a = (ax - ox, ay - oy)
                b2 = (bx - ox, by - oy)
                pygame.draw.line(surf, (60, 90, 120), a, b2, 14)
                pygame.draw.line(surf, (160, 215, 245), a, b2, 10)
                pygame.draw.line(surf, (240, 252, 255), (a[0] - 2, a[1]), (b2[0] - 2, b2[1]), 2)
                L = math.hypot(bx - ax, by - ay)
                for k in range(1, int(L // 40) + 1):
                    f = k * 40 / L
                    px_, py_ = a[0] + (b2[0] - a[0]) * f, a[1] + (b2[1] - a[1]) * f
                    pygame.draw.line(surf, (255, 255, 255), (px_ - 4, py_ + 6), (px_ + 4, py_ - 6), 1)
            else:
                x, y, s = br.data
                r = pygame.Rect(0, 0, s, s)
                r.center = (x - ox, y - oy)
                pygame.draw.rect(surf, (54, 34, 20), r.inflate(4, 4))
                pygame.draw.rect(surf, (168, 112, 62), r)
                for k in range(1, 4):
                    yy = r.top + k * s / 4
                    pygame.draw.line(surf, (120, 76, 40), (r.left, yy), (r.right, yy), 2)
                pygame.draw.line(surf, (110, 70, 36), r.topleft, r.bottomright, 5)
                pygame.draw.rect(surf, (210, 150, 90), r, 3)
        # goal portal
        g = self.level.goal
        sx, sy = g.x - ox, g.y - oy
        if -200 < sx < W + 200 and -200 < sy < H + 200:
            acc = th["accent"]
            blit_glow(surf, sx, sy, 120, acc, 0.55)
            blit_glow(surf, sx, sy, 60, (255, 255, 255), 0.35)
            pygame.draw.circle(surf, (6, 8, 18), (int(sx), int(sy)), 36)
            for i in range(3):
                rr = 44 + i * 9
                a0 = g.spin * (2.2 - i * 0.6) * (1 if i % 2 == 0 else -1)
                rect = pygame.Rect(sx - rr, sy - rr, rr * 2, rr * 2)
                col = acc if i != 1 else config.ACCENT
                for j in range(3):
                    s0 = a0 + j * math.tau / 3
                    pygame.draw.arc(surf, col, rect, s0, s0 + 1.3, 4 - i)
            for a, r, k in self.portal_motes:
                px_, py_ = sx + math.cos(a) * r, sy + math.sin(a) * r
                pygame.draw.circle(surf, lerp_col(acc, (255, 255, 255), 0.5), (int(px_), int(py_)), 2)
            for i in range(5):
                a = -g.spin * 4 + i * math.tau / 5
                pygame.draw.line(surf, lerp_col(acc, (0, 0, 0), 0.5),
                                 (sx + math.cos(a) * 8, sy + math.sin(a) * 8),
                                 (sx + math.cos(a + 0.9) * 32, sy + math.sin(a + 0.9) * 32), 2)
        # gems
        for gem in self.level.gems:
            visible = not gem.collected or (replay and gem.time > rt)
            if not visible:
                continue
            sx, sy = gem.x - ox, gem.y - oy + math.sin(t * 2.4 + gem.phase) * 5
            if -50 < sx < W + 50 and -50 < sy < H + 50:
                blit_glow(surf, sx, sy, 34, (60, 200, 255), 0.6)
                spin = abs(math.cos(t * 2.0 + gem.phase)) * 0.8 + 0.2
                gem_icon(surf, sx, sy, 15, (90, 230, 255), True, spin)
        # lava
        for (x0, y0, x1, y1) in self.level.hazard_zones:
            r = pygame.Rect(x0 - ox, y0 - oy, x1 - x0, y1 - y0)
            pygame.draw.rect(surf, (200, 40, 30), r)
            for i in range(int(r.w // 30) + 1):
                hx = r.x + i * 30
                hy = r.y + math.sin(t * 3 + i) * 3
                pygame.draw.circle(surf, (255, 140, 40), (int(hx), int(hy)), 10)
            blit_glow(surf, r.centerx, r.y, int(r.w / 2), (255, 90, 30), 0.4)

    def _draw_magnet(self, surf, sx, sy, t, active):
        """Horseshoe electromagnet mounted on a steel hub."""
        pygame.draw.circle(surf, (24, 26, 38), (int(sx), int(sy)), 28)
        pygame.draw.circle(surf, (120, 128, 150), (int(sx), int(sy)), 28, 2)
        # U-shaped core: arc opening downward
        rect = pygame.Rect(sx - 19, sy - 22, 38, 38)
        pygame.draw.arc(surf, (210, 50, 60), rect, 0.0, math.pi, 9)
        for side in (-1, 1):
            x = sx + side * 14.5
            pygame.draw.line(surf, (210, 50, 60), (x, sy - 3), (x, sy + 8), 9)
            pygame.draw.rect(surf, (225, 230, 240), (x - 5, sy + 8, 10, 9))
        if active:
            k = 0.5 + 0.5 * math.sin(t * 9)
            for side in (-1, 1):
                x = sx + side * 14.5
                pygame.draw.line(surf, lerp_col((60, 160, 255), (220, 245, 255), k),
                                 (x, sy + 19), (x + side * 3, sy + 26), 2)
            blit_glow(surf, sx, sy + 14, 54, (80, 170, 255), 0.45)

    def _draw_ball(self, surf, ox, oy):
        b = self.ball
        if not b.alive and self.state not in ("replay",):
            return
        skin = self.skins[b.mat.key]
        sx, sy = b.x - ox, b.y - oy
        ui = config.MATERIAL_UI[b.mat.key]
        # trail
        n = len(self.trail)
        if n > 2:
            pts = list(self.trail)
            for i in range(0, n - 1):
                k = i / n
                x, y = pts[i]
                blit_glow(surf, x - ox, y - oy, int(6 + 14 * k), ui["glow"], 0.12 + 0.35 * k)
        # contact shadow
        if self.agl_tick % 2 == 0:
            hit = self.world.raycast(b.x, b.y, b.x, b.y + 420)
            self._shadow = hit
            if hit:
                self.agl = (hit[2] - b.y - b.r) / config.PPM
            else:
                self.agl = 4.2
        self.agl_tick += 1
        hit = getattr(self, "_shadow", None)
        if hit and hit[4] < -0.4 and self.state != "goal":
            d = hit[2] - b.y
            k = max(0.0, 1.0 - d / 420)
            w = int(b.r * 2.6 * (0.5 + 0.5 * k))
            h = max(4, int(w * 0.26))
            img = pygame.transform.smoothscale(self.shadow_img, (w, h))
            img.set_alpha(int(220 * k))
            surf.blit(img, (hit[1] - ox - w / 2, hit[2] - oy - h / 2 + 2))
        # glow
        blit_glow(surf, sx, sy, int(b.r * 2.4), ui["glow"], 0.22 + 0.4 * self.mat_flash)
        if self.state == "goal":
            k = 1.0 - min(1.0, self.state_t / 0.85)
            if k <= 0.02:
                return
            img = skin.frame(b.angle)
            s = max(2, int(img.get_width() * k))
            img = pygame.transform.smoothscale(img, (s, s))
            surf.blit(img, (sx - s / 2, sy - s / 2))
            return
        sp = math.hypot(b.vx, b.vy)
        stretch = 0.0
        if (self.world.time - b.touch_time) > 0.05 and sp > 700:
            stretch = min(0.22, (sp - 700) / 4000)
        draw_ball(surf, skin, sx, sy, b.angle, b.sq, b.sq_nx, b.sq_ny, stretch, b.vx, b.vy)
        # ready pulse
        if self.ready_anim > 0.02 and self.state == "play":
            k = self.ready_anim
            ph = (self.app.time * 1.2) % 1.0
            r = int(b.r + 8 + ph * 22)
            col = lerp_col((0, 0, 0), (255, 255, 255), (1 - ph) * 0.55 * k)
            pygame.draw.circle(surf, col, (int(sx), int(sy)), r, 2)
        if b.stuck is not None and self.state == "play":
            pygame.draw.circle(surf, (120, 255, 150), (int(sx), int(sy)), int(b.r + 4), 1)

    def _water_depth_img(self, wt):
        key = id(wt)
        cache = self.__dict__.setdefault("_deep", {})
        img = cache.get(key)
        if img is None:
            h = int(wt.bottom - wt.top - 30)
            img = pygame.Surface((W + 40, max(1, h)), pygame.SRCALPHA)
            for y in range(0, h, 4):
                k = min(1.0, y / 360.0)
                img.fill((8, 40, 90, int(10 + 120 * k)), (0, y, W + 40, 4))
            cache[key] = img
        return img

    def _draw_water(self, surf, ox, oy):
        for wt in self.world.waters:
            x0 = max(wt.x0, ox - 20)
            x1 = min(wt.x1, ox + W + 20)
            if x1 <= x0 or wt.top - oy > H + 30 or wt.bottom - oy < -30:
                continue
            i0 = max(0, int((x0 - wt.x0) / wt.spacing))
            i1 = min(len(wt.h) - 1, int((x1 - wt.x0) / wt.spacing) + 1)
            top_y = wt.top - 26 - oy
            bot_y = min(H, wt.bottom - oy)
            if bot_y <= top_y:
                continue
            rect = pygame.Rect(int(wt.x0 + i0 * wt.spacing - ox), int(top_y),
                               int((i1 - i0) * wt.spacing) + 2, int(bot_y - top_y) + 1)
            if rect.w <= 0 or rect.h <= 0:
                continue
            layer = pygame.Surface(rect.size, pygame.SRCALPHA)
            pts = []
            for i in range(i0, i1 + 1):
                x = wt.x0 + i * wt.spacing - ox - rect.x
                y = wt.top + wt.h[i] - oy - rect.y
                pts.append((x, y))
            poly = pts + [(pts[-1][0], rect.h), (pts[0][0], rect.h)]
            pygame.draw.polygon(layer, (34, 118, 196, 118), poly)
            band = [(x, y + 16) for x, y in reversed(pts)]
            pygame.draw.polygon(layer, (130, 215, 255, 70), pts + band)
            pygame.draw.lines(layer, (225, 248, 255, 235), False, pts, 2)
            surf.blit(layer, rect.topleft)
            deep = self._water_depth_img(wt)
            dy = int(wt.top + 30 - oy)
            skip = max(0, -dy)
            surf.blit(deep, (rect.x, dy + skip),
                      area=pygame.Rect(0, skip, rect.w, max(0, H - dy - skip)))
            # caustic shimmer on the surface
            t = self.world.time
            for i in range(i0, i1, 6):
                x = wt.x0 + i * wt.spacing - ox
                y = wt.top + wt.h[i] - oy
                a = 0.5 + 0.5 * math.sin(t * 2 + i * 0.7)
                blit_glow(surf, x, y + 4, 14, (120, 200, 255), 0.25 * a)

    def _draw_lighting(self, surf, ox, oy):
        L = self.light
        L.fill((0, 0, 8, 150))
        b = self.ball
        holes = []
        if b.alive or self.state == "replay":
            holes.append((b.x - ox, b.y - oy, self.light_hole))
        g = self.level.goal
        holes.append((g.x - ox, g.y - oy, self.light_hole))
        for gem in self.level.gems:
            if not gem.collected:
                holes.append((gem.x - ox, gem.y - oy, self.light_hole_small))
        for bm in self.level.bumpers:
            holes.append((bm.x - ox, bm.y - oy, self.light_hole_small))
        for m in self.world.magnets:
            holes.append((m.x - ox, m.y - oy, self.light_hole_small))
        for fan in self.world.fans:
            holes.append((fan.x - ox, fan.y - oy, self.light_hole_small))
        for x, y, img in holes:
            r = img.get_width() / 2
            if -r < x < W + r and -r < y < H + r:
                L.blit(img, (x - r, y - r), special_flags=pygame.BLEND_RGBA_SUB)
        surf.blit(L, (0, 0))

    # ------------------------------------------------------------ aim
    def _draw_aim(self, surf, ox, oy):
        b = self.ball
        sx, sy = b.x - ox, b.y - oy
        vx, vy, w, power = self._launch_velocity()
        fonts = self.app.fonts
        # slingshot band from mouse to ball
        a = self.aim
        mx, my = a["cur"]
        pygame.draw.line(surf, (255, 255, 255), (sx, sy), (sx - (a["start"][0] - mx),
                                                           sy - (a["start"][1] - my)), 1)
        col = lerp_col((90, 255, 150), (255, 210, 60), min(1, power * 1.6))
        if power > 0.62:
            col = lerp_col((255, 210, 60), (255, 70, 90), (power - 0.62) / 0.38)
        # trajectory dots
        if self.preview:
            pts, hit, reason = self.preview
            n = len(pts)
            for i in range(2, n, 2):
                x, y = pts[i]
                k = 1 - i / n
                after = hit is not None and i > hit
                c = lerp_col((0, 0, 0), (170, 230, 255) if after else (255, 255, 255),
                             0.25 + 0.75 * k)
                pygame.draw.circle(surf, c, (int(x - ox), int(y - oy)), max(1, int(2 + 2.5 * k)))
            if hit is not None and hit < n:
                hx, hy = pts[hit]
                pygame.draw.circle(surf, col, (int(hx - ox), int(hy - oy)), 9, 2)
            ex, ey = pts[-1]
            if reason == "hazard":
                pygame.draw.line(surf, config.DANGER, (ex - ox - 8, ey - oy - 8), (ex - ox + 8, ey - oy + 8), 3)
                pygame.draw.line(surf, config.DANGER, (ex - ox - 8, ey - oy + 8), (ex - ox + 8, ey - oy - 8), 3)
            elif reason == "stick":
                pygame.draw.circle(surf, (120, 255, 150), (int(ex - ox), int(ey - oy)), 10, 2)
        # power ring
        rect = pygame.Rect(sx - 38, sy - 38, 76, 76)
        pygame.draw.circle(surf, (20, 24, 40), (int(sx), int(sy)), 38, 6)
        if power > 0.01:
            pygame.draw.arc(surf, col, rect, math.pi / 2 - power * math.tau, math.pi / 2, 6)
        # arrow
        ux, uy, _p = self._aim_vector()
        L = 46 + power * 70
        tipx, tipy = sx + ux * L, sy + uy * L
        pygame.draw.line(surf, col, (sx + ux * 42, sy + uy * 42), (tipx, tipy), 4)
        px, py = -uy, ux
        pygame.draw.polygon(surf, col, [(tipx + ux * 14, tipy + uy * 14), (tipx + px * 9, tipy + py * 9),
                                        (tipx - px * 9, tipy - py * 9)])
        # readout
        speed_kmh = power * MAX_SPEED / config.PPM * 3.6
        ang = math.degrees(math.atan2(-uy, ux))
        lab = f"{int(power * 100)}%   {speed_kmh:.0f} KM/H   {ang:+.0f}°"
        text(surf, fonts, lab, 18, (255, 255, 255), (sx, sy - 70), "midbottom", True)
        if self.spin_level:
            kind = "TOPSPIN" if self.spin_level > 0 else "BACKSPIN"
            rpm = abs(w) * 60 / math.tau
            text(surf, fonts, f"{kind} {abs(self.spin_level)}  ·  {rpm:.0f} RPM", 16,
                 (255, 200, 90) if self.spin_level > 0 else (120, 210, 255),
                 (sx, sy - 92), "midbottom", True)
            # spin arc arrow around the ball
            d = 1 if w > 0 else -1
            for i in range(abs(self.spin_level)):
                rr = 26 + i * 5
                a0 = self.app.time * 4 * d
                arc_rect = pygame.Rect(sx - rr, sy - rr, rr * 2, rr * 2)
                pygame.draw.arc(surf, (255, 200, 90) if self.spin_level > 0 else (120, 210, 255),
                                arc_rect, -a0, -a0 + 2.2, 2)

    # ------------------------------------------------------------ HUD
    def _draw_hud(self, surf):
        fonts = self.app.fonts
        th = self.theme
        lv = self.level
        # level tag
        panel(surf, (18, 16, 420, 74), (8, 10, 24), 200, skew=16, accent=th["accent"], accent_w=8)
        text(surf, fonts, lv.id, 34, th["accent"], (48, 22), bold=True)
        text(surf, fonts, lv.name, 26, (255, 255, 255), (120, 26), bold=True)
        text(surf, fonts, f"PAR {lv.par}", 16, (170, 180, 210), (122, 60), bold=True)
        # stroke pips
        x = 190
        for i in range(max(lv.par, self.strokes)):
            filled = i < self.strokes
            over = i >= lv.par
            c = (config.DANGER if over else config.ACCENT) if filled else (60, 66, 92)
            pygame.draw.circle(surf, c, (x + i * 18, 70), 6)
            if not filled:
                pygame.draw.circle(surf, (100, 110, 140), (x + i * 18, 70), 6, 1)
        text(surf, fonts, f"STROKES {self.strokes}", 16, (220, 228, 250), (x + max(lv.par, self.strokes)
                                                                           * 18 + 6, 60), bold=True)
        # gems + time (top right)
        panel(surf, (W - 300, 16, 282, 74), (8, 10, 24), 200, skew=16, accent=(90, 230, 255),
              accent_w=8)
        for i, gem in enumerate(lv.gems):
            got = gem.collected and not any(f["slot"] == i for f in self.flying)
            gem_icon(surf, W - 262 + i * 34, 42, 12, (90, 230, 255), got)
        text(surf, fonts, fmt_time(self.time), 26, (255, 255, 255), (W - 40, 34), "topright",
             bold=True, mono=False)
        text(surf, fonts, "TIME", 13, (150, 160, 190), (W - 40, 20), "topright", shadow=False)
        # flying gems to HUD
        for f in self.flying:
            k = ease_in_out(f["t"] / 0.8)
            tx, ty = W - 262 + f["slot"] * 34, 42
            x = f["x"] + (tx - f["x"]) * k
            y = f["y"] + (ty - f["y"]) * k - math.sin(k * math.pi) * 120
            blit_glow(surf, x, y, 30, (90, 230, 255), 0.8)
            gem_icon(surf, x, y, 12 + 6 * (1 - k), (150, 240, 255), True)
        # material selector
        rects = self._slot_rects()
        for idx, r in rects:
            key = MATERIAL_ORDER[idx]
            cur = key == self.ball.mat.key
            ui = config.MATERIAL_UI[key]
            panel(surf, r, (8, 10, 24), 210 if cur else 150, skew=8,
                  accent=ui["color"] if cur else None)
            if cur:
                pygame.draw.rect(surf, ui["color"], r.inflate(4, 4), 2, border_radius=4)
            img = self.skins[key].frames[0]
            surf.blit(img, img.get_rect(center=(r.centerx + 3, r.centery - 2)))
            keycap(surf, fonts, str(idx + 1), r.x + 2, r.y - 10, 12)
        if rects:
            cur = config.MATERIAL_UI[self.ball.mat.key]
            x = rects[-1][1].right + 18
            text(surf, fonts, cur["label"], 22, cur["color"], (x, H - 80), bold=True)
            text(surf, fonts, cur["blurb"], 14, (180, 190, 215), (x, H - 52), shadow=False)
        # telemetry
        if self.app.settings.get("telemetry", True):
            b = self.ball
            pw, ph = 250, 104
            px0, py0 = W - pw - 18, H - ph - 18
            panel(surf, (px0, py0, pw, ph), (8, 10, 24), 190, skew=14, accent=th["accent"])
            sp = b.speed() / config.PPM * 3.6 if b.alive else 0.0
            rpm = b.w * 60 / math.tau if b.alive else 0.0
            rows = [("SPEED", f"{sp:5.1f}", "KM/H"), ("SPIN", f"{abs(rpm):4.0f}",
                                                       "RPM " + ("CW" if rpm > 1 else "CCW" if rpm < -1 else "")),
                    ("AIR", f"{max(0.0, self.agl):4.2f}", "M")]
            for i, (lab, val, unit) in enumerate(rows):
                y = py0 + 12 + i * 28
                text(surf, fonts, lab, 13, (140, 150, 185), (px0 + 30, y + 6), shadow=False)
                text(surf, fonts, val, 22, (255, 255, 255), (px0 + 170, y), "topright", True,
                     mono=True)
                text(surf, fonts, unit, 13, (140, 150, 185), (px0 + 176, y + 7), shadow=False)
            # speed bar
            k = min(1.0, b.speed() / 1600) if b.alive else 0
            pygame.draw.rect(surf, (40, 46, 70), (px0 + 30, py0 + ph - 10, pw - 60, 3))
            pygame.draw.rect(surf, th["accent"], (px0 + 30, py0 + ph - 10, int((pw - 60) * k), 3))
            if self.impact_g_t > 0:
                a = min(1.0, self.impact_g_t * 2)
                text(surf, fonts, f"IMPACT {self.impact_g:4.1f} G", 18,
                     lerp_col((0, 0, 0), (255, 200, 90), a), (px0 + pw - 20, py0 - 8),
                     "bottomright", True)
        # status line
        if self.state == "play":
            fonts = self.app.fonts
            if self.is_ready():
                msg = "READY  ·  DRAG TO AIM  ·  WHEEL / Q E: SPIN"
                if len(self.level.materials) > 1:
                    msg += "  ·  1-4: MATERIAL"
                c = (220, 230, 255)
            else:
                msg = "IN MOTION  ·  HOLD SPACE TO FAST-FORWARD  ·  A / D: NUDGE"
                c = (150, 160, 190)
            text(surf, fonts, msg, 15, c, (W / 2, H - 28), "midbottom", True)
        if self.state == "dead":
            text(surf, self.app.fonts, "BALL LOST", 40, config.DANGER, (W / 2, H / 2 - 40),
                 "center", True)

    def _draw_toasts(self, surf):
        fonts = self.app.fonts
        y = 150
        for t in self.toasts:
            k = t["t"]
            pop = ease_back(k / 0.25)
            fade = 1.0 - max(0.0, (k - t["life"] + 0.35) / 0.35)
            size = max(8, int(t["size"] * (0.6 + 0.4 * pop)))
            text(surf, fonts, t["text"], size, t["color"], (W / 2, y), "midtop", True,
                 alpha=int(255 * max(0, fade)))
            y += t["size"] + 8

    def _draw_map(self, surf):
        lv = self.level
        if self.minimap is None:
            scale = min(900 / lv.w, 440 / lv.h)
            mw, mh = int(lv.w * scale), int(lv.h * scale)
            mm = pygame.Surface((mw, mh), pygame.SRCALPHA)
            for (tx, ty), tile in self.terrain.tiles.items():
                tw, th_ = tile.get_size()
                img = pygame.transform.smoothscale(tile, (max(1, int(tw * scale) + 1),
                                                          max(1, int(th_ * scale) + 1)))
                mm.blit(img, (int(tx * 512 * scale), int(ty * 512 * scale)))
            self.minimap = (mm, scale)
        mm, scale = self.minimap
        r = mm.get_rect(center=(W / 2, H / 2))
        shade = pygame.Surface((W, H), pygame.SRCALPHA)
        shade.fill((4, 6, 14, 200))
        surf.blit(shade, (0, 0))
        panel(surf, r.inflate(40, 70).move(0, -10), (10, 14, 30), 230, skew=0,
              accent=self.theme["accent"])
        surf.blit(mm, r)
        g = lv.goal
        pygame.draw.circle(surf, self.theme["accent"], (int(r.x + g.x * scale), int(r.y + g.y * scale)), 7, 2)
        for gem in lv.gems:
            if not gem.collected:
                gem_icon(surf, r.x + gem.x * scale, r.y + gem.y * scale, 6)
        b = self.ball
        pygame.draw.circle(surf, (255, 255, 255), (int(r.x + b.x * scale), int(r.y + b.y * scale)), 5)
        c = self.cam
        pygame.draw.rect(surf, (255, 255, 255), (r.x + c.ox * scale, r.y + c.oy * scale, W * scale,
                                                 H * scale), 1)
        text(surf, self.app.fonts, "LEVEL MAP", 20, (255, 255, 255), (r.x, r.y - 40), bold=True)

    def _draw_intro(self, surf):
        fonts = self.app.fonts
        th = self.theme
        t = self.state_t
        k_in = ease_out(t / 0.5)
        k_out = 1.0 - ease_in_out((t - 2.6) / 0.5)
        k = min(k_in, k_out)
        if k <= 0:
            return
        x = -620 + 620 * k
        panel(surf, (x - 20, 470, 700, 150), (8, 10, 24), 225, skew=30, accent=th["accent"],
              accent_w=12)
        text(surf, fonts, f"WORLD {self.wi + 1}  ·  {th['name']}", 16, th["accent"], (x + 50, 488),
             bold=True)
        text(surf, fonts, f"{self.level.id}", 54, (255, 255, 255), (x + 48, 508), bold=True)
        text(surf, fonts, self.level.name, 40, (255, 255, 255), (x + 150, 516), bold=True)
        gems = len(self.level.gems)
        text(surf, fonts, f"PAR {self.level.par}   ·   {gems} GEMS   ·   "
                          f"{' / '.join(config.MATERIAL_UI[m]['label'] for m in self.level.materials)}",
             17, (180, 190, 220), (x + 52, 580), bold=True)
        best = self.app.save.best(self.level.id)
        if best:
            text(surf, fonts, f"BEST  {best['strokes']} STROKES  ·  {best['gems']}/{gems} GEMS",
                 15, config.ACCENT, (x + 52, 604), shadow=False)
        a = int(140 + 110 * math.sin(self.app.time * 4))
        text(surf, fonts, "CLICK TO SKIP", 14, (a, a, a), (W - 30, H - 30), "bottomright")
        # letterbox
        bar = int(46 * k)
        surf.fill((0, 0, 0), (0, 0, W, bar))
        surf.fill((0, 0, 0), (0, H - bar, W, bar))

    def _draw_results(self, surf):
        r = self.results
        fonts = self.app.fonts
        t = r["t"]
        dim = pygame.Surface((W, H), pygame.SRCALPHA)
        dim.fill((4, 6, 14, int(170 * ease_out(t / 0.4))))
        surf.blit(dim, (0, 0))
        k = ease_back(t / 0.5)
        cx = W / 2
        y0 = 70 + (1 - k) * 60
        alpha = int(255 * min(1.0, t / 0.3))
        text(surf, fonts, "LEVEL CLEAR", 22, self.theme["accent"], (cx, y0), "midtop", True, alpha=alpha)
        text(surf, fonts, r["term"], 76, config.ACCENT if r["diff"] <= 0 else (255, 255, 255),
             (cx, y0 + 26), "midtop", True, alpha=alpha)
        # stat rows
        rows = [("STROKES", f"{self.strokes}  /  PAR {r['par']}", r["beaten"]["strokes"]),
                ("GEMS", f"{self.gems} / {len(self.level.gems)}", r["beaten"]["gems"]),
                ("TIME", fmt_time(self.time), r["beaten"]["time"])]
        for i, (lab, val, rec) in enumerate(rows):
            kk = ease_out((t - 0.3 - i * 0.1) / 0.35)
            if kk <= 0:
                continue
            y = y0 + 130 + i * 44
            xoff = (1 - kk) * 80
            panel(surf, (cx - 300 + xoff, y, 600, 38), (10, 14, 32), int(200 * kk), skew=10)
            text(surf, fonts, lab, 16, (150, 160, 190), (cx - 270 + xoff, y + 19), "midleft", True)
            text(surf, fonts, val, 24, (255, 255, 255), (cx + 260 + xoff, y + 19), "midright", True)
            if rec and self.app.save.best(self.level.id):
                text(surf, fonts, "NEW BEST", 13, config.GOOD, (cx + 40 + xoff, y + 19), "midleft", True)
        # score
        sk = min(1.0, max(0.0, (t - 0.6) / 0.9))
        score = int(r["score"] * ease_out(sk))
        text(surf, fonts, f"{score:,}".replace(",", " "), 44, (255, 255, 255), (cx, y0 + 270),
             "midtop", True)
        text(surf, fonts, "SCORE", 14, (150, 160, 190), (cx, y0 + 318), "midtop", False)
        # medals
        labels = ["CLEAR", f"PAR {r['par']}", "ALL GEMS"]
        for i in range(3):
            t_pop = 0.9 + i * 0.35
            kk = ease_back((t - t_pop) / 0.3)
            x = cx - 120 + i * 120
            y = y0 + 360
            if kk <= 0:
                star_icon(surf, x, y, 22, filled=False)
                continue
            if r["medals"][i]:
                blit_glow(surf, x, y, int(46 * kk), config.ACCENT, 0.6)
                star_icon(surf, x, y, 26 * kk)
            else:
                star_icon(surf, x, y, 22, filled=False)
            text(surf, fonts, labels[i], 13, (200, 210, 235), (x, y + 30), "midtop", False)
        if t > 0.8:
            for b in self.result_buttons:
                b.draw(surf, fonts)
            text(surf, fonts, "ENTER: SELECT   ·   R: REPLAY   ·   T: RETRY   ·   ESC: LEVELS", 14,
                 (140, 150, 180), (cx, H - 22), "midbottom", False)

    def _draw_pause(self, surf):
        dim = pygame.Surface((W, H), pygame.SRCALPHA)
        dim.fill((4, 6, 14, 190))
        surf.blit(dim, (0, 0))
        fonts = self.app.fonts
        text(surf, fonts, "PAUSED", 64, (255, 255, 255), (W / 2, 120), "midtop", True)
        text(surf, fonts, f"{self.level.id}  ·  {self.level.name}", 18, self.theme["accent"],
             (W / 2, 196), "midtop", True)
        for b in self.pause_buttons:
            b.draw(surf, fonts)

    def _draw_replay_overlay(self, surf):
        fonts = self.app.fonts
        bar = 54
        surf.fill((0, 0, 0), (0, 0, W, bar))
        surf.fill((0, 0, 0), (0, H - bar, W, bar))
        blink = int(self.app.time * 2) % 2 == 0
        panel(surf, (30, 70, 210, 46), (200, 30, 50), 230, skew=12)
        if blink:
            pygame.draw.circle(surf, (255, 255, 255), (66, 93), 7)
        text(surf, fonts, "REPLAY", 26, (255, 255, 255), (84, 93), "midleft", True)
        text(surf, fonts, "0.5x  ·  FINAL SHOT", 16, (200, 210, 235), (260, 93), "midleft", True)
        text(surf, fonts, "PRESS ANY KEY TO SKIP", 14, (150, 160, 190), (W - 30, H - 18), "bottomright")
        fr = self.frames
        if fr:
            k = self.replay_i / max(1, len(fr) - 1)
            pygame.draw.rect(surf, (60, 60, 80), (30, H - 30, 400, 4))
            pygame.draw.rect(surf, config.ACCENT, (30, H - 30, int(400 * k), 4))
