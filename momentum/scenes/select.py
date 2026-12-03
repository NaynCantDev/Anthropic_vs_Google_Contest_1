"""World & level select."""
from __future__ import annotations

import math

import pygame

from .. import config
from ..app import Scene
from ..levels import LEVELS
from ..render.assets import blit_glow
from ..render.ui import (ease_back, ease_out, gem_icon, lerp_col, lock_icon, panel, star_icon,
                         text)

W, H = config.WIDTH, config.HEIGHT


class SelectScene(Scene):
    music = "menu"

    def __init__(self, app, world=None, unlocked_world=False):
        super().__init__(app)
        self.t = 0.0
        self.worlds = [[i for i, d in enumerate(LEVELS) if d["world"] == w]
                       for w in range(len(config.WORLDS))]
        if world is None:
            world = 0
            for w, idxs in enumerate(self.worlds):
                if idxs and self.unlocked(idxs[0]):
                    world = w
        self.world = world
        self.sel = self._first_open(world)
        self.anim = {}
        self.fly = 0.0
        self.unlock_fx = 1.0 if unlocked_world else 0.0
        self.thumbs = {}

    # ------------------------------------------------------------------
    def unlocked(self, idx):
        if self.app.settings.get("unlock_all") or idx == 0:
            return True
        return self.app.save.best(LEVELS[idx - 1]["id"]) is not None

    def _first_open(self, w):
        idxs = self.worlds[w]
        for i in idxs:
            if self.unlocked(i) and not self.app.save.best(LEVELS[i]["id"]):
                return idxs.index(i)
        return 0

    def world_unlocked(self, w):
        idxs = self.worlds[w]
        return bool(idxs) and self.unlocked(idxs[0])

    def stars(self, idx):
        d = LEVELS[idx]
        return self.app.save.medals(d["id"], d["par"], len(d.get("gems", [])))

    def _play(self, idx):
        if not self.unlocked(idx):
            self.app.audio.play("back", 0.6)
            return
        from .play import PlayScene
        app = self.app
        app.audio.play("click", 0.8)
        app.go(lambda: PlayScene(app, idx))

    def _back(self):
        from .title import TitleScene
        app = self.app
        app.audio.play("back", 0.6)
        app.go(lambda: TitleScene(app))

    def _set_world(self, w):
        w %= len(config.WORLDS)
        if w != self.world:
            self.world = w
            self.sel = self._first_open(w)
            self.fly = 0.0
            self.app.audio.play("hover", 0.6)

    # ------------------------------------------------------------------ layout
    def world_rects(self):
        out = []
        tw = 270
        x0 = (W - (tw * 4 + 24 * 3)) / 2
        for w in range(len(config.WORLDS)):
            out.append(pygame.Rect(x0 + w * (tw + 24), 130, tw, 92))
        return out

    def level_rects(self):
        idxs = self.worlds[self.world]
        cw, ch = 360, 300
        x0 = (W - (cw * len(idxs) + 30 * (len(idxs) - 1))) / 2
        return [pygame.Rect(x0 + i * (cw + 30), 290, cw, ch) for i in range(len(idxs))]

    # ------------------------------------------------------------------
    def handle(self, ev):
        idxs = self.worlds[self.world]
        if ev.type == pygame.KEYDOWN:
            if ev.key == pygame.K_ESCAPE:
                self._back()
            elif ev.key in (pygame.K_LEFT, pygame.K_a):
                if self.sel > 0:
                    self.sel -= 1
                    self.app.audio.play("hover", 0.5)
                else:
                    self._set_world(self.world - 1)
                    self.sel = len(self.worlds[self.world]) - 1
            elif ev.key in (pygame.K_RIGHT, pygame.K_d):
                if self.sel < len(idxs) - 1:
                    self.sel += 1
                    self.app.audio.play("hover", 0.5)
                else:
                    self._set_world(self.world + 1)
                    self.sel = 0
            elif ev.key in (pygame.K_UP, pygame.K_q, pygame.K_PAGEUP):
                self._set_world(self.world - 1)
            elif ev.key in (pygame.K_DOWN, pygame.K_e, pygame.K_TAB, pygame.K_PAGEDOWN):
                self._set_world(self.world + 1)
            elif ev.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER):
                self._play(idxs[self.sel])
        elif ev.type == pygame.MOUSEMOTION:
            for i, r in enumerate(self.level_rects()):
                if r.collidepoint(ev.pos) and self.sel != i:
                    self.sel = i
                    self.app.audio.play("hover", 0.4)
        elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
            for w, r in enumerate(self.world_rects()):
                if r.collidepoint(ev.pos):
                    self._set_world(w)
                    return
            for i, r in enumerate(self.level_rects()):
                if r.collidepoint(ev.pos):
                    self._play(idxs[i])
                    return
            if pygame.Rect(30, 26, 150, 44).collidepoint(ev.pos):
                self._back()
        elif ev.type == pygame.MOUSEWHEEL:
            self._set_world(self.world - ev.y)

    def update(self, dt):
        self.t += dt
        self.fly += dt
        self.unlock_fx = max(0.0, self.unlock_fx - dt * 0.5)
        idxs = self.worlds[self.world]
        for i in range(len(idxs)):
            a = self.anim.get(i, 0.0)
            target = 1.0 if i == self.sel else 0.0
            self.anim[i] = a + (target - a) * min(1.0, dt * 12)

    def _thumb(self, w, size):
        key = (w, size)
        if key not in self.thumbs:
            bg = self.app.background_for(w)
            s = pygame.Surface((W, H))
            bg.draw(s, 200, 500, 1400)
            self.thumbs[key] = pygame.transform.smoothscale(s, size)
        return self.thumbs[key]

    def draw(self, surf):
        th = config.WORLDS[self.world]
        bg = self.app.background_for(self.world)
        bg.update(0)
        bg.draw(surf, self.t * 40, 500, 1400)
        dim = self.app.cache.get("select_dim")
        if dim is None:
            dim = pygame.Surface((W, H), pygame.SRCALPHA)
            dim.fill((4, 6, 16, 120))
            self.app.cache["select_dim"] = dim
        surf.blit(dim, (0, 0))
        fonts = self.app.fonts
        panel(surf, (30, 26, 150, 44), (8, 10, 24), 200, skew=10, accent=config.ACCENT)
        text(surf, fonts, "‹  BACK", 20, (255, 255, 255), (54, 48), "midleft", True)
        text(surf, fonts, "SELECT LEVEL", 44, (255, 255, 255), (W / 2, 30), "midtop", True)
        total = sum(self.stars(i) for i in range(len(LEVELS)))
        star_icon(surf, W - 150, 50, 14)
        text(surf, fonts, f"{total} / {len(LEVELS) * 3}", 24, (255, 255, 255), (W - 130, 50),
             "midleft", True)
        # world tabs
        for w, r in enumerate(self.world_rects()):
            cur = w == self.world
            open_ = self.world_unlocked(w)
            wt = config.WORLDS[w]
            thumb = self._thumb(w, (r.w, r.h))
            surf.blit(thumb, r)
            if not cur:
                sh = pygame.Surface(r.size, pygame.SRCALPHA)
                sh.fill((0, 0, 0, 140))
                surf.blit(sh, r)
            pygame.draw.rect(surf, wt["accent"] if cur else (60, 66, 90), r, 3 if cur else 1)
            text(surf, fonts, f"WORLD {w + 1}", 13, wt["accent"], (r.x + 12, r.y + 10), bold=True)
            text(surf, fonts, wt["name"], 22, (255, 255, 255) if open_ else (130, 136, 160),
                 (r.x + 12, r.y + 28), bold=True)
            st = sum(self.stars(i) for i in self.worlds[w])
            star_icon(surf, r.x + 20, r.bottom - 17, 8)
            text(surf, fonts, f"{st}/{len(self.worlds[w]) * 3}", 15, config.ACCENT,
                 (r.x + 34, r.bottom - 26), bold=True)
            if not open_:
                lock_icon(surf, r.right - 28, r.y + 30, 22)
        text(surf, fonts, th["tagline"], 18, (200, 210, 235), (W / 2, 240), "midtop", False)
        # level cards
        idxs = self.worlds[self.world]
        for i, r in enumerate(self.level_rects()):
            idx = idxs[i]
            d = LEVELS[idx]
            a = self.anim.get(i, 0.0)
            intro = ease_back((self.fly - i * 0.07) / 0.35)
            rr = r.move(0, int((1 - intro) * 60 - a * 12))
            open_ = self.unlocked(idx)
            col = lerp_col((10, 12, 28), (24, 30, 58), a)
            panel(surf, rr, col, 225, skew=22, accent=th["accent"] if open_ else (70, 70, 90),
                  accent_w=int(8 + 10 * a))
            if a > 0.05:
                blit_glow(surf, rr.centerx, rr.centery, int(220 * a), th["accent"], 0.18 * a)
            text(surf, fonts, d["id"], 64, th["accent"] if open_ else (90, 96, 120),
                 (rr.x + 44, rr.y + 20), bold=True)
            text(surf, fonts, d["name"], 28, (255, 255, 255) if open_ else (120, 126, 150),
                 (rr.x + 44, rr.y + 100), bold=True)
            text(surf, fonts, f"PAR {d['par']}", 18, (170, 180, 210), (rr.x + 44, rr.y + 140), bold=True)
            mats = d.get("materials", ["rubber"])
            mx = rr.x + 44
            for m in mats:
                ui = config.MATERIAL_UI[m]
                img = self.app.skin(m, d["world"]).frames[int(self.t * 20) % 96 if a > 0.5 else 0]
                img = pygame.transform.smoothscale(img, (28, 28))
                surf.blit(img, (mx, rr.y + 172))
                mx += 34
            if not open_:
                lock_icon(surf, rr.right - 60, rr.y + 50, 30)
                text(surf, fonts, "LOCKED", 16, (130, 136, 160), (rr.x + 44, rr.bottom - 50), bold=True)
                continue
            best = self.app.save.best(d["id"])
            m = self.stars(idx)
            for k in range(3):
                star_icon(surf, rr.x + 60 + k * 44, rr.bottom - 52, 17, filled=k < m)
            if best:
                text(surf, fonts, f"BEST {best['strokes']}", 16, (220, 228, 250),
                     (rr.right - 40, rr.bottom - 70), "topright", True)
                gx = rr.right - 40
                for g in range(len(d.get("gems", []))):
                    gem_icon(surf, gx - g * 22, rr.bottom - 34, 8, filled=g < best["gems"])
            else:
                text(surf, fonts, "NEW", 16, config.GOOD, (rr.right - 40, rr.bottom - 64),
                     "topright", True)
        text(surf, fonts, "LEFT / RIGHT: LEVEL  ·  UP / DOWN / WHEEL: WORLD  ·  ENTER: PLAY  ·  ESC: BACK", 14,
             (150, 160, 190), (W / 2, H - 22), "midbottom", False)
        if self.unlock_fx > 0:
            k = self.unlock_fx
            text(surf, fonts, f"WORLD {self.world + 1} UNLOCKED", 52,
                 lerp_col((0, 0, 0), config.ACCENT, min(1, k * 2)), (W / 2, H - 110), "center", True)
