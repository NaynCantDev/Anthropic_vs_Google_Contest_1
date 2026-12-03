"""
AAA Visual Effects: Volumetric Stadium Spotlights, Weather Rain, Particle Engine,
Aerodynamic Ribbon Trails, Magnus Spin Streamers, Shockwaves, Camera Rig & Callouts.
"""

import math
import random
from dataclasses import dataclass
from typing import Dict, List, Tuple
import numpy as np
import pygame

from .config import SCREEN_H, SCREEN_W


@dataclass
class Particle:
    x: float
    y: float
    vx: float
    vy: float
    size: float
    color: Tuple[int, int, int]
    life: float
    max_life: float
    gravity_scale: float = 1.0
    drag: float = 1.2
    glow: bool = False


@dataclass
class Shockwave:
    x: float
    y: float
    radius: float
    max_radius: float
    color: Tuple[int, int, int]
    life: float
    max_life: float
    width: int = 3


@dataclass
class Callout:
    text: str
    x: float
    y: float
    color: Tuple[int, int, int]
    life: float
    max_life: float = 1.25
    scale: float = 1.0


class CameraRig:
    def __init__(self) -> None:
        self.shake_trauma = 0.0
        self.offset_x = 0.0
        self.offset_y = 0.0
        self.hitstop_timer = 0.0
        self.flash_alpha = 0.0
        self.flash_color = (255, 255, 255)
        self.time_Phase = 0.0

    def add_shake(self, trauma: float) -> None:
        self.shake_trauma = min(1.0, self.shake_trauma + trauma)

    def trigger_hitstop(self, duration: float = 0.032) -> None:
        self.hitstop_timer = max(self.hitstop_timer, duration)

    def trigger_flash(self, color: Tuple[int, int, int] = (255, 255, 255), alpha: float = 95.0) -> None:
        self.flash_color = color
        self.flash_alpha = max(self.flash_alpha, alpha)

    def update(self, raw_dt: float) -> bool:
        """Returns True if simulation is paused in hitstop impact freeze."""
        self.time_Phase += raw_dt
        if self.flash_alpha > 0.0:
            self.flash_alpha = max(0.0, self.flash_alpha - raw_dt * 380.0)

        if self.shake_trauma > 0.0:
            self.shake_trauma = max(0.0, self.shake_trauma - raw_dt * 2.4)
            mag = (self.shake_trauma ** 2) * 18.0
            self.offset_x = math.sin(self.time_Phase * 67.0) * mag + random.uniform(-0.35, 0.35) * mag
            self.offset_y = math.cos(self.time_Phase * 53.0) * mag + random.uniform(-0.35, 0.35) * mag
        else:
            self.offset_x = 0.0
            self.offset_y = 0.0

        if self.hitstop_timer > 0.0:
            self.hitstop_timer = max(0.0, self.hitstop_timer - raw_dt)
            return True
        return False


