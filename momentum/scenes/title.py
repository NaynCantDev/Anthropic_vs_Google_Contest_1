"""Title screen: the menu itself is a physics playground."""
from __future__ import annotations

import math
import random

import numpy as np
import pygame

from .. import config
from ..app import Scene
from ..physics import MATERIAL_ORDER, Ball, Segment, World
from ..render.assets import blit_glow, draw_ball, surf_from_rgba
from ..render.particles import Particles
from ..render.ui import Button, ease_out, text

W, H = config.WIDTH, config.HEIGHT


def make_logo(fonts):
    f = fonts.get(132, bold=True)
    letters = [f.render(ch, True, (255, 255, 255)) for ch in config.TITLE]
    spacing = 6
    w = sum(s.get_width() for s in letters) + spacing * (len(letters) - 1)
    h = max(s.get_height() for s in letters)
    base = pygame.Surface((w + 40, h + 40), pygame.SRCALPHA)
    x = 20
    for s in letters:
        base.blit(s, (x, 20))
        x += s.get_width() + spacing
    # vertical gradient fill (gold -> white -> cyan)
    arr = pygame.surfarray.pixels_alpha(base).T.copy()
    hh, ww = arr.shape
    ys = np.linspace(0, 1, hh)[:, None]
    top = np.array((255, 236, 170))
    mid = np.array((255, 255, 255))
    bot = np.array((120, 220, 255))
    col = np.where(ys[..., None] < 0.5, top + (mid - top) * (ys[..., None] / 0.5),
                   mid + (bot - mid) * ((ys[..., None] - 0.5) / 0.5))
    col = np.repeat(col, ww, axis=1)
    rgba = np.zeros((hh, ww, 4), np.uint8)
    rgba[..., :3] = col.astype(np.uint8)
    rgba[..., 3] = arr
    logo = surf_from_rgba(rgba)
    # soft glow = blurred alpha, premultiplied for additive blending
    a = arr.astype(np.float32) / 255.0
    pad = 24
    a = np.pad(a, pad)
    for _ in range(3):
        for axis in (0, 1):
            c = np.cumsum(a, axis=axis)
            k = 9
            if axis == 0:
                a = (np.vstack([c[k:], np.repeat(c[-1:], k, 0)]) -
                     np.vstack([np.repeat(c[:1] * 0, k, 0), c[:-k]])) / (2 * k)
            else:
                a = (np.hstack([c[:, k:], np.repeat(c[:, -1:], k, 1)]) -
                     np.hstack([np.repeat(c[:, :1] * 0, k, 1), c[:, :-k]])) / (2 * k)
    a = a[pad - 4:pad - 4 + hh, pad - 4:pad - 4 + ww]
    a = np.clip(a * 1.25, 0, 1) ** 1.3
    g = np.zeros((hh, ww, 3), np.uint8)
    for i, cc in enumerate((255, 150, 50)):
        g[..., i] = (a * cc).astype(np.uint8)
    from ..render.assets import surf_from_rgb
    glow_s = surf_from_rgb(g)
    return logo, glow_s


