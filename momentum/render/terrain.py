"""Pre-renders a level's static geometry into cached tiles."""
from __future__ import annotations

import math
import random

import numpy as np
import pygame

from .assets import noise_texture, surf_from_rgb

TILE = 512


def _lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def _scale(c, k):
    return tuple(max(0, min(255, int(v * k))) for v in c)


STYLE = {
    "ice": dict(top=(176, 228, 255), bottom=(70, 140, 214), rim=(240, 252, 255), alpha=220),
    "snow": dict(top=(246, 250, 255), bottom=(160, 186, 228), rim=(255, 255, 255)),
    "sand": dict(top=(238, 192, 124), bottom=(168, 104, 70), rim=(255, 230, 170)),
    "metal": dict(top=None, bottom=None, rim=None),
}


def signed_area(pts):
    s = 0.0
    n = len(pts)
    for i in range(n):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % n]
        s += x0 * y1 - x1 * y0
    return s


class TerrainRenderer:
    def __init__(self, level, theme, seed=1):
        self.level = level
        self.theme = theme
        self.rng = random.Random(hash(level.id) & 0xffff)
        W, H = level.w, level.h
        big = pygame.Surface((W, H), pygame.SRCALPHA)
        big.fill((0, 0, 0, 0))
        self.noise = noise_texture(256, 205, 255, seed=5)
        self.fine = noise_texture(128, 225, 255, seed=9, octaves=3, base_cells=16)
        for surf, pts in level.polys:
            self._fill_poly(big, surf, pts)
        for surf, pts in level.polys:
            self._edges(big, surf, pts)
        for surf, pts, rad in level.lines:
            self._line(big, surf, pts, rad)
        for sp in level.spikes:
            self._spikes(big, sp.a, sp.b)
        for mv in level.movers:
            if mv.track:
                self._track(big, mv.track)
        self.tiles = {}
        boxes = []
        for _surf, pts in level.polys:
            xs = [p[0] for p in pts]
            ys = [p[1] for p in pts]
            boxes.append((min(xs) - 40, min(ys) - 40, max(xs) + 40, max(ys) + 40))
        for _surf, pts, rad in level.lines:
            xs = [p[0] for p in pts]
            ys = [p[1] for p in pts]
            boxes.append((min(xs) - 40, min(ys) - 40, max(xs) + 40, max(ys) + 40))
        for sp in level.spikes:
            boxes.append((min(sp.a[0], sp.b[0]) - 40, min(sp.a[1], sp.b[1]) - 40,
                          max(sp.a[0], sp.b[0]) + 40, max(sp.a[1], sp.b[1]) + 40))
        for mv in level.movers:
            if mv.track:
                xs = [p[0] for p in mv.track]
                ys = [p[1] for p in mv.track]
                boxes.append((min(xs) - 40, min(ys) - 40, max(xs) + 40, max(ys) + 40))
        for tx in range(0, W, TILE):
            for ty in range(0, H, TILE):
                r = pygame.Rect(tx, ty, min(TILE, W - tx), min(TILE, H - ty))
                if any(not (b[2] < r.left or b[0] > r.right or b[3] < r.top or b[1] > r.bottom)
                       for b in boxes):
                    self.tiles[(tx // TILE, ty // TILE)] = big.subsurface(r).copy()
        del big

    # ------------------------------------------------------------------
    def _colors(self, surf):
        th = self.theme
        st = STYLE.get(surf)
        if surf == "metal":
            top = _lerp(th["terrain_top"], (120, 130, 150), 0.45)
            bot = _lerp(th["terrain_bottom"], (40, 44, 56), 0.4)
            return top, bot, _lerp(th["rim"], (230, 240, 255), 0.4), 255
        if st and st.get("top"):
            return st["top"], st["bottom"], st["rim"], st.get("alpha", 255)
        return th["terrain_top"], th["terrain_bottom"], th["rim"], 255

    def _fill_poly(self, big, surf, pts):
        top, bot, _rim, alpha = self._colors(surf)
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        x0, y0 = int(math.floor(min(xs))), int(math.floor(min(ys)))
        x1, y1 = int(math.ceil(max(xs))) + 1, int(math.ceil(max(ys))) + 1
        x0c, y0c = max(0, x0), max(0, y0)
        x1c, y1c = min(big.get_width(), x1), min(big.get_height(), y1)
        if x1c <= x0c or y1c <= y0c:
            return
        w, h = x1c - x0c, y1c - y0c
        local = [(px - x0c, py - y0c) for px, py in pts]
        # vertical gradient over the first 520 px below the polygon's top
        ys_ = (np.arange(h, dtype=np.float32) + (y0c - y0)) / 520.0
        t = np.clip(ys_, 0, 1) ** 0.8
        col = np.zeros((h, 3), np.float32)
        for c in range(3):
            col[:, c] = top[c] * (1 - t) + bot[c] * t
        # subtle strata bands
        if surf in ("rock", "neon", "snow", "sand"):
            band = np.sin((np.arange(h) + y0c) / 23.0) * np.sin((np.arange(h) + y0c) / 61.0)
            col *= (1.0 + 0.05 * band)[:, None]
        arr = np.repeat(col[:, None, :], w, axis=1)
        fill = surf_from_rgb(np.clip(arr, 0, 255).astype(np.uint8))
        # texture
        nz = self.noise if surf != "ice" else self.fine
        nw = nz.get_width()
        for tx in range(-(x0c % nw), w, nw):
            for ty in range(-(y0c % nw), h, nw):
                fill.blit(nz, (tx, ty), special_flags=pygame.BLEND_RGB_MULT)
        self._pattern(fill, surf, x0c, y0c, w, h, top, bot)
        fill = fill.convert_alpha() if pygame.display.get_surface() else fill.convert_alpha()
        mask = pygame.Surface((w, h), pygame.SRCALPHA)
        mask.fill((0, 0, 0, 0))
        pygame.draw.polygon(mask, (255, 255, 255, alpha), local)
        fill.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        big.blit(fill, (x0c, y0c))

    def _pattern(self, fill, surf, ox, oy, w, h, top, bot):
        rng = self.rng
        if surf == "metal":
            line = _scale(top, 0.72)
            hi = _scale(top, 1.12)
            for x in range(-(ox % 96), w, 96):
                pygame.draw.line(fill, line, (x, 0), (x, h), 2)
                pygame.draw.line(fill, hi, (x + 2, 0), (x + 2, h), 1)
            for y in range(-(oy % 96), h, 96):
                pygame.draw.line(fill, line, (0, y), (w, y), 2)
                pygame.draw.line(fill, hi, (0, y + 2), (w, y + 2), 1)
                for x in range(-(ox % 96), w, 96):
                    for (rx, ry) in ((10, 10), (86, 10)):
                        pygame.draw.circle(fill, _scale(top, 0.6), (x + rx, y + ry), 3)
                        pygame.draw.circle(fill, _scale(top, 1.25), (x + rx - 1, y + ry - 1), 1)
        elif surf == "ice":
            for _ in range(max(2, w * h // 9000)):
                x = rng.randrange(-60, w)
                y = rng.randrange(0, h)
                L = rng.randrange(20, 90)
                c = _lerp(top, (255, 255, 255), 0.6)
                pygame.draw.line(fill, c, (x, y), (x + L, y - L), rng.choice((1, 1, 2, 3)))
        elif surf == "sand":
            for y in range(-(oy % 18), h, 18):
                ph = rng.random() * 6
                pts = [(x, y + math.sin(x / 26.0 + ph) * 4) for x in range(0, w + 20, 20)]
                if len(pts) > 1:
                    pygame.draw.lines(fill, _scale(top, 0.9), False, pts, 2)
        elif surf in ("rock", "neon"):
            for _ in range(max(1, w * h // 26000)):
                x = rng.randrange(0, max(1, w))
                y = rng.randrange(30, max(31, h))
                r = rng.randrange(3, 10)
                pygame.draw.circle(fill, _scale(_lerp(top, bot, min(1, y / 520)), 0.82), (x, y), r)
                pygame.draw.circle(fill, _scale(_lerp(top, bot, min(1, y / 520)), 1.08),
                                   (x - 1, y - 1), max(1, r - 3))

    def _edges(self, big, surf, pts):
        th = self.theme
        top, bot, rim, _a = self._colors(surf)
        outline = th["outline"]
        S = signed_area(pts)
        n = len(pts)
        key = th["key"]
        for i in range(n):
            ax, ay = pts[i]
            bx, by = pts[(i + 1) % n]
            dx, dy = bx - ax, by - ay
            L = math.hypot(dx, dy)
            if L < 0.5:
                continue
            if S > 0:
                nx, ny = dy / L, -dx / L
            else:
                nx, ny = -dy / L, dx / L
            if ny < -0.35:
                # lit top edge: thick rim + bright core + soft inner glow
                inner = (ax - nx * 5, ay - ny * 5), (bx - nx * 5, by - ny * 5)
                pygame.draw.line(big, _lerp(top, rim, 0.35), inner[0], inner[1], 9)
                pygame.draw.line(big, rim, (ax - nx * 1.5, ay - ny * 1.5),
                                 (bx - nx * 1.5, by - ny * 1.5), 4)
                pygame.draw.aaline(big, _lerp(rim, (255, 255, 255), 0.5), (ax, ay), (bx, by))
                self._decor_top(big, surf, ax, ay, bx, by, nx, ny, L, key)
            else:
                lit = max(0.0, -nx) * 0.5
                c = _lerp(_scale(bot, 0.6), rim, lit * 0.6)
                pygame.draw.line(big, outline, (ax, ay), (bx, by), 3)
                pygame.draw.line(big, c, (ax - nx * 3, ay - ny * 3), (bx - nx * 3, by - ny * 3), 2)
                pygame.draw.aaline(big, outline, (ax, ay), (bx, by))
                if ny > 0.6 and key == "glacier":
                    self._icicles(big, ax, ay, bx, by, L)
        # rounded joints on rim corners
        for i in range(n):
            ax, ay = pts[i]
            pygame.draw.circle(big, _lerp(top, rim, 0.5), (int(ax), int(ay)), 2)

    def _decor_top(self, big, surf, ax, ay, bx, by, nx, ny, L, key):
        rng = self.rng
        if ny > -0.75:
            return
        step = 34
        d = rng.uniform(4, step)
        while d < L - 4:
            t = d / L
            x, y = ax + (bx - ax) * t, ay + (by - ay) * t
            r = rng.random()
            if key == "grounds":
                if r < 0.16:
                    pygame.draw.circle(big, (110, 235, 255), (int(x), int(y + 9)), 2)
                    pygame.draw.circle(big, (40, 90, 120), (int(x), int(y + 9)), 4, 1)
                elif r < 0.4:
                    for k in range(3):
                        hx = x + rng.uniform(-6, 6)
                        pygame.draw.line(big, (90, 120, 160), (hx, y), (hx + rng.uniform(-3, 3),
                                                                        y - rng.uniform(3, 8)), 1)
            elif key == "glacier":
                if r < 0.35 and surf != "ice":
                    w = rng.uniform(14, 30)
                    pygame.draw.ellipse(big, (255, 255, 255),
                                        (x - w / 2, y - 5, w, 9))
            elif key == "dunes":
                if r < 0.2:
                    w = rng.uniform(5, 11)
                    pygame.draw.ellipse(big, (120, 70, 60), (x - w / 2, y - w * 0.45, w, w * 0.6))
                    pygame.draw.ellipse(big, (200, 140, 110), (x - w / 2 + 1, y - w * 0.45, w * 0.5,
                                                               w * 0.25))
                elif r < 0.38:
                    for k in range(4):
                        ang = rng.uniform(-1.2, 1.2)
                        hh = rng.uniform(6, 13)
                        pygame.draw.line(big, (170, 120, 70), (x, y),
                                         (x + math.sin(ang) * hh, y - math.cos(ang) * hh), 1)
            elif key == "core":
                if r < 0.12:
                    pygame.draw.rect(big, (255, 80, 230), (x - 6, y + 8, 12, 3))
                    pygame.draw.rect(big, (255, 200, 250), (x - 4, y + 9, 8, 1))
            d += rng.uniform(step * 0.6, step * 1.4)

    def _icicles(self, big, ax, ay, bx, by, L):
        rng = self.rng
        d = rng.uniform(5, 20)
        while d < L - 5:
            t = d / L
            x, y = ax + (bx - ax) * t, ay + (by - ay) * t
            hh = rng.uniform(8, 26)
            w = rng.uniform(4, 8)
            pygame.draw.polygon(big, (200, 236, 255), [(x - w / 2, y), (x + w / 2, y), (x, y + hh)])
            pygame.draw.line(big, (255, 255, 255), (x - w / 4, y), (x, y + hh * 0.7), 1)
            d += rng.uniform(10, 34)

    def _line(self, big, surf, pts, rad):
        top, bot, rim, _a = self._colors(surf)
        w = int(rad * 2)
        for i in range(len(pts) - 1):
            pygame.draw.line(big, self.theme["outline"], pts[i], pts[i + 1], w + 4)
        for p in pts:
            pygame.draw.circle(big, self.theme["outline"], (int(p[0]), int(p[1])), int(rad) + 2)
        for i in range(len(pts) - 1):
            pygame.draw.line(big, _lerp(top, bot, 0.3), pts[i], pts[i + 1], w)
        for p in pts:
            pygame.draw.circle(big, _lerp(top, bot, 0.3), (int(p[0]), int(p[1])), int(rad))
        for i in range(len(pts) - 1):
            (ax, ay), (bx, by) = pts[i], pts[i + 1]
            L = math.hypot(bx - ax, by - ay) or 1
            nx, ny = -(by - ay) / L, (bx - ax) / L
            if ny > 0:
                nx, ny = -nx, -ny
            off = rad * 0.55
            pygame.draw.line(big, rim, (ax + nx * off, ay + ny * off), (bx + nx * off, by + ny * off), 2)

    def _spikes(self, big, a, b):
        ax, ay = a
        bx, by = b
        L = math.hypot(bx - ax, by - ay)
        tx, ty = (bx - ax) / L, (by - ay) / L
        nx, ny = ty, -tx
        n = max(1, int(L // 18))
        step = L / n
        base_col = (70, 74, 92)
        pygame.draw.line(big, (30, 30, 40), a, b, 8)
        for i in range(n):
            c0 = i * step
            p0 = (ax + tx * c0, ay + ty * c0)
            p1 = (ax + tx * (c0 + step), ay + ty * (c0 + step))
            mid = c0 + step / 2
            tip = (ax + tx * mid + nx * 20, ay + ty * mid + ny * 20)
            pygame.draw.polygon(big, base_col, [p0, p1, tip])
            m0 = (ax + tx * (mid - step * 0.18) + nx * 4, ay + ty * (mid - step * 0.18) + ny * 4)
            pygame.draw.polygon(big, (170, 176, 196), [m0, (ax + tx * mid + nx * 4, ay + ty * mid + ny * 4), tip])
            pygame.draw.circle(big, (255, 70, 90), (int(tip[0]), int(tip[1])), 2)

    def _track(self, big, pts):
        col = _scale(self.theme["rim"], 0.45)
        for i in range(len(pts) - 1):
            (ax, ay), (bx, by) = pts[i], pts[i + 1]
            L = math.hypot(bx - ax, by - ay)
            n = max(1, int(L // 14))
            for k in range(n):
                if k % 2 == 0:
                    t0, t1 = k / n, min(1.0, (k + 1) / n)
                    pygame.draw.line(big, col, (ax + (bx - ax) * t0, ay + (by - ay) * t0),
                                     (ax + (bx - ax) * t1, ay + (by - ay) * t1), 2)
        for p in pts:
            pygame.draw.circle(big, col, (int(p[0]), int(p[1])), 5, 2)

    # ------------------------------------------------------------------
    def draw(self, target, ox, oy):
        tw, th = target.get_size()
        x0 = int(ox // TILE)
        y0 = int(oy // TILE)
        x1 = int((ox + tw) // TILE)
        y1 = int((oy + th) // TILE)
        tiles = self.tiles
        for tx in range(x0, x1 + 1):
            for ty in range(y0, y1 + 1):
                t = tiles.get((tx, ty))
                if t is not None:
                    target.blit(t, (tx * TILE - ox, ty * TILE - oy))