class FXManager:
    def __init__(self) -> None:
        self.particles: List[Particle] = []
        self.shockwaves: List[Shockwave] = []
        self.callouts: List[Callout] = []
        self.bg_cache: Dict[Tuple[Tuple[int, int, int], Tuple[int, int, int]], pygame.Surface] = {}
        self.vignette_surf = self._build_vignette((0, 190, 255), 105)
        self.rain_drops = [
            [random.uniform(0, SCREEN_W), random.uniform(0, SCREEN_H), random.uniform(520, 780), random.uniform(11, 22)]
            for _ in range(110)
        ]
        self.stars = [
            (random.randint(0, SCREEN_W), random.randint(0, int(SCREEN_H * 0.78)), random.uniform(0.4, 1.8), random.uniform(0, 6.28))
            for _ in range(85)
        ]
        self.clock_t = 0.0

    def _build_vignette(self, tint: Tuple[int, int, int], max_alpha: int) -> pygame.Surface:
        w, h = SCREEN_W // 4, SCREEN_H // 4
        xx, yy = np.meshgrid(np.linspace(-1, 1, w, dtype=np.float32), np.linspace(-1, 1, h, dtype=np.float32))
        r = np.clip((np.sqrt(xx * xx + yy * yy) - 0.55) / 0.85, 0.0, 1.0) ** 1.8
        arr = np.zeros((h, w, 4), dtype=np.uint8)
        arr[..., 0] = tint[0]
        arr[..., 1] = tint[1]
        arr[..., 2] = tint[2]
        arr[..., 3] = (r * max_alpha).astype(np.uint8)
        small = pygame.image.frombuffer(arr.tobytes(), (w, h), "RGBA").convert_alpha()
        return pygame.transform.smoothscale(small, (SCREEN_W, SCREEN_H))

    def get_background(self, top_col: Tuple[int, int, int], bot_col: Tuple[int, int, int]) -> pygame.Surface:
        key = (top_col, bot_col)
        if key in self.bg_cache:
            return self.bg_cache[key]
        t = np.linspace(0.0, 1.0, SCREEN_H, dtype=np.float32)[:, None, None]
        c0 = np.array(top_col, dtype=np.float32)[None, None, :]
        c1 = np.array(bot_col, dtype=np.float32)[None, None, :]
        grad = np.broadcast_to((c0 * (1.0 - t) + c1 * t).astype(np.uint8), (SCREEN_H, SCREEN_W, 3)).copy()

        # Subtle cyber-architectural blueprint grid
        grad[::48, :, :] = np.clip(grad[::48, :, :].astype(np.int16) + 7, 0, 255).astype(np.uint8)
        grad[:, ::48, :] = np.clip(grad[:, ::48, :].astype(np.int16) + 7, 0, 255).astype(np.uint8)
        surf = pygame.image.frombuffer(grad.tobytes(), (SCREEN_W, SCREEN_H), "RGB").convert()
        self.bg_cache[key] = surf
        return surf

    def clear(self) -> None:
        self.particles.clear()
        self.shockwaves.clear()
        self.callouts.clear()

    def emit_burst(
        self,
        x: float,
        y: float,
        color: Tuple[int, int, int],
        count: int = 16,
        speed_min: float = 60.0,
        speed_max: float = 320.0,
        normal: Tuple[float, float] = (0.0, -1.0),
        spread: float = math.pi * 0.85,
        size_range: Tuple[float, float] = (2.2, 5.2),
        life_range: Tuple[float, float] = (0.28, 0.68),
        gravity_scale: float = 0.85,
        glow: bool = True,
    ) -> None:
        if len(self.particles) > 480:
            del self.particles[: count]
        base_ang = math.atan2(normal[1], normal[0])
        for _ in range(count):
            ang = base_ang + random.uniform(-spread * 0.5, spread * 0.5)
            spd = random.uniform(speed_min, speed_max)
            life = random.uniform(*life_range)
            jitter_c = (
                min(255, max(0, color[0] + random.randint(-20, 25))),
                min(255, max(0, color[1] + random.randint(-20, 25))),
                min(255, max(0, color[2] + random.randint(-20, 25))),
            )
            self.particles.append(
                Particle(
                    x=x,
                    y=y,
                    vx=math.cos(ang) * spd,
                    vy=math.sin(ang) * spd,
                    size=random.uniform(*size_range),
                    color=jitter_c,
                    life=life,
                    max_life=life,
                    gravity_scale=gravity_scale,
                    glow=glow,
                )
            )

    def add_shockwave(
        self,
        x: float,
        y: float,
        max_radius: float = 78.0,
        color: Tuple[int, int, int] = (0, 228, 255),
        duration: float = 0.34,
        width: int = 3,
    ) -> None:
        self.shockwaves.append(Shockwave(x, y, 8.0, max_radius, color, duration, duration, width))

    def add_callout(
        self,
        text: str,
        x: float,
        y: float,
        color: Tuple[int, int, int] = (255, 215, 75),
        scale: float = 1.0,
    ) -> None:
        self.callouts.append(Callout(text=text, x=x, y=y, color=color, life=1.35, max_life=1.35, scale=scale))

    def emit_goal_fireworks(self, x: float, y: float) -> None:
        palette = [(255, 212, 64), (0, 232, 255), (255, 72, 152), (62, 255, 162)]
        for idx, col in enumerate(palette):
            ox = x + (idx - 1.5) * 65.0
            oy = y - 40.0 - (idx % 2) * 45.0
            self.add_shockwave(ox, oy, max_radius=135.0, color=col, duration=0.55, width=4)
            self.emit_burst(
                ox,
                oy,
                col,
                count=28,
                speed_min=110.0,
                speed_max=460.0,
                spread=math.pi * 2.0,
                size_range=(3.0, 6.5),
                life_range=(0.55, 1.25),
                gravity_scale=0.55,
                glow=True,
            )

    def update(self, dt: float, gravity_px: float, wind_px: float = 0.0, rain_active: bool = False) -> None:
        self.clock_t += dt

        # Update particles
        alive_p: List[Particle] = []
        for p in self.particles:
            p.life -= dt
            if p.life <= 0.0:
                continue
            p.vx += (wind_px * 0.25 - p.vx * p.drag) * dt
            p.vy += (gravity_px * p.gravity_scale - p.vy * p.drag * 0.5) * dt
            p.x += p.vx * dt
            p.y += p.vy * dt
            alive_p.append(p)
        self.particles = alive_p

        # Update shockwaves
        alive_s: List[Shockwave] = []
        for s in self.shockwaves:
            s.life -= dt
            if s.life <= 0.0:
                continue
            prog = 1.0 - (s.life / s.max_life)
            ease = 1.0 - (1.0 - prog) ** 3
            s.radius = 8.0 + (s.max_radius - 8.0) * ease
            alive_s.append(s)
        self.shockwaves = alive_s

        # Update callouts
        alive_c: List[Callout] = []
        for c in self.callouts:
            c.life -= dt
            if c.life <= 0.0:
                continue
            c.y -= 36.0 * dt
            alive_c.append(c)
        self.callouts = alive_c

        if rain_active:
            for d in self.rain_drops:
                d[0] += (wind_px * 0.65 - 65.0) * dt
                d[1] += d[2] * dt
                if d[1] > SCREEN_H:
                    d[1] = -20.0
                    d[0] = random.uniform(-120.0, SCREEN_W + 120.0)
                if d[0] < -140.0:
                    d[0] += SCREEN_W + 260.0
                elif d[0] > SCREEN_W + 140.0:
                    d[0] -= SCREEN_W + 260.0

    def draw_atmosphere(
        self,
        screen: pygame.Surface,
        top_col: Tuple[int, int, int],
        bot_col: Tuple[int, int, int],
        spotlights: bool = True,
        rain_active: bool = False,
        wind_px: float = 0.0,
    ) -> None:
        screen.blit(self.get_background(top_col, bot_col), (0, 0))

        # Twinkling distant stars / stadium bokeh lights
        for sx, sy, sz, ph in self.stars:
            tw = 0.55 + 0.45 * math.sin(self.clock_t * 2.3 + ph)
            b = int(95 * tw)
            pygame.draw.circle(screen, (b, min(255, int(b * 1.15)), min(255, int(b * 1.4))), (sx, sy), int(round(sz)))

        # Volumetric Stadium Light Cones (Premultiplied subtle RGB additive shafts!)
        if spotlights:
            if not hasattr(self, "_cone_surf"):
                self._cone_surf = pygame.Surface((SCREEN_W // 2, SCREEN_H // 2)).convert()
            self._cone_surf.fill((0, 0, 0))
            sway1 = math.sin(self.clock_t * 0.55) * 45.0
            sway2 = math.cos(self.clock_t * 0.45) * 45.0
            hw, hh = SCREEN_W // 2, SCREEN_H // 2
            cones = [
                ((80, -10), (170 + sway1, hh), (340 + sway1, hh), (6, 18, 30)),
                ((hw - 80, -10), (hw - 340 + sway2, hh), (hw - 170 + sway2, hh), (9, 14, 28)),
                ((hw // 2, -15), (hw // 2 - 110, hh), (hw // 2 + 110, hh), (16, 14, 9)),
            ]
            for p0, p1, p2, col in cones:
                pygame.draw.polygon(self._cone_surf, col, [p0, p1, p2])
            full_cones = pygame.transform.scale(self._cone_surf, (SCREEN_W, SCREEN_H))
            screen.blit(full_cones, (0, 0), special_flags=pygame.BLEND_RGB_ADD)

        if rain_active:
            dx = (wind_px * 0.65 - 65.0) * 0.022
            for rx, ry, rspd, rlen in self.rain_drops:
                dy = rspd * 0.022
                pygame.draw.aaline(screen, (95, 145, 200), (rx, ry), (rx + dx, ry + dy))

    def draw_ribbon_trail(
        self,
        screen: pygame.Surface,
        trail_points: List[Tuple[float, float, float]],
        base_color: Tuple[int, int, int],
        radius: float,
    ) -> None:
        """Draws a smooth tapered premultiplied-RGB wake ribbon inside a tight bounding box."""
        n = len(trail_points)
        if n < 3:
            return
        xs = [p[0] for p in trail_points]
        ys = [p[1] for p in trail_points]
        pad = int(radius) + 8
        min_x = max(0, int(min(xs)) - pad)
        min_y = max(0, int(min(ys)) - pad)
        max_x = min(SCREEN_W, int(max(xs)) + pad)
        max_y = min(SCREEN_H, int(max(ys)) + pad)
        bw, bh = max_x - min_x, max_y - min_y
        if bw < 4 or bh < 4:
            return

        layer = pygame.Surface((bw, bh)).convert()
        layer.fill((0, 0, 0))
        drawn = False
        for i in range(1, n):
            x0, y0, spd0 = trail_points[i - 1]
            x1, y1, spd1 = trail_points[i]
            seg_len = math.hypot(x1 - x0, y1 - y0)
            if seg_len < 0.5 or seg_len > 180.0:
                continue
            frac = i / n
            intensity = 0.52 * (frac ** 1.7) * min(1.0, spd1 / 280.0)
            if intensity <= 0.02:
                continue
            width = max(1, int(radius * 0.68 * frac * min(1.25, spd1 / 520.0 + 0.25)))
            mach = min(1.0, max(0.0, (spd1 - 950.0) / 850.0))
            r = int((base_color[0] * (1.0 - mach) + 255 * mach) * intensity)
            g = int((base_color[1] * (1.0 - mach) + 235 * mach) * intensity)
            b = int((base_color[2] * (1.0 - mach) + 180 * mach) * intensity)
            pygame.draw.line(layer, (min(255, r), min(255, g), min(255, b)), (x0 - min_x, y0 - min_y), (x1 - min_x, y1 - min_y), width)
            drawn = True
        if drawn:
            screen.blit(layer, (min_x, min_y), special_flags=pygame.BLEND_RGB_ADD)

    def draw_fx(
        self,
        screen: pygame.Surface,
        font_callout: pygame.font.Font,
        cam: CameraRig,
        bullet_time_ratio: float = 0.0,
    ) -> None:
        ox, oy = cam.offset_x, cam.offset_y

        for sw in self.shockwaves:
            ratio = max(0.0, sw.life / sw.max_life)
            if sw.radius > 2 and ratio > 0.03:
                col = (
                    int(sw.color[0] * ratio),
                    int(sw.color[1] * ratio),
                    int(sw.color[2] * ratio),
                )
                sz = int(sw.radius * 2 + sw.width * 2 + 4)
                s_surf = pygame.Surface((sz, sz)).convert()
                s_surf.fill((0, 0, 0))
                pygame.draw.circle(s_surf, col, (sz // 2, sz // 2), int(sw.radius), max(1, sw.width))
                screen.blit(s_surf, (int(sw.x + ox) - sz // 2, int(sw.y + oy) - sz // 2), special_flags=pygame.BLEND_RGB_ADD)

        for p in self.particles:
            ratio = max(0.0, p.life / p.max_life)
            rad = max(1, int(p.size * (0.35 + 0.65 * ratio)))
            px, py = int(p.x + ox), int(p.y + oy)
            if 0 <= px < SCREEN_W and 0 <= py < SCREEN_H:
                col = (
                    min(255, int(p.color[0] * ratio)),
                    min(255, int(p.color[1] * ratio)),
                    min(255, int(p.color[2] * ratio)),
                )
                pygame.draw.circle(screen, col, (px, py), rad)

        # Bullet-Time Vignette
        if bullet_time_ratio > 0.02:
            self.vignette_surf.set_alpha(int(255 * min(1.0, bullet_time_ratio)))
            screen.blit(self.vignette_surf, (0, 0))

        # Impact Flash (Premultiplied RGB additive)
        if cam.flash_alpha > 1.0:
            k = min(0.65, cam.flash_alpha / 255.0)
            flash = pygame.Surface((SCREEN_W, SCREEN_H)).convert()
            flash.fill((int(cam.flash_color[0] * k), int(cam.flash_color[1] * k), int(cam.flash_color[2] * k)))
            screen.blit(flash, (0, 0), special_flags=pygame.BLEND_RGB_ADD)

        # Floating Score / Physics Callouts
        for c in self.callouts:
            prog = 1.0 - (c.life / c.max_life)
            alpha = int(255 * min(1.0, c.life * 2.6))
            txt_s = font_callout.render(c.text, True, c.color)
            shadow_s = font_callout.render(c.text, True, (6, 10, 18))
            pop = 1.0 + 0.22 * math.sin(min(1.0, prog * 4.5) * math.pi)
            scale = c.scale * pop
            if abs(scale - 1.0) > 0.04:
                ns = (max(1, int(txt_s.get_width() * scale)), max(1, int(txt_s.get_height() * scale)))
                txt_s = pygame.transform.smoothscale(txt_s, ns)
                shadow_s = pygame.transform.smoothscale(shadow_s, ns)
            txt_s.set_alpha(alpha)
            shadow_s.set_alpha(alpha)
            rect = txt_s.get_rect(center=(int(c.x + ox), int(c.y + oy)))
            screen.blit(shadow_s, (rect.x + 2, rect.y + 2))
            screen.blit(txt_s, rect)
