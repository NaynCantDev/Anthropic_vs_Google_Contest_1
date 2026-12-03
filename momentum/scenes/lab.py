"""Physics Lab: a free sandbox to poke the simulation and watch the energy."""
from __future__ import annotations

import math
import random
from collections import deque

import pygame

from .. import config
from ..app import Scene
from ..physics import GRAVITY, MATERIAL_ORDER, Ball, Fan, Segment, Water, World
from ..render.assets import blit_glow, draw_ball
from ..render.particles import Particles
from ..render.terrain import TerrainRenderer
from ..render.ui import keycap, lerp_col, panel, text

W, H = config.WIDTH, config.HEIGHT
FLOOR = H - 40

GRAVITIES = [("EARTH", 9.81), ("MOON", 1.62), ("MARS", 3.71), ("JUPITER", 24.79),
             ("ZERO-G", 0.0), ("INVERTED", -9.81)]
WINDS = [0.0, 300.0, 800.0, -300.0, -800.0]
SIZES = [12, 16, 20, 28, 36]


class _LabLevel:
    """Minimal level-like object so the terrain renderer can paint the room."""

    def __init__(self, polys, lid):
        self.id = lid
        self.w, self.h = W, H
        self.polys = polys
        self.lines = []
        self.spikes = []
        self.movers = []


