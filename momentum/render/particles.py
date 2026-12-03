"""Particle system: dust, sparks, droplets, shards, confetti, rings, floating text."""
from __future__ import annotations

import math
import random

import pygame

from .assets import glow

_soft_cache = {}


def soft_dot(radius, color, alpha):
    r = max(1, int(radius))
    a = int(alpha * 8) / 8.0
    key = (r, color, a)
    s = _soft_cache.get(key)
    if s is None:
        s = pygame.Surface((r * 2 + 2, r * 2 + 2), pygame.SRCALPHA)
        steps = 4
        for i in range(steps):
            rr = r * (1 - i / steps * 0.6)
            aa = int(255 * a * (0.25 + 0.75 * (i + 1) / steps) / steps * 1.6)
            pygame.draw.circle(s, (*color, min(255, aa)), (r + 1, r + 1), max(1, int(rr)))
        if len(_soft_cache) > 1500:
            _soft_cache.clear()
        _soft_cache[key] = s
    return s


class Particle:
    __slots__ = ("x", "y", "vx", "vy", "life", "max_life", "size", "size_end", "color", "g",
                 "drag", "kind", "rot", "vrot", "text", "font", "add", "flutter")

    def __init__(self, x, y, vx, vy, life, size, color, kind="dot", g=0.0, drag=0.0,
                 size_end=0.0, add=False):
        self.x, self.y, self.vx, self.vy = x, y, vx, vy
        self.life = self.max_life = life
        self.size, self.size_end = size, size_end
        self.color = color
        self.kind = kind
        self.g, self.drag = g, drag
        self.rot = random.random() * math.tau
        self.vrot = random.uniform(-10, 10)
        self.text = None
        self.font = None
        self.add = add
        self.flutter = random.random() * math.tau


