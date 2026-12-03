"""Procedural parallax backgrounds, one art direction per world."""
from __future__ import annotations

import math
import random

import numpy as np
import pygame

from .. import config
from .assets import blit_glow, surf_from_rgb, surf_from_rgba

W, H = config.WIDTH, config.HEIGHT
LAYER_W = 2048


def _ridge(width, base, amp, seed, octaves=5, rough=0.5, sharp=False):
    rng = np.random.default_rng(seed)
    x = np.arange(width, dtype=np.float32) / width * math.tau
    hgt = np.zeros(width, np.float32)
    a = 1.0
    freq = 2
    for _ in range(octaves):
        for _k in range(2):
            ph = rng.random() * math.tau
            f = freq + rng.integers(0, 2)
            wave = np.sin(x * f + ph)
            if sharp:
                wave = 1.0 - np.abs(wave) * 2
            hgt += wave * a
        a *= rough
        freq *= 2
    hgt = hgt / (np.abs(hgt).max() + 1e-6)
    return base - hgt * amp


def _layer_from_heights(heights, h, top_col, bot_col, fog_col=None, fog=0.0, rim=None):
    width = len(heights)
    yy = np.arange(h, dtype=np.float32)[:, None]
    mask = yy >= heights[None, :]
    t = np.clip((yy - heights[None, :]) / 260.0, 0, 1)
    rgb = np.zeros((h, width, 3), np.float32)
    for c in range(3):
        rgb[..., c] = top_col[c] * (1 - t) + bot_col[c] * t
    if rim is not None:
        edge = (yy >= heights[None, :]) & (yy < heights[None, :] + 2.5)
        for c in range(3):
            rgb[..., c] = np.where(edge, rgb[..., c] * 0.4 + rim[c] * 0.6, rgb[..., c])
    if fog_col is not None and fog > 0:
        for c in range(3):
            rgb[..., c] = rgb[..., c] * (1 - fog) + fog_col[c] * fog
    arr = np.zeros((h, width, 4), np.uint8)
    arr[..., :3] = np.clip(rgb, 0, 255).astype(np.uint8)
    arr[..., 3] = (mask * 255).astype(np.uint8)
    return surf_from_rgba(arr)


def _mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


class Layer:
    def __init__(self, surf, factor, y_base, y_travel):
        self.surf = surf
        self.factor = factor
        self.y_base = y_base        # screen y of layer top when camera at level top
        self.y_travel = y_travel    # how much it rises when camera reaches bottom
        self.w = surf.get_width()