class TitleScene(Scene):
    music = "menu"

    def __init__(self, app):
        super().__init__(app)
        self.t = 0.0
        # background: the furthest world reached
        wi = 0
        from ..levels import LEVELS
        for d in LEVELS:
            if app.save.best(d["id"]):
                wi = d["world"]
        self.wi = wi
        self.bg = app.background_for(wi)
        if "logo" not in app.cache:
            app.cache["logo"] = make_logo(app.fonts)
        self.logo, self.logo_glow = app.cache["logo"]
        self.parts = Particles()
        self.skins = {m: app.skin(m, wi) for m in MATERIAL_ORDER}
        bx = 90
        items = [
            ("PLAY", "12 levels · 4 worlds · medals & replays", self._play, config.ACCENT),
            ("PHYSICS LAB", "Sandbox: gravity, wind, energy graphs", self._lab, config.ACCENT2),
            ("HOW TO PLAY", "Controls, materials and the science", self._howto, (255, 120, 200)),
            ("SETTINGS", "Audio, camera, accessibility", self._settings, (160, 255, 160)),
            ("QUIT", None, app.quit, (150, 150, 170)),
        ]
        self.buttons = []
        for i, (lab, sub, act, acc) in enumerate(items):
            h = 64 if sub else 50
            y = 330 + sum(74 if it[1] else 60 for it in items[:i])
            self.buttons.append(Button((bx, y, 420, h), lab, act, sub=sub, accent=acc,
                                       size=30 if sub else 24))
        self.focus = 0
        self.buttons[0].focused = True
        # physics playground
        self.world = World(W, H)
        self.world.ball_collisions = True
        self.world.add_segment(-200, H - 6, W + 200, H - 6, "rock")
        for b in self.buttons:
            r = b.rect
            self.world.add_poly([(r.x + 16, r.y), (r.right, r.y), (r.right - 16, r.bottom),
                                 (r.x, r.bottom)], "metal")
        self.spawn_t = 0.0
        self.accum = 0.0

    def enter(self):
        self.app.audio.silence_loops()

    # ------------------------------------------------------------------
    def _play(self):
        from .select import SelectScene
        app = self.app
        app.go(lambda: SelectScene(app))

    def _lab(self):
        from .lab import LabScene
        app = self.app
        app.go(lambda: LabScene(app))

    def _howto(self):
        from .howto import HowToScene
        app = self.app
        app.go(lambda: HowToScene(app))

    def _settings(self):
        from .settings import SettingsScene
        app = self.app
        app.go(lambda: SettingsScene(app, back=lambda: app.go(lambda: TitleScene(app))))

    def _spawn(self, x=None, y=None, vx=None):
        mat = random.choice(MATERIAL_ORDER)
        b = Ball(x if x is not None else random.uniform(560, W - 60), y if y is not None else -30,
                 mat, 20)
        b.vx = vx if vx is not None else random.uniform(-160, 60)
        b.w = random.uniform(-10, 10)
        b.tag = 0.0
        self.world.balls.append(b)

    # ------------------------------------------------------------------
    def handle(self, ev):
        btns = self.buttons
        if ev.type == pygame.KEYDOWN:
            if ev.key in (pygame.K_DOWN, pygame.K_s):
                self.focus = (self.focus + 1) % len(btns)
                self.app.audio.play("hover", 0.5)
            elif ev.key in (pygame.K_UP, pygame.K_w):
                self.focus = (self.focus - 1) % len(btns)
                self.app.audio.play("hover", 0.5)
            elif ev.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER):
                self.app.audio.play("click", 0.7)
                btns[self.focus].action()
            elif ev.key == pygame.K_ESCAPE:
                self.focus = len(btns) - 1
        elif ev.type == pygame.MOUSEMOTION:
            for i, b in enumerate(btns):
                if b.contains(ev.pos) and self.focus != i:
                    self.focus = i
                    self.app.audio.play("hover", 0.4)
        elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
            for b in btns:
                if b.contains(ev.pos):
                    self.app.audio.play("click", 0.7)
                    b.action()
                    return
            self._spawn(ev.pos[0], ev.pos[1], random.uniform(-200, 200))
            self.parts.ring(ev.pos[0], ev.pos[1], (255, 255, 255), 6, 40, 0.3, 2)
        for i, b in enumerate(btns):
            b.focused = i == self.focus

    def update(self, dt):
        self.t += dt
        self.bg.update(dt)
        mp = pygame.mouse.get_pos()
        for b in self.buttons:
            b.update(dt, mp)
        self.spawn_t -= dt
        alive = [b for b in self.world.balls if b.alive]
        if self.spawn_t <= 0 and len(alive) < 16:
            self._spawn()
            self.spawn_t = random.uniform(0.6, 1.4)
        self.accum += dt
        while self.accum >= config.PHYS_DT:
            self.accum -= config.PHYS_DT
            self.world.step(config.PHYS_DT)
        for ev in self.world.events:
            if ev["type"] == "impact" and ev["speed"] > 160:
                b = ev["ball"]
                self.app.audio.impact(b.mat.key, ev["speed"] * 0.6, (ev["x"] / W - 0.5) * 1.4)
                self.parts.dust(ev["x"], ev["y"], ev["nx"], ev["ny"], (180, 200, 240),
                                min(1.0, ev["speed"] / 900) * 0.6)
        self.world.events.clear()
        for b in self.world.balls:
            b.tag = (b.tag or 0.0) + dt
            b.update_squash(dt)
            if b.x < -80 or b.x > W + 80 or b.tag > 16:
                b.alive = False
        self.world.balls = [b for b in self.world.balls if b.alive]
        self.parts.update(dt)

    def draw(self, surf):
        self.bg.draw(surf, self.t * 30, 300, 1400)
        shade = self.app.cache.get("title_shade")
        if shade is None:
            shade = pygame.Surface((W, H), pygame.SRCALPHA)
            for x in range(0, 760, 4):
                a = int(170 * (1 - x / 760) ** 1.3)
                shade.fill((4, 6, 16, a), (x, 0, 4, H))
            self.app.cache["title_shade"] = shade
        surf.blit(shade, (0, 0))
        # balls
        for b in self.world.balls:
            fade = 1.0 if b.tag < 15 else max(0.0, 16 - b.tag)
            if fade <= 0:
                continue
            skin = self.app.skin(b.mat.key, self.wi, int(b.r))
            blit_glow(surf, b.x, b.y, int(b.r * 2.2), config.MATERIAL_UI[b.mat.key]["glow"], 0.2)
            draw_ball(surf, skin, b.x, b.y, b.angle, b.sq, b.sq_nx, b.sq_ny)
        self.parts.draw(surf, 0, 0)
        # logo
        k = ease_out(self.t / 0.9)
        lx = 70
        ly = 70 + (1 - k) * -40
        bob = math.sin(self.t * 1.3) * 3
        g = self.logo_glow.copy()
        v = int(170 + 70 * math.sin(self.t * 2))
        g.fill((v, v, v), special_flags=pygame.BLEND_RGB_MULT)
        surf.blit(g, (lx, ly + bob), special_flags=pygame.BLEND_ADD)
        surf.blit(self.logo, (lx, ly + bob))
        text(surf, self.app.fonts, config.SUBTITLE, 20, config.ACCENT2,
             (lx + 30, ly + self.logo.get_height() - 22 + bob), bold=True)
        for b in self.buttons:
            b.draw(surf, self.app.fonts)
        text(surf, self.app.fonts, "CLICK ANYWHERE TO DROP A BALL  ·  F11 FULLSCREEN  ·  F12 SCREENSHOT",
             13, (150, 160, 190), (W - 24, H - 18), "bottomright", shadow=False)
        text(surf, self.app.fonts, f"v{config.VERSION}", 13, (110, 120, 150), (24, H - 18),
             "bottomleft", shadow=False)
