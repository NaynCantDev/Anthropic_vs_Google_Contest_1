"""Screen-space weather with parallax depth (dust, snow, sand, embers)."""
from __future__ import annotations

import math
import random

import pygame

from .. import config
from .assets import glow

W, H = config.WIDTH, config.HEIGHT


class Ambient:
    def __init__(self, kind, count=None):
        self.kind = kind
        n = count or {"dust": 60, "snow": 120, "sand": 80, "embers": 70}.get(kind, 50)
        self.p = []
        for _ in range(n):
            z = random.uniform(0.25, 1.0)
            self.p.append([random.uniform(0, W), random.uniform(0, H), z, random.random() * 6.28])
        self.t = 0.0
        self.last = None

    def update(self, dt, cam_x, cam_y):
        self.t += dt
        if self.last is None:
            self.last = (cam_x, cam_y)
        dx, dy = cam_x - self.last[0], cam_y - self.last[1]
        self.last = (cam_x, cam_y)
        k = self.kind
        for q in self.p:
            z = q[2]
            q[0] -= dx * z * 0.6
            q[1] -= dy * z * 0.6
            if k == "snow":
                q[0] += math.sin(self.t * 0.9 + q[3]) * 22 * dt * z
                q[1] += 46 * z * dt
            elif k == "sand":
                q[0] += 180 * z * dt
                q[1] += math.sin(self.t * 2 + q[3]) * 14 * dt
            elif k == "embers":
                q[0] += math.sin(self.t * 1.3 + q[3]) * 18 * dt
                q[1] -= 34 * z * dt
            else:
                q[0] += math.sin(self.t * 0.4 + q[3]) * 8 * dt
                q[1] += math.cos(self.t * 0.3 + q[3]) * 6 * dt
            q[0] %= W
            q[1] %= H

    def draw(self, surf):
        k = self.kind
        t = self.t
        for x, y, z, ph in self.p:
            if k == "snow":
                r = max(1, int(1 + z * 2.4))
                c = int(200 + 55 * z)
                pygame.draw.circle(surf, (c, c, 255), (int(x), int(y)), r)
            elif k == "sand":
                c = (int(220 * z + 30), int(170 * z + 30), int(120 * z + 20))
                pygame.draw.line(surf, c, (x, y), (x - 10 * z, y), 1)
            elif k == "embers":
                a = 0.4 + 0.6 * abs(math.sin(t * 2 + ph))
                g = glow(int(3 + z * 4), (255, 70, 200), a * z)
                surf.blit(g, (x - g.get_width() / 2, y - g.get_height() / 2),
                          special_flags=pygame.BLEND_ADD)
            else:
                a = 0.3 + 0.7 * abs(math.sin(t * 0.8 + ph))
                g = glow(int(2 + z * 3), (120, 200, 255), a * z * 0.8)
                surf.blit(g, (x - g.get_width() / 2, y - g.get_height() / 2),
                          special_flags=pygame.BLEND_ADD)