class Background:
    def __init__(self, world_index, seed=7):
        self.wi = world_index
        self.theme = config.WORLDS[world_index]
        self.t = 0.0
        self.rng = random.Random(seed + world_index * 101)
        self.sky = self._make_sky()
        self.layers = []
        getattr(self, "_build_" + self.theme["key"])()
        self.twinkles = [(self.rng.random() * W, self.rng.random() * H * 0.55,
                          self.rng.random() * math.tau) for _ in range(40)]

    # ------------------------------------------------------------------ sky
    def _make_sky(self):
        th = self.theme
        s0, s1, s2 = th["sky"]
        ys = np.linspace(0, 1, H, dtype=np.float32)
        col = np.zeros((H, 3), np.float32)
        for c in range(3):
            col[:, c] = np.interp(ys, [0, 0.55, 1.0], [s0[c], s1[c], s2[c]])
        arr = np.repeat(col[:, None, :], W, axis=1)
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        key = th["key"]
        rng = np.random.default_rng(self.wi + 11)
        if key in ("grounds", "core"):
            # stars
            n = 260 if key == "grounds" else 180
            sx = rng.integers(0, W, n)
            sy = (rng.random(n) ** 1.6 * H * 0.75).astype(int)
            br = rng.random(n)
            for x, y, b in zip(sx, sy, br):
                v = 120 + b * 135
                arr[y, x] = np.maximum(arr[y, x], (v, v, min(255, v + 20)))
                if b > 0.85 and 0 < x < W - 1 and 0 < y < H - 1:
                    arr[y, x - 1] = np.maximum(arr[y, x - 1], (v * .5,) * 3)
                    arr[y, x + 1] = np.maximum(arr[y, x + 1], (v * .5,) * 3)
        if key == "grounds":
            # big pale moon with haze
            cx, cy, r = W * 0.78, H * 0.22, 46
            d = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
            halo = np.clip(1 - d / 420, 0, 1) ** 2.2 * 0.55
            arr += halo[..., None] * np.array((70, 110, 190))
            moon = np.clip(r - d + 1, 0, 1)
            shade = np.clip(((xx - cx) * 0.5 + (yy - cy) * 0.6) / r, -1, 1)
            mare = np.exp(-(((xx - cx + 14) ** 2 + (yy - cy - 8) ** 2) / 180.0)) * 22 + \
                np.exp(-(((xx - cx - 12) ** 2 + (yy - cy + 14) ** 2) / 90.0)) * 18 + \
                np.exp(-(((xx - cx - 4) ** 2 + (yy - cy - 22) ** 2) / 60.0)) * 14
            mcol = np.array((222, 232, 255)) - (shade * 26 + mare)[..., None]
            arr = arr * (1 - moon[..., None]) + moon[..., None] * mcol
        elif key == "glacier":
            # aurora curtains: sharp lower edge, soft upward fade, fine striations
            for i, (amp, yc, col) in enumerate(((50, 170, (90, 255, 190)),
                                                (36, 235, (130, 160, 255)))):
                xr = xx[0]
                edge = yc + np.sin(xr / 230.0 + i * 2.1) * amp + np.sin(xr / 83.0 + i) * 16
                dist = edge[None, :] - yy           # >0 above the lower edge
                body = np.where(dist > 0, np.exp(-dist / (70.0 + 30 * i)), np.exp(dist / 6.0))
                stri = 0.55 + 0.45 * np.sin(xx * 0.11 + np.sin(xx * 0.013 + i) * 4.0)
                fade = 0.5 + 0.5 * np.sin(xx / 310.0 + i * 1.3)
                arr += (body * stri * fade * 0.42)[..., None] * np.array(col)
            cx, cy = W * 0.3, H * 0.62
            d = np.sqrt((xx - cx) ** 2 + ((yy - cy) * 1.6) ** 2)
            arr += (np.clip(1 - d / 700, 0, 1) ** 2 * 0.6)[..., None] * np.array((255, 200, 180))
        elif key == "dunes":
            # stylised setting sun with cut lines
            cx, cy, r = W * 0.5, H * 0.56, 190
            d = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
            halo = np.clip(1 - d / 760, 0, 1) ** 1.8 * 0.85
            arr += halo[..., None] * np.array((255, 120, 80))
            disc = np.clip(r - d + 1, 0, 1)
            sunc = np.zeros_like(arr)
            tt = np.clip((yy - (cy - r)) / (2 * r), 0, 1)[..., None]
            sunc[:] = np.array((255, 236, 140)) * (1 - tt) + np.array((255, 90, 120)) * tt
            rel = (yy - cy) / r
            cuts = (rel > 0.05) & (np.mod(yy - cy, 26) < (rel * 14))
            disc = disc * (~cuts)
            arr = arr * (1 - disc[..., None]) + sunc * disc[..., None]
        elif key == "core":
            # perspective neon grid floor
            hor = H * 0.62
            below = yy > hor
            depth = (yy - hor) / (H - hor + 1e-6)
            zz = 1.0 / np.maximum(depth, 0.02)
            gx = np.abs(np.mod((xx - W / 2) * depth * 0.05 + 0.5, 1.0) - 0.5)
            gz = np.abs(np.mod(zz * 1.6, 1.0) - 0.5)
            line = (np.clip(1 - gx / 0.035, 0, 1) + np.clip(1 - gz / (0.06 / zz ** 0.2), 0, 1))
            line = np.clip(line, 0, 1) * below * np.clip(depth * 2.2, 0, 1)
            arr += line[..., None] * np.array((255, 50, 220)) * 0.7
            glowh = np.exp(-((yy - hor) / 26.0) ** 2) * 0.9
            arr += glowh[..., None] * np.array((255, 60, 200))
            arr[below] = arr[below] * 0.75
        return surf_from_rgb(np.clip(arr, 0, 255).astype(np.uint8))

    # --------------------------------------------------------------- worlds
    def _build_grounds(self):
        th = self.theme
        far = _ridge(LAYER_W, 300, 90, 3, rough=0.55)
        self.layers.append(Layer(_layer_from_heights(far, 520, (34, 46, 92), (16, 22, 48),
                                                     (60, 80, 150), 0.25), 0.08, 300, 140))
        self.layers.append(Layer(self._skyline(520, (18, 24, 50), (8, 10, 24), 5,
                                               lights=(255, 80, 80)), 0.22, 330, 220))
        mid = _ridge(LAYER_W, 240, 110, 9, rough=0.45, sharp=True)
        self.layers.append(Layer(_layer_from_heights(mid, 520, (14, 18, 36), (6, 8, 16),
                                                     rim=(70, 140, 200)), 0.42, 430, 330))

    def _build_glacier(self):
        far = _ridge(LAYER_W, 270, 150, 21, rough=0.5, sharp=True)
        self.layers.append(Layer(self._snowcaps(far, 560, (186, 196, 236), (150, 164, 214),
                                                (250, 250, 255)), 0.07, 250, 120))
        mid = _ridge(LAYER_W, 300, 130, 23, rough=0.5, sharp=True)
        self.layers.append(Layer(self._snowcaps(mid, 560, (120, 140, 200), (80, 98, 160),
                                                (236, 244, 255)), 0.2, 330, 210))
        self.layers.append(Layer(self._pines(520, (36, 52, 96), 29), 0.45, 430, 330))

    def _build_dunes(self):
        far = _ridge(LAYER_W, 300, 60, 31, octaves=3, rough=0.4)
        self.layers.append(Layer(_layer_from_heights(far, 520, (156, 66, 108), (110, 44, 90),
                                                     (255, 140, 120), 0.2), 0.08, 330, 140))
        mid = _ridge(LAYER_W, 260, 90, 33, octaves=3, rough=0.35)
        self.layers.append(Layer(_layer_from_heights(mid, 520, (120, 46, 76), (70, 24, 54),
                                                     rim=(255, 170, 120)), 0.22, 380, 220))
        self.layers.append(Layer(self._mesas(520, (52, 18, 44), 37), 0.45, 420, 320))

    def _build_core(self):
        self.layers.append(Layer(self._monoliths(560, (26, 8, 44), (255, 60, 220), 41, 0.0),
                                 0.12, 250, 130))
        self.layers.append(Layer(self._monoliths(560, (14, 4, 26), (90, 220, 255), 43, 0.3),
                                 0.3, 330, 240))
        mid = _ridge(LAYER_W, 260, 70, 47, rough=0.6, sharp=True)
        self.layers.append(Layer(_layer_from_heights(mid, 520, (10, 4, 20), (4, 2, 8),
                                                     rim=(255, 70, 230)), 0.48, 450, 340))

    # ---------------------------------------------------- silhouette makers
    def _skyline(self, h, top, bot, seed, lights=None):
        rng = random.Random(seed)
        s = pygame.Surface((LAYER_W, h), pygame.SRCALPHA)
        x = 0
        while x < LAYER_W:
            bw = rng.randint(40, 120)
            bh = rng.randint(80, 300)
            col = _mix(top, bot, rng.random() * 0.4)
            rect = pygame.Rect(x, h - bh, bw, bh)
            pygame.draw.rect(s, col, rect)
            if rng.random() < 0.35:  # tower / antenna
                tx = x + bw // 2
                pygame.draw.rect(s, col, (tx - 3, h - bh - rng.randint(40, 120), 6, 140))
            if rng.random() < 0.3:  # chimney
                pygame.draw.rect(s, col, (x + 6, h - bh - 50, 14, 60))
            # windows
            for wy in range(h - bh + 12, h - 10, 16):
                for wx in range(x + 6, x + bw - 6, 12):
                    if rng.random() < 0.12:
                        c = (110, 200, 255) if rng.random() < 0.7 else (255, 200, 120)
                        s.fill((c[0] // 3, c[1] // 3, c[2] // 3, 255), (wx, wy, 4, 6))
            x += bw + rng.randint(0, 20)
        return s

    def _snowcaps(self, heights, h, top, bot, cap):
        surf = _layer_from_heights(heights, h, top, bot)
        arr = pygame.surfarray.pixels3d(surf)
        alpha = pygame.surfarray.pixels_alpha(surf)
        hmin = heights.min()
        for x in range(LAYER_W):
            y0 = int(heights[x])
            depth = int(max(0, (hmin + 70 - y0)) * 0.6 + 6)
            if y0 < hmin + 90:
                y1 = min(h, y0 + depth)
                arr[x, y0:y1] = cap
        del arr, alpha
        return surf

    def _pines(self, h, col, seed):
        rng = random.Random(seed)
        s = pygame.Surface((LAYER_W, h), pygame.SRCALPHA)
        pygame.draw.rect(s, col, (0, h - 120, LAYER_W, 120))
        x = 0
        while x < LAYER_W:
            th = rng.randint(60, 180)
            tw = th * 0.42
            base = h - 110 + rng.randint(-10, 10)
            c = _mix(col, (20, 30, 60), rng.random() * 0.5)
            for k in range(4):
                yt = base - th + k * th * 0.2
                ww = tw * (0.45 + k * 0.2)
                pygame.draw.polygon(s, c, [(x, yt), (x - ww / 2, yt + th * 0.36),
                                           (x + ww / 2, yt + th * 0.36)])
            pygame.draw.rect(s, c, (x - 3, base - 10, 6, 30))
            x += rng.randint(14, 60)
        return s

    def _mesas(self, h, col, seed):
        rng = random.Random(seed)
        s = pygame.Surface((LAYER_W, h), pygame.SRCALPHA)
        x = 0
        while x < LAYER_W:
            mw = rng.randint(120, 320)
            mh = rng.randint(120, 300)
            top_w = mw * rng.uniform(0.5, 0.8)
            y0 = h - mh
            pts = [(x, h), (x + (mw - top_w) / 2, y0), (x + (mw + top_w) / 2, y0), (x + mw, h)]
            pygame.draw.polygon(s, col, pts)
            pygame.draw.line(s, (255, 150, 110), pts[1], pts[2], 2)
            x += mw + rng.randint(60, 260)
        pygame.draw.rect(s, col, (0, h - 40, LAYER_W, 40))
        return s

    def _monoliths(self, h, col, edge, seed, density):
        rng = random.Random(seed)
        s = pygame.Surface((LAYER_W, h), pygame.SRCALPHA)
        x = 20
        while x < LAYER_W - 60:
            mw = rng.randint(30, 90)
            mh = rng.randint(120, 380)
            y0 = h - mh
            pygame.draw.rect(s, col, (x, y0, mw, mh))
            pygame.draw.line(s, edge, (x, y0), (x + mw, y0), 2)
            pygame.draw.line(s, _mix(edge, col, 0.6), (x, y0), (x, h), 1)
            if rng.random() < 0.5:
                pygame.draw.rect(s, _mix(edge, col, 0.3), (x + mw // 2 - 2, y0 + 20, 4, mh // 3))
            x += mw + rng.randint(40, 160)
        return s

    # ---------------------------------------------------------------- draw
    def update(self, dt):
        self.t += dt

    def draw(self, target, cam_x, cam_y, level_h):
        target.blit(self.sky, (0, 0))
        span = max(1.0, level_h - H)
        v = min(1.0, max(0.0, cam_y / span))
        key = self.theme["key"]
        if key in ("grounds", "core"):
            for (x, y, ph) in self.twinkles:
                a = 0.5 + 0.5 * math.sin(self.t * 2.3 + ph)
                if a > 0.85:
                    sx = (x - cam_x * 0.02) % W
                    blit_glow(target, sx, y - v * 40, 6, (180, 200, 255), a - 0.3)
        for L in self.layers:
            ox = -int(cam_x * L.factor) % L.w
            y = int(L.y_base - v * L.y_travel)
            surf = L.surf
            target.blit(surf, (ox - L.w, y))
            target.blit(surf, (ox, y))
            bottom = y + surf.get_height()
            if bottom < H:
                # fill below the layer with its base colour
                c = surf.get_at((0, surf.get_height() - 1))
                if c.a > 0:
                    target.fill(c[:3], (0, bottom, W, H - bottom))