class Particles:
    def __init__(self, cap=1400):
        self.items: list[Particle] = []
        self.cap = cap
        self.fonts = None

    def add(self, p):
        if len(self.items) < self.cap:
            self.items.append(p)
        return p

    def clear(self):
        self.items.clear()

    # ---------------------------------------------------------- emitters
    def dust(self, x, y, nx, ny, color, amount=1.0):
        n = int(4 + amount * 10)
        tx, ty = -ny, nx
        for _ in range(n):
            s = random.uniform(30, 160) * (0.4 + amount)
            side = random.uniform(-1, 1)
            vx = nx * s * 0.5 + tx * side * s
            vy = ny * s * 0.5 + ty * side * s
            self.add(Particle(x, y, vx, vy, random.uniform(0.35, 0.8), random.uniform(3, 7) *
                              (0.6 + amount * 0.6), color, "soft", g=-30, drag=3.0,
                              size_end=random.uniform(8, 14)))

    def sparks(self, x, y, nx, ny, color=(255, 210, 140), amount=1.0):
        n = int(5 + amount * 14)
        for _ in range(n):
            a = math.atan2(ny, nx) + random.uniform(-1.2, 1.2)
            s = random.uniform(200, 700) * (0.5 + amount * 0.6)
            self.add(Particle(x, y, math.cos(a) * s, math.sin(a) * s, random.uniform(0.2, 0.5),
                              2, color, "spark", g=900, drag=1.5, add=True))

    def splash(self, x, y, speed, color=(170, 220, 255)):
        n = int(min(46, 8 + speed / 30))
        for _ in range(n):
            a = -math.pi / 2 + random.uniform(-0.9, 0.9)
            s = random.uniform(0.25, 1.0) * min(900, 150 + speed * 0.7)
            self.add(Particle(x + random.uniform(-14, 14), y, math.cos(a) * s, math.sin(a) * s,
                              random.uniform(0.5, 1.1), random.uniform(2, 4.5), color, "drop",
                              g=1300, drag=0.4))
        for _ in range(6):
            self.add(Particle(x + random.uniform(-20, 20), y, random.uniform(-60, 60),
                              random.uniform(-40, 0), 0.6, 6, (230, 245, 255), "soft", g=0,
                              drag=2, size_end=16))

    def bubbles(self, x, y, n=1):
        for _ in range(n):
            self.add(Particle(x + random.uniform(-10, 10), y + random.uniform(-10, 10),
                              random.uniform(-20, 20), random.uniform(-90, -40),
                              random.uniform(0.6, 1.4), random.uniform(1.5, 3.5),
                              (200, 235, 255), "bubble", g=-120, drag=1.5))

    def shards(self, x, y, vx, vy, color=(190, 235, 255), n=26, size=(4, 11)):
        for _ in range(n):
            a = random.uniform(0, math.tau)
            s = random.uniform(60, 420)
            p = self.add(Particle(x + random.uniform(-6, 6), y + random.uniform(-30, 30),
                                  vx * 0.35 + math.cos(a) * s, vy * 0.35 + math.sin(a) * s - 120,
                                  random.uniform(0.7, 1.4), random.uniform(*size), color, "shard",
                                  g=1200, drag=0.3))
            p.vrot = random.uniform(-14, 14)

    def ring(self, x, y, color, r0=8, r1=60, life=0.35, width=3):
        p = self.add(Particle(x, y, 0, 0, life, r0, color, "ring", size_end=r1))
        p.flutter = width

    def confetti(self, x, y, n=90, spread=1.0):
        cols = [(255, 196, 64), (64, 220, 255), (255, 80, 140), (140, 255, 120), (255, 255, 255),
                (190, 120, 255)]
        for _ in range(n):
            a = -math.pi / 2 + random.uniform(-1.1, 1.1) * spread
            s = random.uniform(250, 850)
            self.add(Particle(x, y, math.cos(a) * s, math.sin(a) * s, random.uniform(1.6, 3.0),
                              random.uniform(4, 8), random.choice(cols), "confetti", g=520,
                              drag=1.9))

    def sparkle(self, x, y, color, n=14, speed=220):
        for _ in range(n):
            a = random.uniform(0, math.tau)
            s = random.uniform(0.3, 1) * speed
            self.add(Particle(x, y, math.cos(a) * s, math.sin(a) * s, random.uniform(0.4, 0.9),
                              random.uniform(5, 10), color, "glow", g=0, drag=3.2, add=True))

    def burst(self, x, y, color, n=40, speed=520):
        for _ in range(n):
            a = random.uniform(0, math.tau)
            s = random.uniform(0.2, 1) * speed
            self.add(Particle(x, y, math.cos(a) * s, math.sin(a) * s, random.uniform(0.5, 1.2),
                              random.uniform(3, 7), color, "dot", g=600, drag=1.2))
        self.sparkle(x, y, color, n=18, speed=speed * 0.6)
        self.ring(x, y, color, 10, 120, 0.5, 4)

    def text(self, x, y, text, color, size=28, life=1.1, vy=-70):
        p = self.add(Particle(x, y, 0, vy, life, size, color, "text", drag=1.2))
        p.text = text

    def streak(self, x, y, vx, vy, color, life=0.35, size=2):
        self.add(Particle(x, y, vx, vy, life, size, color, "streak", add=True))

    # ---------------------------------------------------------- update/draw
    def update(self, dt):
        alive = []
        for p in self.items:
            p.life -= dt
            if p.life <= 0:
                continue
            if p.drag:
                k = math.exp(-p.drag * dt)
                p.vx *= k
                p.vy *= k
            p.vy += p.g * dt
            if p.kind == "confetti":
                p.flutter += dt * 7
                p.vx += math.sin(p.flutter) * 260 * dt
            p.x += p.vx * dt
            p.y += p.vy * dt
            p.rot += p.vrot * dt
            alive.append(p)
        self.items = alive

    def draw(self, target, ox, oy, fonts=None, layer=None):
        tw, th = target.get_size()
        draw_circle = pygame.draw.circle
        for p in self.items:
            x = p.x - ox
            y = p.y - oy
            if x < -60 or y < -60 or x > tw + 60 or y > th + 60:
                continue
            f = p.life / p.max_life
            k = p.kind
            if k == "soft":
                size = p.size_end + (p.size - p.size_end) * f
                s = soft_dot(size, p.color, f * 0.9)
                target.blit(s, (x - s.get_width() / 2, y - s.get_height() / 2))
            elif k == "dot" or k == "drop":
                r = max(1, p.size * (0.4 + 0.6 * f))
                draw_circle(target, p.color, (int(x), int(y)), int(r))
            elif k == "bubble":
                draw_circle(target, p.color, (int(x), int(y)), max(1, int(p.size)), 1)
            elif k == "spark":
                L = 0.025
                c = p.color
                pygame.draw.line(target, c, (x, y), (x - p.vx * L, y - p.vy * L), 2)
                g = glow(5, c, f)
                target.blit(g, (x - 5, y - 5), special_flags=pygame.BLEND_ADD)
            elif k == "glow":
                r = max(2, int(p.size * (0.5 + 0.5 * f)))
                g = glow(r, p.color, f)
                target.blit(g, (x - r, y - r), special_flags=pygame.BLEND_ADD)
            elif k == "streak":
                c = tuple(int(v * f) for v in p.color)
                pygame.draw.line(target, c, (x, y), (x - p.vx * 0.04, y - p.vy * 0.04), p.size)
            elif k == "shard":
                s = p.size * (0.5 + 0.5 * f)
                c, sn = math.cos(p.rot), math.sin(p.rot)
                pts = [(x + c * s, y + sn * s), (x - sn * s * 0.5, y + c * s * 0.5),
                       (x - c * s * 0.7, y - sn * s * 0.7)]
                pygame.draw.polygon(target, p.color, pts)
                pygame.draw.aalines(target, (255, 255, 255), True, pts)
            elif k == "confetti":
                s = p.size
                c, sn = math.cos(p.rot), abs(math.sin(p.flutter))
                hw, hh = s * 0.5, s * 0.25 * (0.3 + sn)
                pts = [(x + c * hw - sn * hh, y + sn * hw + c * hh),
                       (x - c * hw - sn * hh, y - sn * hw + c * hh),
                       (x - c * hw + sn * hh, y - sn * hw - c * hh),
                       (x + c * hw + sn * hh, y + sn * hw - c * hh)]
                pygame.draw.polygon(target, p.color, pts)
            elif k == "ring":
                r = p.size_end + (p.size - p.size_end) * f
                w = max(1, int(p.flutter * f))
                c = tuple(int(v * (0.3 + 0.7 * f)) for v in p.color)
                if r > w:
                    draw_circle(target, c, (int(x), int(y)), int(r), w)
            elif k == "text" and fonts is not None:
                surf = fonts.render(p.text, int(p.size), p.color, bold=True)
                a = int(255 * min(1.0, f * 2.5))
                if a < 255:
                    surf = surf.copy()
                    surf.set_alpha(a)
                target.blit(surf, (x - surf.get_width() / 2, y - surf.get_height() / 2))