class LabScene(Scene):
    music = "grounds"

    def __init__(self, app):
        super().__init__(app)
        self.t = 0.0
        self.mat_i = 0
        self.size_i = 2
        self.grav_i = 0
        self.wind_i = 0
        self.slow = False
        self.paused = False
        self.debug = True
        self.preset = 0
        self.parts = Particles()
        self.walls = []
        self.wall_draw = None
        self.spawn = None
        self.grab = None
        self.mouse_hist = deque(maxlen=6)
        self.selected = None
        self.energy = deque(maxlen=240)
        self.e_tick = 0.0
        self.accum = 0.0
        self.theme = config.WORLDS[0]
        self.bg = app.background_for(0)
        self._build()

    # ------------------------------------------------------------------ world
    def _build(self):
        w = self.world = World(W, H + 200)
        w.ball_collisions = True
        w.kill_y = H + 300
        self.walls = []
        self.selected = None
        polys = []
        border = [(-40, -400), (W + 40, -400), (W + 40, H + 40), (-40, H + 40)]
        polys.append(("metal", [(0, FLOOR), (W, FLOOR), (W, H + 40), (0, H + 40)]))
        w.add_poly(polys[-1][1], "metal")
        w.add_segment(0, -800, 0, H, "metal")
        w.add_segment(W, -800, W, H, "metal")
        w.add_segment(0, -800, W, -800, "metal")
        self.fans = []
        name = ["PLAYGROUND", "EMPTY ROOM", "POOL PARTY"][self.preset]
        self.preset_name = name
        if self.preset == 0:
            ramp = [(0, 300), (60, 300), (420, 560), (420, 600), (0, 600)]
            polys.append(("rock", ramp))
            w.add_poly(ramp, "rock")
            plat = [(560, 420), (760, 420), (760, 450), (560, 450)]
            polys.append(("metal", plat))
            w.add_poly(plat, "metal")
            ice = [(760, 450), (980, 600), (980, 640), (760, 640)]
            polys.append(("ice", ice))
            w.add_poly(ice, "ice")
            for (x, y, r) in ((300, 200, 26), (650, 250, 22)):
                w.add_circle(x, y, r, "bumper")
            water = Water(1000, W, FLOOR - 120, FLOOR)
            w.waters.append(water)
            fan = Fan(520, FLOOR, -90, 120, 520, 900)
            w.fans.append(fan)
            self.fans.append(fan)
            self.bumpers = [(300, 200, 26), (650, 250, 22)]
        elif self.preset == 2:
            w.waters.append(Water(200, W - 200, 330, FLOOR))
            for x in (200, W - 200):
                seg = [(x - 10, 330), (x + 10, 330), (x + 10, FLOOR), (x - 10, FLOOR)]
                polys.append(("metal", seg))
                w.add_poly(seg, "metal")
            self.bumpers = []
        else:
            self.bumpers = []
        self.room = TerrainRenderer(_LabLevel(polys, f"lab{self.preset}"), self.theme)
        self._apply_env()

    def _apply_env(self):
        self.world.gy = GRAVITIES[self.grav_i][1] * 100.0
        self.world.wind = WINDS[self.wind_i]

    # ------------------------------------------------------------------ input
    def _ball_at(self, pos):
        for b in reversed(self.world.balls):
            if (b.x - pos[0]) ** 2 + (b.y - pos[1]) ** 2 <= (b.r + 6) ** 2:
                return b
        return None

    def _add_ball(self, x, y, vx=0.0, vy=0.0, mat=None, r=None):
        if len(self.world.balls) >= 48:
            self.world.balls.pop(0)
        mat = mat or MATERIAL_ORDER[self.mat_i]
        r = r or SIZES[self.size_i]
        b = Ball(x, y, mat, r)
        b.vx, b.vy = vx, vy
        self.world.balls.append(b)
        self.selected = b
        self.parts.ring(x, y, config.MATERIAL_UI[mat]["glow"], 6, r * 2.5, 0.3, 2)
        return b

    def handle(self, ev):
        app = self.app
        if ev.type == pygame.KEYDOWN:
            k = ev.key
            if k == pygame.K_ESCAPE:
                from .title import TitleScene
                app.audio.play("back", 0.6)
                app.go(lambda: TitleScene(app))
            elif pygame.K_1 <= k <= pygame.K_4:
                self.mat_i = k - pygame.K_1
                app.audio.play("switch", 0.5)
            elif k == pygame.K_g:
                self.grav_i = (self.grav_i + 1) % len(GRAVITIES)
                self._apply_env()
                app.audio.play("click", 0.6)
            elif k == pygame.K_w:
                self.wind_i = (self.wind_i + 1) % len(WINDS)
                self._apply_env()
                app.audio.play("click", 0.6)
            elif k == pygame.K_t:
                self.slow = not self.slow
                app.audio.play("click", 0.6)
            elif k == pygame.K_v:
                self.debug = not self.debug
            elif k == pygame.K_SPACE:
                self.paused = not self.paused
            elif k == pygame.K_c:
                self.world.balls.clear()
                self.selected = None
            elif k == pygame.K_x:
                for s in self.walls:
                    self.world.remove_shape(s)
                self.walls.clear()
            elif k == pygame.K_z and self.walls:
                self.world.remove_shape(self.walls.pop())
            elif k == pygame.K_l:
                self.preset = (self.preset + 1) % 3
                self._build()
                app.audio.play("click", 0.6)
            elif k == pygame.K_r:
                for i in range(14):
                    self._add_ball(random.uniform(80, W - 80), random.uniform(-300, 40),
                                   random.uniform(-200, 200), 0, random.choice(MATERIAL_ORDER),
                                   random.choice(SIZES[:4]))
            elif k == pygame.K_f and self.fans:
                for f in self.fans:
                    f.on = not f.on
        elif ev.type == pygame.MOUSEBUTTONDOWN:
            if ev.button == 1:
                b = self._ball_at(ev.pos)
                if b is not None:
                    self.grab = b
                    self.selected = b
                    b.stuck = None
                    self.mouse_hist.clear()
                else:
                    self.spawn = {"start": ev.pos, "cur": ev.pos}
            elif ev.button == 3:
                self.wall_draw = {"start": ev.pos, "cur": ev.pos}
            elif ev.button == 4:
                self.size_i = min(len(SIZES) - 1, self.size_i + 1)
            elif ev.button == 5:
                self.size_i = max(0, self.size_i - 1)
        elif ev.type == pygame.MOUSEMOTION:
            if self.spawn:
                self.spawn["cur"] = ev.pos
            if self.wall_draw:
                self.wall_draw["cur"] = ev.pos
        elif ev.type == pygame.MOUSEBUTTONUP:
            if ev.button == 1:
                if self.grab is not None:
                    self.grab = None
                elif self.spawn:
                    sx, sy = self.spawn["start"]
                    cx, cy = self.spawn["cur"]
                    vx, vy = (sx - cx) * 6.0, (sy - cy) * 6.0
                    self._add_ball(sx, sy, vx, vy)
                    self.app.audio.play("launch", 0.4)
                    self.spawn = None
            elif ev.button == 3 and self.wall_draw:
                (ax, ay), (bx, by) = self.wall_draw["start"], self.wall_draw["cur"]
                if math.hypot(bx - ax, by - ay) > 12:
                    s = self.world.add_segment(ax, ay, bx, by, "neon", radius=5)
                    self.walls.append(s)
                    self.app.audio.play("click", 0.5)
                self.wall_draw = None

    # ------------------------------------------------------------------ update
    def update(self, dt):
        self.t += dt
        self.bg.update(dt)
        mp = pygame.mouse.get_pos()
        self.mouse_hist.append((mp, dt))
        scale = 0.25 if self.slow else 1.0
        if not self.paused:
            self.accum += dt * scale
            n = 0
            while self.accum >= config.PHYS_DT and n < 8:
                self.accum -= config.PHYS_DT
                n += 1
                if self.grab is not None and self.grab.alive:
                    b = self.grab
                    tx, ty = mp
                    b.vx = (tx - b.x) * 22.0
                    b.vy = (ty - b.y) * 22.0
                    b.w *= 0.9
                self.world.step(config.PHYS_DT)
                self._events()
            if n >= 8:
                self.accum = 0.0
        for b in self.world.balls:
            b.update_squash(dt)
        self.world.balls = [b for b in self.world.balls if b.alive]
        if self.selected is not None and not self.selected.alive:
            self.selected = None
        for wt in self.world.waters:
            wt.update_waves(dt)
        self.parts.update(dt * scale)
        self.e_tick += dt
        if self.e_tick > 1 / 30 and not self.paused:
            self.e_tick = 0.0
            ke = pe = 0.0
            g = self.world.gy / 100.0
            for b in self.world.balls:
                m = b.mass
                ke += 0.5 * m * ((b.vx / 100) ** 2 + (b.vy / 100) ** 2) + \
                    0.5 * b.inertia / 10000 * b.w * b.w
                pe += m * g * (FLOOR - b.y - b.r) / 100.0
            self.energy.append((ke, pe))

    def _events(self):
        audio = self.app.audio
        for ev in self.world.events:
            t = ev["type"]
            if t == "impact" and ev["speed"] > 120:
                b = ev["ball"]
                audio.impact(b.mat.key, ev["speed"], (ev["x"] / W - 0.5) * 1.5)
                if ev["speed"] > 200:
                    self.parts.dust(ev["x"], ev["y"], ev["nx"], ev["ny"], (170, 190, 230),
                                    min(1.2, ev["speed"] / 900) * 0.6)
                if b.mat.key == "steel" and ev["speed"] > 400:
                    self.parts.sparks(ev["x"], ev["y"], ev["nx"], ev["ny"], amount=0.6)
            elif t == "splash" and abs(ev["speed"]) > 100:
                if ev["water"] is not None:
                    ev["water"].disturb(ev["x"], min(600, abs(ev["speed"])) * 0.8)
                self.parts.splash(ev["x"], ev["y"] - 20, abs(ev["speed"]))
                audio.play("splash", min(1.0, abs(ev["speed"]) / 800), (ev["x"] / W - 0.5) * 1.5)
        self.world.events.clear()

    # ------------------------------------------------------------------ draw
    def draw(self, surf):
        self.bg.draw(surf, 0, 300, 1400)
        self.room.draw(surf, 0, 0)
        fonts = self.app.fonts
        for (x, y, r) in self.bumpers:
            pygame.draw.circle(surf, (220, 60, 190), (x, y), r)
            pygame.draw.circle(surf, (255, 200, 245), (x, y), int(r * 0.6), 3)
            blit_glow(surf, x, y, r * 2, (255, 80, 220), 0.4)
        for f in self.fans:
            col = (190, 200, 220) if f.on else (90, 90, 110)
            pygame.draw.rect(surf, (36, 40, 56), (f.x - f.width / 2, f.y - 16, f.width, 16))
            for i in range(5):
                a = self.t * (22 if f.on else 0) + i * 1.25
                off = math.sin(a) * f.width * 0.42
                pygame.draw.line(surf, col, (f.x + off, f.y - 14), (f.x + off, f.y - 4), 3)
            if f.on:
                for i in range(8):
                    yy = f.y - ((self.t * 400 + i * 70) % f.length)
                    xx = f.x + math.sin(i * 2.3) * f.width * 0.35
                    c = lerp_col((0, 0, 0), (170, 200, 255), 1 - (f.y - yy) / f.length)
                    pygame.draw.line(surf, c, (xx, yy), (xx, yy - 20), 2)
        for s in self.walls:
            pygame.draw.line(surf, (20, 10, 30), (s.ax, s.ay), (s.bx, s.by), 14)
            pygame.draw.line(surf, (255, 80, 230), (s.ax, s.ay), (s.bx, s.by), 8)
            pygame.draw.line(surf, (255, 220, 250), (s.ax, s.ay), (s.bx, s.by), 2)
        for b in self.world.balls:
            skin = self.app.skin(b.mat.key, 0, int(b.r))
            ui = config.MATERIAL_UI[b.mat.key]
            blit_glow(surf, b.x, b.y, int(b.r * 2.2), ui["glow"], 0.18)
            draw_ball(surf, skin, b.x, b.y, b.angle, b.sq, b.sq_nx, b.sq_ny)
            if self.debug:
                self._vectors(surf, b)
        for wt in self.world.waters:
            layer = pygame.Surface((int(wt.x1 - wt.x0), int(wt.bottom - wt.top + 30)), pygame.SRCALPHA)
            pts = [(i * wt.spacing, 30 + h) for i, h in enumerate(wt.h)]
            poly = pts + [(pts[-1][0], layer.get_height()), (0, layer.get_height())]
            pygame.draw.polygon(layer, (30, 110, 190, 120), poly)
            pygame.draw.lines(layer, (220, 245, 255, 230), False, pts, 2)
            surf.blit(layer, (wt.x0, wt.top - 30))
        self.parts.draw(surf, 0, 0, fonts)
        if self.selected is not None:
            b = self.selected
            pygame.draw.circle(surf, (255, 255, 255), (int(b.x), int(b.y)), int(b.r + 6), 1)
        if self.spawn:
            (sx, sy), (cx, cy) = self.spawn["start"], self.spawn["cur"]
            r = SIZES[self.size_i]
            pygame.draw.circle(surf, config.MATERIAL_UI[MATERIAL_ORDER[self.mat_i]]["color"],
                               (sx, sy), r, 2)
            pygame.draw.line(surf, (255, 255, 255), (sx, sy), (sx + (sx - cx), sy + (sy - cy)), 2)
        if self.wall_draw:
            pygame.draw.line(surf, (255, 120, 230), self.wall_draw["start"], self.wall_draw["cur"], 6)
        self._panel(surf)
        self._graph(surf)

    def _vectors(self, surf, b):
        x, y = b.x, b.y
        vx, vy = b.vx, b.vy
        k = 0.12
        if vx * vx + vy * vy > 100:
            ex, ey = x + vx * k, y + vy * k
            pygame.draw.line(surf, (90, 230, 255), (x, y), (ex, ey), 2)
            a = math.atan2(vy, vx)
            pygame.draw.polygon(surf, (90, 230, 255), [(ex, ey), (ex - math.cos(a - 0.4) * 9,
                                                                   ey - math.sin(a - 0.4) * 9),
                                                       (ex - math.cos(a + 0.4) * 9, ey - math.sin(a + 0.4) * 9)])
        if abs(b.w) > 0.5:
            mg = b.mat.magnus
            mx, my = mg * b.w * -(vy - 0) , mg * b.w * (vx - self.world.wind)
            if mx * mx + my * my > 4:
                pygame.draw.line(surf, (255, 120, 220), (x, y), (x + mx * 0.25, y + my * 0.25), 2)
            rr = b.r + 10
            a0 = b.angle
            ext = max(-2.5, min(2.5, b.w * 0.08))
            rect = pygame.Rect(x - rr, y - rr, rr * 2, rr * 2)
            s0, s1 = (-a0 - ext, -a0) if ext > 0 else (-a0, -a0 - ext)
            pygame.draw.arc(surf, (255, 196, 64), rect, s0, s1, 2)
        if self.world.time - b.touch_time < 0.05:
            px, py = x - b.touch_nx * b.r, y - b.touch_ny * b.r
            pygame.draw.line(surf, (160, 255, 160), (px, py), (px + b.touch_nx * 26, py + b.touch_ny * 26), 2)

    def _panel(self, surf):
        fonts = self.app.fonts
        panel(surf, (14, 12, 470, 150), (8, 10, 24), 200, skew=14, accent=config.ACCENT2)
        text(surf, fonts, "PHYSICS LAB", 26, (255, 255, 255), (40, 18), bold=True)
        text(surf, fonts, self.preset_name, 14, config.ACCENT2, (230, 28), bold=True)
        mat = MATERIAL_ORDER[self.mat_i]
        ui = config.MATERIAL_UI[mat]
        gname, gval = GRAVITIES[self.grav_i]
        rows = [
            ("1-4", f"MATERIAL  {ui['label']}", ui["color"]),
            ("WHEEL", f"SIZE  Ø {SIZES[self.size_i] * 2 / 100:.2f} M", (220, 228, 250)),
            ("G", f"GRAVITY  {gname} {gval:.2f} M/S²", (220, 228, 250)),
            ("W", f"WIND  {WINDS[self.wind_i] / 100:+.0f} M/S", (220, 228, 250)),
        ]
        for i, (key, lab, col) in enumerate(rows):
            y = 52 + i * 25
            keycap(surf, fonts, key, 40, y, 11)
            text(surf, fonts, lab, 15, col, (120, y + 3), bold=True, shadow=False)
        tags = []
        if self.slow:
            tags.append("SLOW-MO 0.25x")
        if self.paused:
            tags.append("PAUSED")
        if tags:
            text(surf, fonts, "  ·  ".join(tags), 18, config.ACCENT, (W / 2, 20), "midtop", True)
        help_ = "LMB spawn / drag to fling / grab balls  ·  RMB draw wall  ·  Z undo  ·  X clear walls  ·  " \
                "C clear balls  ·  R rain  ·  T slow-mo  ·  V vectors  ·  F fans  ·  L layout  ·  SPACE pause  ·  ESC"
        text(surf, fonts, help_, 12, (170, 180, 210), (W / 2, H - 12), "midbottom", False)
        b = self.selected
        if b is not None:
            x0 = W - 300
            panel(surf, (x0, 12, 286, 118), (8, 10, 24), 200, skew=14,
                  accent=config.MATERIAL_UI[b.mat.key]["color"])
            sp = math.hypot(b.vx, b.vy) / 100
            rows = [("SPEED", f"{sp:6.2f} m/s"), ("SPIN", f"{b.w * 60 / math.tau:6.0f} rpm"),
                    ("KINETIC", f"{0.5 * b.mass * sp * sp + 0.5 * b.inertia / 1e4 * b.w ** 2:6.2f} J"),
                    ("SUBMERGED", f"{b.water_frac * 100:5.0f} %")]
            for i, (lab, val) in enumerate(rows):
                text(surf, fonts, lab, 13, (150, 160, 190), (x0 + 30, 24 + i * 24), shadow=False)
                text(surf, fonts, val, 17, (255, 255, 255), (x0 + 262, 21 + i * 24), "topright",
                     mono=True, shadow=False)

    def _graph(self, surf):
        if len(self.energy) < 2:
            return
        fonts = self.app.fonts
        gw, gh = 330, 120
        x0, y0 = W - gw - 14, 150
        panel(surf, (x0, y0, gw, gh), (8, 10, 24), 190, skew=0)
        text(surf, fonts, "ENERGY (J)", 12, (150, 160, 190), (x0 + 10, y0 + 6), shadow=False)
        data = list(self.energy)
        top = max(1e-6, max(k + p for k, p in data), max(k for k, p in data))
        lo = min(0.0, min(p for k, p in data))
        span = top - lo
        n = len(data)

        def pt(i, v):
            return (x0 + 10 + (gw - 20) * i / (self.energy.maxlen - 1),
                    y0 + gh - 10 - (gh - 30) * (v - lo) / span)

        for series, col in (((lambda e: e[0]), (90, 230, 255)), ((lambda e: e[1]), (255, 196, 64)),
                            ((lambda e: e[0] + e[1]), (255, 255, 255))):
            pts = [pt(i, series(e)) for i, e in enumerate(data)]
            pygame.draw.lines(surf, col, False, pts, 2)
        k, p = data[-1]
        text(surf, fonts, f"KE {k:.1f}", 12, (90, 230, 255), (x0 + 110, y0 + 6), shadow=False)
        text(surf, fonts, f"PE {p:.1f}", 12, (255, 196, 64), (x0 + 180, y0 + 6), shadow=False)
        text(surf, fonts, f"TOTAL {k + p:.1f}", 12, (255, 255, 255), (x0 + 245, y0 + 6), shadow=False)
