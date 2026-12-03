"""Cinematic camera: critically damped follow, velocity look-ahead, trauma shake."""
from __future__ import annotations

import math
import random

from .. import config


class Camera:
    def __init__(self, level_w, level_h):
        self.w, self.h = config.WIDTH, config.HEIGHT
        self.lw, self.lh = level_w, level_h
        self.x = self.w / 2
        self.y = self.h / 2
        self.vx = self.vy = 0.0
        self.trauma = 0.0
        self.shake_scale = 1.0
        self.sx = self.sy = 0.0
        self.t = 0.0
        self.look_x = self.look_y = 0.0
        self.seed = random.random() * 100

    def snap(self, x, y):
        self.x, self.y = self._clamp(x, y)
        self.vx = self.vy = 0.0

    def _clamp(self, x, y):
        hw, hh = self.w / 2, self.h / 2
        x = min(max(x, hw), max(hw, self.lw - hw))
        y = min(max(y, hh), max(hh, self.lh - hh))
        return x, y

    def follow(self, tx, ty, dt, vx=0.0, vy=0.0, stiffness=5.0, look=0.32):
        # look-ahead in the direction of travel, smoothed
        lx = max(-260.0, min(260.0, vx * look))
        ly = max(-160.0, min(160.0, vy * look * 0.6))
        k = 1.0 - math.exp(-dt * 2.5)
        self.look_x += (lx - self.look_x) * k
        self.look_y += (ly - self.look_y) * k
        gx, gy = self._clamp(tx + self.look_x, ty + self.look_y)
        # critically damped spring
        w = stiffness
        ax = w * w * (gx - self.x) - 2 * w * self.vx
        ay = w * w * (gy - self.y) - 2 * w * self.vy
        self.vx += ax * dt
        self.vy += ay * dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.x, self.y = self._clamp(self.x, self.y)

    def add_trauma(self, amount):
        self.trauma = min(1.0, self.trauma + amount)

    def update(self, dt):
        self.t += dt
        self.trauma = max(0.0, self.trauma - dt * 1.6)
        s = self.trauma ** 2 * 18.0 * self.shake_scale
        t = self.t * 31.0 + self.seed
        self.sx = s * (math.sin(t * 1.1) * 0.6 + math.sin(t * 2.7 + 1.3) * 0.4)
        self.sy = s * (math.sin(t * 1.7 + 4.1) * 0.6 + math.sin(t * 3.1 + 0.2) * 0.4)

    @property
    def ox(self):
        return int(round(self.x - self.w / 2 + self.sx))

    @property
    def oy(self):
        return int(round(self.y - self.h / 2 + self.sy))
