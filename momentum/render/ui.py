"""Broadcast-style UI kit: slanted panels, buttons, sliders, icons, key caps."""
from __future__ import annotations

import math

import pygame

from .. import config

_panel_cache = {}


def ease_out(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def ease_in_out(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def ease_back(t):
    t = max(0.0, min(1.0, t))
    c1 = 1.70158
    c3 = c1 + 1
    return 1 + c3 * (t - 1) ** 3 + c1 * (t - 1) ** 2


def lerp(a, b, t):
    return a + (b - a) * t


def lerp_col(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def text(surf, fonts, s, size, color, pos, anchor="topleft", bold=False, shadow=True,
         mono=False, alpha=255):
    img = fonts.render(s, size, color, bold, mono)
    r = img.get_rect(**{anchor: (int(pos[0]), int(pos[1]))})
    if shadow:
        sh = fonts.render(s, size, (0, 0, 0), bold, mono)
        if alpha < 255:
            sh = sh.copy()
            sh.set_alpha(int(alpha * 0.5))
        else:
            sh = sh.copy()
            sh.set_alpha(130)
        surf.blit(sh, (r.x + 2, r.y + 2))
    if alpha < 255:
        img = img.copy()
        img.set_alpha(alpha)
    surf.blit(img, r)
    return r


def slant_poly(rect, skew):
    x, y, w, h = rect
    return [(x + skew, y), (x + w, y), (x + w - skew, y + h), (x, y + h)]


def panel(surf, rect, color=(10, 14, 30), alpha=210, skew=14, accent=None, accent_w=5,
          border=None):
    rect = pygame.Rect(rect)
    key = (rect.w, rect.h, color, alpha, skew, accent, accent_w, border)
    img = _panel_cache.get(key)
    if img is None:
        img = pygame.Surface((rect.w + 2, rect.h + 2), pygame.SRCALPHA)
        pts = slant_poly((0, 0, rect.w, rect.h), skew)
        pygame.draw.polygon(img, (*color, alpha), pts)
        if border:
            pygame.draw.lines(img, (*border, 200), True, pts, 1)
        if accent:
            a = [(skew, 0), (skew + accent_w, 0), (accent_w, rect.h), (0, rect.h)]
            pygame.draw.polygon(img, (*accent, 255), a)
        if len(_panel_cache) > 300:
            _panel_cache.clear()
        _panel_cache[key] = img
    surf.blit(img, rect.topleft)


def gem_icon(surf, x, y, size, color=(90, 240, 255), filled=True, spin=1.0):
    w = size * 0.62 * spin
    pts = [(x, y - size), (x + w, y - size * 0.25), (x, y + size), (x - w, y - size * 0.25)]
    if filled:
        pygame.draw.polygon(surf, color, pts)
        pygame.draw.polygon(surf, lerp_col(color, (255, 255, 255), 0.6),
                            [(x, y - size), (x + w * 0.5, y - size * 0.3), (x, y - size * 0.1),
                             (x - w * 0.5, y - size * 0.3)])
        pygame.draw.aalines(surf, (255, 255, 255), True, pts)
    else:
        pygame.draw.polygon(surf, (60, 70, 90), pts, 2)


def star_points(x, y, r, inner=0.45, n=5, rot=-math.pi / 2):
    pts = []
    for i in range(n * 2):
        rr = r if i % 2 == 0 else r * inner
        a = rot + i * math.pi / n
        pts.append((x + math.cos(a) * rr, y + math.sin(a) * rr))
    return pts


def star_icon(surf, x, y, r, color=config.ACCENT, filled=True):
    pts = star_points(x, y, r)
    if filled:
        pygame.draw.polygon(surf, color, pts)
        pygame.draw.polygon(surf, lerp_col(color, (255, 255, 255), 0.5),
                            star_points(x - r * 0.08, y - r * 0.1, r * 0.45))
        pygame.draw.aalines(surf, lerp_col(color, (90, 50, 0), 0.4), True, pts)
    else:
        pygame.draw.polygon(surf, (40, 46, 70), pts)
        pygame.draw.aalines(surf, (90, 100, 130), True, pts)


def lock_icon(surf, x, y, s, color=(150, 160, 190)):
    pygame.draw.rect(surf, color, (x - s * 0.5, y - s * 0.1, s, s * 0.8), border_radius=3)
    pygame.draw.arc(surf, color, (x - s * 0.35, y - s * 0.7, s * 0.7, s * 1.0), 0, math.pi, 3)


def keycap(surf, fonts, label, x, y, size=16, color=(230, 236, 255), anchor="topleft"):
    img = fonts.render(label, size, (16, 20, 34), True)
    w = max(img.get_width() + 12, size + 10)
    h = size + 10
    r = pygame.Rect(0, 0, w, h)
    setattr(r, anchor, (int(x), int(y)))
    pygame.draw.rect(surf, (20, 24, 40), r.move(0, 3), border_radius=5)
    pygame.draw.rect(surf, color, r, border_radius=5)
    surf.blit(img, img.get_rect(center=r.center))
    return r


class Button:
    def __init__(self, rect, label, action=None, sub=None, accent=config.ACCENT, enabled=True,
                 size=30, data=None):
        self.rect = pygame.Rect(rect)
        self.label = label
        self.sub = sub
        self.action = action
        self.accent = accent
        self.enabled = enabled
        self.size = size
        self.hover = 0.0
        self.focused = False
        self.data = data
        self.press = 0.0

    def contains(self, pos):
        return self.rect.collidepoint(pos)

    def update(self, dt, mouse_pos):
        target = 1.0 if (self.focused and self.enabled) else 0.0
        self.hover += (target - self.hover) * min(1.0, dt * 14)
        self.press = max(0.0, self.press - dt * 4)

    def draw(self, surf, fonts):
        h = self.hover
        r = self.rect.move(int(h * 14), 0)
        col = lerp_col((12, 16, 34), (26, 32, 62), h)
        panel(surf, r, col, 215, skew=16, accent=self.accent if self.enabled else (70, 76, 96),
              accent_w=int(5 + h * 9))
        if h > 0.02:
            w = int((r.w - 40) * h)
            pygame.draw.line(surf, self.accent, (r.x + 30, r.bottom - 3), (r.x + 30 + w, r.bottom - 3), 2)
        c = (255, 255, 255) if self.enabled else (110, 118, 140)
        text(surf, fonts, self.label, self.size, c, (r.x + 34, r.centery - (8 if self.sub else 0)),
             "midleft", bold=True)
        if self.sub:
            text(surf, fonts, self.sub, 15, lerp_col((140, 150, 180), self.accent, h),
                 (r.x + 36, r.centery + 17), "midleft", shadow=False)


class Slider:
    def __init__(self, rect, label, value, on_change, fmt=lambda v: f"{int(v * 100)}%"):
        self.rect = pygame.Rect(rect)
        self.label = label
        self.value = value
        self.on_change = on_change
        self.fmt = fmt
        self.drag = False
        self.focused = False
        self.hover = 0.0

    def handle(self, ev):
        track = self.track_rect()
        if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1 and \
                self.rect.collidepoint(ev.pos):
            self.drag = True
            self._set_from(ev.pos[0], track)
            return True
        if ev.type == pygame.MOUSEBUTTONUP and ev.button == 1:
            self.drag = False
        if ev.type == pygame.MOUSEMOTION and self.drag:
            self._set_from(ev.pos[0], track)
            return True
        return False

    def nudge(self, d):
        self.value = max(0.0, min(1.0, self.value + d))
        self.on_change(self.value)

    def _set_from(self, x, track):
        self.value = max(0.0, min(1.0, (x - track.x) / track.w))
        self.on_change(self.value)

    def track_rect(self):
        return pygame.Rect(self.rect.x + self.rect.w * 0.45, self.rect.centery - 3,
                           self.rect.w * 0.42, 6)

    def update(self, dt, mouse_pos):
        target = 1.0 if self.focused else 0.0
        self.hover += (target - self.hover) * min(1.0, dt * 14)

    def draw(self, surf, fonts):
        r = self.rect
        panel(surf, r, lerp_col((12, 16, 34), (26, 32, 62), self.hover), 200, skew=12,
              accent=config.ACCENT2, accent_w=int(4 + self.hover * 6))
        text(surf, fonts, self.label, 22, (235, 240, 255), (r.x + 30, r.centery), "midleft", True)
        t = self.track_rect()
        pygame.draw.rect(surf, (40, 46, 72), t, border_radius=3)
        fw = int(t.w * self.value)
        pygame.draw.rect(surf, config.ACCENT2, (t.x, t.y, fw, t.h), border_radius=3)
        pygame.draw.circle(surf, (255, 255, 255), (t.x + fw, t.centery), 9)
        pygame.draw.circle(surf, config.ACCENT2, (t.x + fw, t.centery), 5)
        text(surf, fonts, self.fmt(self.value), 20, (200, 210, 235), (r.right - 24, r.centery),
             "midright", True)


class Toggle:
    def __init__(self, rect, label, value, on_change, labels=("OFF", "ON")):
        self.rect = pygame.Rect(rect)
        self.label = label
        self.value = value
        self.on_change = on_change
        self.labels = labels
        self.focused = False
        self.hover = 0.0
        self.anim = 1.0 if value else 0.0

    def handle(self, ev):
        if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1 and self.rect.collidepoint(ev.pos):
            self.flip()
            return True
        return False

    def flip(self):
        self.value = not self.value
        self.on_change(self.value)

    def update(self, dt, mouse_pos):
        target = 1.0 if self.focused else 0.0
        self.hover += (target - self.hover) * min(1.0, dt * 14)
        self.anim += ((1.0 if self.value else 0.0) - self.anim) * min(1.0, dt * 16)

    def draw(self, surf, fonts):
        r = self.rect
        panel(surf, r, lerp_col((12, 16, 34), (26, 32, 62), self.hover), 200, skew=12,
              accent=config.ACCENT2, accent_w=int(4 + self.hover * 6))
        text(surf, fonts, self.label, 22, (235, 240, 255), (r.x + 30, r.centery), "midleft", True)
        sw = pygame.Rect(0, 0, 64, 28)
        sw.midright = (r.right - 30, r.centery)
        pygame.draw.rect(surf, lerp_col((50, 56, 84), (40, 170, 120), self.anim), sw,
                         border_radius=14)
        kx = sw.x + 14 + int(self.anim * 36)
        pygame.draw.circle(surf, (255, 255, 255), (kx, sw.centery), 11)
        text(surf, fonts, self.labels[1 if self.value else 0], 16, (200, 210, 235),
             (sw.x - 12, sw.centery), "midright", True, shadow=False)
