"""
Interactive World & Reactive Props:
- Architectural & Moving Pistons/Walls + Reactive Turf Grass Blades
- Verlet Cloth Goal Nets & Hanging Chains (EA Sports Net Simulation)
- Shallow-Water Coupled Wave Pool (Archimedes Buoyancy + Ripples)
- Tempered Shatterable Glass Panes & Rigid Polygon Shards
- Wind Tunnels, Orbital Gravity Wells, Bumpers, Boost Pads, Portals & Orbs
"""

import math
import random
from dataclasses import dataclass, field
from typing import List, Optional, Tuple
import numpy as np
import pygame

from .config import COL_ACCENT, COL_DANGER, COL_EMERALD, COL_GOLD, PIXELS_PER_METER


@dataclass
class WallSegment:
    x1: float
    y1: float
    x2: float
    y2: float
    thickness: float = 14.0
    material: str = "turf"  # turf, metal, wood, rubber, hazard, post
    move_amp_x: float = 0.0
    move_amp_y: float = 0.0
    move_freq: float = 0.0
    move_phase: float = 0.0

    # Runtime state
    base_pts: Tuple[float, float, float, float] = field(init=False)
    vx: float = 0.0
    vy: float = 0.0
    grass_angles: List[float] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.base_pts = (self.x1, self.y1, self.x2, self.y2)
        if self.material == "turf":
            length = math.hypot(self.x2 - self.x1, self.y2 - self.y1)
            n_blades = max(0, int(length // 9))
            self.grass_angles = [0.0] * n_blades

    def update(self, t: float, dt: float, ball_x: float, ball_y: float, ball_vx: float, ball_r: float) -> None:
        if self.move_freq > 0.0 and (self.move_amp_x != 0.0 or self.move_amp_y != 0.0):
            ox, oy, ox2, oy2 = self.base_pts
            ang = t * self.move_freq * 2.0 * math.pi + self.move_phase
            dx = math.sin(ang) * self.move_amp_x
            dy = math.sin(ang) * self.move_amp_y
            w = self.move_freq * 2.0 * math.pi
            self.vx = math.cos(ang) * self.move_amp_x * w
            self.vy = math.cos(ang) * self.move_amp_y * w
            self.x1, self.y1 = ox + dx, oy + dy
            self.x2, self.y2 = ox2 + dx, oy2 + dy

        # Reactive stadium grass bending
        if self.grass_angles:
            n = len(self.grass_angles)
            for i in range(n):
                u = (i + 0.5) / n
                gx = self.x1 + (self.x2 - self.x1) * u
                gy = self.y1 + (self.y2 - self.y1) * u - self.thickness * 0.5
                dist = math.hypot(ball_x - gx, ball_y - gy)
                if dist < ball_r + 22.0:
                    push = np.clip(ball_vx / 260.0, -1.1, 1.1)
                    if abs(push) < 0.25:
                        push = 0.75 if gx > ball_x else -0.75
                    self.grass_angles[i] += (push - self.grass_angles[i]) * min(1.0, dt * 22.0)
                else:
                    self.grass_angles[i] += (math.sin(t * 2.6 + i * 0.35) * 0.08 - self.grass_angles[i]) * min(1.0, dt * 6.5)

    def draw(self, screen: pygame.Surface, ox: float = 0.0, oy: float = 0.0) -> None:
        p1 = (self.x1 + ox, self.y1 + oy)
        p2 = (self.x2 + ox, self.y2 + oy)
        colors = {
            "turf": ((24, 58, 46), (46, 228, 138)),
            "metal": ((38, 48, 68), (110, 195, 255)),
            "post": ((215, 225, 240), (255, 255, 255)),
            "wood": ((78, 48, 28), (225, 152, 78)),
            "rubber": ((52, 28, 68), (225, 88, 255)),
            "hazard": ((88, 18, 28), (255, 58, 78)),
        }
        body_c, rim_c = colors.get(self.material, colors["metal"])
        rad = max(3, int(self.thickness * 0.5))

        pygame.draw.line(screen, body_c, p1, p2, int(self.thickness))
        pygame.draw.circle(screen, body_c, (int(p1[0]), int(p1[1])), rad)
        pygame.draw.circle(screen, body_c, (int(p2[0]), int(p2[1])), rad)

        # Top highlight trim
        dx = p2[0] - p1[0]
        dy = p2[1] - p1[1]
        ln = max(1.0, math.hypot(dx, dy))
        nx, ny = -dy / ln, dx / ln
        if ny > 0:
            nx, ny = -nx, -ny
        off = self.thickness * 0.38
        pygame.draw.aaline(
            screen,
            rim_c,
            (p1[0] + nx * off, p1[1] + ny * off),
            (p2[0] + nx * off, p2[1] + ny * off),
        )

        if self.grass_angles:
            n = len(self.grass_angles)
            for i, ang in enumerate(self.grass_angles):
                u = (i + 0.5) / n
                bx = p1[0] + dx * u + nx * (self.thickness * 0.48)
                by = p1[1] + dy * u + ny * (self.thickness * 0.48)
                tip_x = bx + math.sin(ang) * 9.0
                tip_y = by - math.cos(ang) * 9.0
                col_g = (42, 215, 128) if i % 2 == 0 else (65, 238, 148)
                pygame.draw.aaline(screen, col_g, (bx, by), (tip_x, tip_y))


class VerletClothNet:
    """Real-time 2D Verlet cloth mesh for EA-style Goal Nets & Hanging Curtains."""

    def __init__(
        self,
        x: float,
        y: float,
        width: float,
        height: float,
        cols: int = 11,
        rows: int = 14,
        pin_mode: str = "goal_right",  # goal_right, goal_left, curtain
        color: Tuple[int, int, int] = (215, 235, 255),
    ) -> None:
        self.x = x
        self.y = y
        self.width = width
        self.height = height
        self.cols = cols
        self.rows = rows
        self.pin_mode = pin_mode
        self.color = color
        self.swish_cooldown = 0.0

        xs = np.linspace(x, x + width, cols, dtype=np.float32)
        ys = np.linspace(y, y + height, rows, dtype=np.float32)
        gx, gy = np.meshgrid(xs, ys)
        self.pos = np.stack([gx, gy], axis=-1)  # (rows, cols, 2)
        self.prev = self.pos.copy()
        self.anchor = self.pos.copy()
        self.pinned = np.zeros((rows, cols), dtype=bool)

        if pin_mode == "curtain":
            self.pinned[0, :] = True
        elif pin_mode == "goal_right":
            # Mouth opens to the LEFT; top roof, back stanchion, and bottom peg pinned
            self.pinned[0, :] = True
            self.pinned[:, -1] = True
            self.pinned[-1, -1] = True
            self.pinned[-1, 0] = True
        elif pin_mode == "goal_left":
            # Mouth opens to the RIGHT
            self.pinned[0, :] = True
            self.pinned[:, 0] = True
            self.pinned[-1, 0] = True
            self.pinned[-1, -1] = True

        self.dx_rest = width / max(1, cols - 1)
        self.dy_rest = height / max(1, rows - 1)

    def reset(self) -> None:
        self.pos[:] = self.anchor
        self.prev[:] = self.anchor
        self.swish_cooldown = 0.0

    def step(
        self,
        dt: float,
        gravity_px: float,
        wind_px: float,
        balls: list,
        audio=None,
        screen_w: float = 1366.0,
    ) -> None:
        if self.swish_cooldown > 0.0:
            self.swish_cooldown = max(0.0, self.swish_cooldown - dt)

        vel = (self.pos - self.prev) * 0.968
        self.prev[:] = self.pos
        acc = np.array([wind_px * 0.16, gravity_px * 0.32], dtype=np.float32)
        self.pos += vel + acc * (dt * dt)

        # Ball <-> Cloth two-way soft coupling
        hit_max_speed = 0.0
        for b in balls:
            diff = self.pos - np.array([b.x, b.y], dtype=np.float32)
            dist = np.linalg.norm(diff, axis=-1)
            min_d = b.radius * 0.92
            mask = (dist < min_d) & (~self.pinned)
            if np.any(mask):
                safe_d = np.maximum(dist[mask], 1e-4)[:, None]
                n_dir = diff[mask] / safe_d
                overlap = (min_d - dist[mask])[:, None]
                # Push cloth nodes outward
                self.pos[mask] += n_dir * overlap * 0.78
                # Apply gentle net catching drag back onto the ball
                mean_push = (n_dir * overlap).sum(axis=0)
                drag_k = min(0.18, 0.045 / max(0.15, b.mass))
                b.vx -= float(mean_push[0]) * drag_k * 16.0
                b.vy -= float(mean_push[1]) * drag_k * 16.0
                b.vx *= 0.985
                b.vy *= 0.985
                spd = math.hypot(b.vx, b.vy)
                hit_max_speed = max(hit_max_speed, spd)

        if hit_max_speed > 140.0 and self.swish_cooldown <= 0.0 and audio is not None:
            audio.play("net_swish", min(1.0, hit_max_speed / 950.0), self.x / screen_w)
            self.swish_cooldown = 0.28

        # Iterative distance constraint relaxation (vectorized along rows & cols!)
        for _ in range(4):
            self.pos[self.pinned] = self.anchor[self.pinned]

            # Horizontal springs
            delta_h = self.pos[:, 1:, :] - self.pos[:, :-1, :]
            dist_h = np.maximum(np.linalg.norm(delta_h, axis=-1, keepdims=True), 1e-4)
            corr_h = delta_h * ((dist_h - self.dx_rest) / dist_h) * 0.5
            w_l = (~self.pinned[:, :-1])[..., None].astype(np.float32)
            w_r = (~self.pinned[:, 1:])[..., None].astype(np.float32)
            self.pos[:, :-1, :] += corr_h * w_l
            self.pos[:, 1:, :] -= corr_h * w_r

            # Vertical springs
            delta_v = self.pos[1:, :, :] - self.pos[:-1, :, :]
            dist_v = np.maximum(np.linalg.norm(delta_v, axis=-1, keepdims=True), 1e-4)
            corr_v = delta_v * ((dist_v - self.dy_rest) / dist_v) * 0.5
            w_t = (~self.pinned[:-1, :])[..., None].astype(np.float32)
            w_b = (~self.pinned[1:, :])[..., None].astype(np.float32)
            self.pos[:-1, :, :] += corr_v * w_t
            self.pos[1:, :, :] -= corr_v * w_b

        self.pos[self.pinned] = self.anchor[self.pinned]

    def draw(self, screen: pygame.Surface, ox: float = 0.0, oy: float = 0.0) -> None:
        pts = self.pos + np.array([ox, oy], dtype=np.float32)
        # Draw horizontal & vertical mesh strands; highlight stretched strands in cyan/gold
        for r in range(self.rows):
            row_pts = [(float(pts[r, c, 0]), float(pts[r, c, 1])) for c in range(self.cols)]
            pygame.draw.aalines(screen, self.color, False, row_pts)

        for c in range(self.cols):
            for r in range(self.rows - 1):
                p0 = pts[r, c]
                p1 = pts[r + 1, c]
                stretch = float(np.linalg.norm(p1 - p0)) / max(1.0, self.dy_rest)
                if stretch > 1.22:
                    t_k = min(1.0, (stretch - 1.22) * 1.4)
                    col = (
                        int(self.color[0] * (1 - t_k) + 0 * t_k),
                        int(self.color[1] * (1 - t_k) + 235 * t_k),
                        255,
                    )
                else:
                    col = self.color
                pygame.draw.aaline(screen, col, (float(p0[0]), float(p0[1])), (float(p1[0]), float(p1[1])))


class WaterPool:
    """Coupled 1D shallow-water spring surface + Archimedes buoyancy & splash ripples."""

    def __init__(self, x: float, y: float, width: float, height: float, cols: int = 68) -> None:
        self.x = x
        self.y = y
        self.width = width
        self.height = height
        self.cols = cols
        self.h = np.zeros(cols, dtype=np.float32)
        self.v = np.zeros(cols, dtype=np.float32)
        self.submerged_prev: set = set()
        self.phase = 0.0

    def splash(self, world_x: float, impulse: float) -> None:
        idx = int(((world_x - self.x) / self.width) * (self.cols - 1))
        if 0 <= idx < self.cols:
            for off in range(-3, 4):
                j = idx + off
                if 0 <= j < self.cols:
                    falloff = math.exp(-(off * off) * 0.35)
                    self.v[j] += impulse * falloff

    def update(self, dt: float, balls: list, gravity_m: float, fx=None, audio=None, screen_w: float = 1366.0) -> None:
        self.phase += dt
        # Hooke's law toward rest surface + damping
        stiffness = 145.0
        damping = 2.6
        self.v += (-stiffness * self.h - damping * self.v) * dt
        self.h += self.v * dt

        # Neighbor wave propagation
        for _ in range(3):
            left_d = np.zeros_like(self.h)
            right_d = np.zeros_like(self.h)
            left_d[1:] = self.h[:-1] - self.h[1:]
            right_d[:-1] = self.h[1:] - self.h[:-1]
            self.v += (left_d + right_d) * 195.0 * dt
            self.h += (left_d + right_d) * 0.06

        # Buoyancy & Hydrodynamic Drag on balls
        water_density_equiv = 1.65  # Tuned so football/beach float vividly while 7.26kg bowling sinks!
        for b in balls:
            if self.x - b.radius < b.x < self.x + self.width + b.radius:
                idx = int(np.clip(((b.x - self.x) / self.width) * (self.cols - 1), 0, self.cols - 1))
                surf_y = self.y + float(self.h[idx])
                depth = (b.y + b.radius) - surf_y
                bid = id(b)
                if depth > 0.0 and b.y - b.radius < self.y + self.height:
                    sub_frac = float(np.clip(depth / (2.0 * b.radius), 0.0, 1.0))
                    # Entry splash!
                    if bid not in self.submerged_prev and abs(b.vy) > 95.0:
                        self.splash(b.x, np.clip(b.vy * 0.52, -360.0, 360.0))
                        if fx is not None:
                            fx.emit_burst(
                                b.x,
                                surf_y,
                                (110, 220, 255),
                                count=18,
                                speed_min=80.0,
                                speed_max=min(420.0, abs(b.vy) * 0.85 + 90.0),
                                normal=(0.0, -1.0),
                                spread=math.pi * 0.72,
                            )
                        if audio is not None:
                            audio.play("splash", min(1.0, abs(b.vy) / 700.0), b.x / screen_w)
                    self.submerged_prev.add(bid)

                    # Continuous gentle surface wake
                    if sub_frac < 0.85:
                        self.v[idx] += float(np.clip(b.vy * 0.06, -18.0, 18.0))

                    # Archimedes upward buoyant acceleration
                    vol_norm = ((b.radius / 25.0) ** 3) * 0.55
                    displaced_mass = water_density_equiv * vol_norm * sub_frac
                    buoy_acc_px = (displaced_mass / b.mass) * gravity_m * PIXELS_PER_METER
                    b.vy -= buoy_acc_px * dt

                    # Water viscous drag & spin damping
                    drag_f = 1.0 - min(0.92, 2.8 * sub_frac * dt)
                    b.vx *= drag_f
                    b.vy *= (1.0 - min(0.92, 3.6 * sub_frac * dt))
                    b.omega_z *= (1.0 - min(0.9, 2.5 * sub_frac * dt))
                else:
                    if bid in self.submerged_prev:
                        self.submerged_prev.discard(bid)
                        if abs(b.vy) > 85.0:
                            self.splash(b.x, -abs(b.vy) * 0.35)

    def draw(self, screen: pygame.Surface, ox: float = 0.0, oy: float = 0.0) -> None:
        layer = pygame.Surface((int(self.width) + 4, int(self.height) + 80), pygame.SRCALPHA)
        y_off = 40.0
        xs = np.linspace(0.0, self.width, self.cols)
        top_pts = [(float(xs[i]), float(y_off + self.h[i])) for i in range(self.cols)]
        poly = top_pts + [(self.width, y_off + self.height), (0.0, y_off + self.height)]
        pygame.draw.polygon(layer, (14, 135, 215, 118), poly)

        # Subsurface deeper blue band
        deep_pts = [(px, py + 18.0) for px, py in top_pts] + [(self.width, y_off + self.height), (0.0, y_off + self.height)]
        pygame.draw.polygon(layer, (8, 72, 155, 110), deep_pts)

        # Glowing foam wave crest
        pygame.draw.lines(layer, (165, 242, 255, 235), False, top_pts, 3)
        screen.blit(layer, (int(self.x + ox), int(self.y - y_off + oy)))


@dataclass
class GlassShard:
    x: float
    y: float
    vx: float
    vy: float
    ang: float
    vang: float
    pts: List[Tuple[float, float]]
    life: float = 2.2


class TemperedGlass:
    def __init__(self, x1: float, y1: float, x2: float, y2: float, thickness: float = 10.0, break_impulse: float = 1.65) -> None:
        self.x1 = x1
        self.y1 = y1
        self.x2 = x2
        self.y2 = y2
        self.thickness = thickness
        self.break_impulse = break_impulse
        self.broken = False
        self.shards: List[GlassShard] = []

    def reset(self) -> None:
        self.broken = False
        self.shards.clear()

    def shatter(self, hit_x: float, hit_y: float, imp_vx: float, imp_vy: float) -> None:
        if self.broken:
            return
        self.broken = True
        n_shards = 15
        for i in range(n_shards):
            u = (i + 0.5) / n_shards
            sx = self.x1 + (self.x2 - self.x1) * u + random.uniform(-4, 4)
            sy = self.y1 + (self.y2 - self.y1) * u + random.uniform(-4, 4)
            n_v = random.randint(3, 5)
            local = []
            for k in range(n_v):
                a = (k / n_v) * math.pi * 2.0 + random.uniform(-0.3, 0.3)
                r = random.uniform(5.0, 12.0)
                local.append((math.cos(a) * r, math.sin(a) * r))
            dist_factor = 1.0 / (1.0 + math.hypot(sx - hit_x, sy - hit_y) * 0.015)
            self.shards.append(
                GlassShard(
                    x=sx,
                    y=sy,
                    vx=imp_vx * 0.42 * dist_factor + random.uniform(-160, 160),
                    vy=imp_vy * 0.42 * dist_factor + random.uniform(-220, 90),
                    ang=random.uniform(0, 6.28),
                    vang=random.uniform(-14.0, 14.0),
                    pts=local,
                )
            )

    def update(self, dt: float, gravity_px: float, floor_y: float = 740.0) -> None:
        alive = []
        for s in self.shards:
            s.life -= dt
            if s.life <= 0.0:
                continue
            s.vy += gravity_px * dt
            s.x += s.vx * dt
            s.y += s.vy * dt
            s.ang += s.vang * dt
            if s.y > floor_y:
                s.y = floor_y
                s.vy = -abs(s.vy) * 0.45
                s.vx *= 0.78
            alive.append(s)
        self.shards = alive

    def draw(self, screen: pygame.Surface, ox: float = 0.0, oy: float = 0.0) -> None:
        if not self.broken:
            p1 = (self.x1 + ox, self.y1 + oy)
            p2 = (self.x2 + ox, self.y2 + oy)
            pygame.draw.line(screen, (115, 232, 255), p1, p2, int(self.thickness))
            pygame.draw.line(screen, (225, 252, 255), p1, p2, max(2, int(self.thickness * 0.35)))
        else:
            layer = pygame.Surface(screen.get_size(), pygame.SRCALPHA)
            for s in self.shards:
                ca, sa = math.cos(s.ang), math.sin(s.ang)
                world_pts = [
                    (s.x + ox + px * ca - py * sa, s.y + oy + px * sa + py * ca)
                    for px, py in s.pts
                ]
                alpha = int(215 * min(1.0, s.life))
                pygame.draw.polygon(layer, (150, 240, 255, alpha), world_pts)
                pygame.draw.aalines(layer, (245, 255, 255, alpha), True, world_pts)
            screen.blit(layer, (0, 0))


@dataclass
class WindZone:
    rect: pygame.Rect
    wind_vx: float  # px/s equivalent airflow
    wind_vy: float
    phase: float = 0.0

    def update(self, dt: float) -> None:
        self.phase += dt

    def draw(self, screen: pygame.Surface, ox: float = 0.0, oy: float = 0.0) -> None:
        r = self.rect.move(int(ox), int(oy))
        layer = pygame.Surface((r.width, r.height), pygame.SRCALPHA)
        layer.fill((40, 185, 255, 22))
        pygame.draw.rect(layer, (75, 215, 255, 70), layer.get_rect(), 1, border_radius=8)

        spd = math.hypot(self.wind_vx, self.wind_vy)
        if spd > 1.0:
            ux, uy = self.wind_vx / spd, self.wind_vy / spd
            for i in range(10):
                prog = (self.phase * 1.35 + i * 0.17) % 1.0
                sx = ((i * 73) % max(1, r.width - 20)) + 10
                sy = ((i * 51) % max(1, r.height - 20)) + 10
                px = (sx + ux * prog * r.width * 0.65) % max(1, r.width)
                py = (sy + uy * prog * r.height * 0.65) % max(1, r.height)
                alpha = int(155 * math.sin(prog * math.pi))
                pygame.draw.line(layer, (165, 238, 255, alpha), (px, py), (px + ux * 28, py + uy * 28), 2)
        screen.blit(layer, r.topleft)


@dataclass
class GravityWell:
    x: float
    y: float
    strength: float  # Positive = attractor, Negative = repulsor (px^3 / s^2 * 1e-4)
    radius: float = 34.0
    phase: float = 0.0

    def update(self, dt: float) -> None:
        self.phase += dt * (2.6 if self.strength > 0 else -2.6)

    def draw(self, screen: pygame.Surface, ox: float = 0.0, oy: float = 0.0) -> None:
        cx, cy = int(self.x + ox), int(self.y + oy)
        col = (195, 75, 255) if self.strength > 0 else (255, 155, 45)
        layer = pygame.Surface((220, 220), pygame.SRCALPHA)
        lc = 110
        for ring in range(3):
            rr = int(self.radius + 14 + ring * 22 + 5 * math.sin(self.phase * 1.5 + ring))
            pygame.draw.circle(layer, (*col, 55 - ring * 15), (lc, lc), rr, 2)
        # Accretion arcs
        for k in range(4):
            a0 = self.phase + k * (math.pi * 0.5)
            rect = pygame.Rect(lc - 46, lc - 46, 92, 92)
            pygame.draw.arc(layer, (*col, 175), rect, a0, a0 + 0.9, 3)
        pygame.draw.circle(layer, (10, 6, 22, 245), (lc, lc), int(self.radius * 0.62))
        pygame.draw.circle(layer, (*col, 240), (lc, lc), int(self.radius * 0.62), 3)
        screen.blit(layer, (cx - lc, cy - lc))


@dataclass
class BumperPin:
    x: float
    y: float
    radius: float = 24.0
    kick_speed: float = 740.0
    pulse: float = 0.0

    def update(self, dt: float) -> None:
        self.pulse = max(0.0, self.pulse - dt * 4.5)

    def draw(self, screen: pygame.Surface, ox: float = 0.0, oy: float = 0.0) -> None:
        cx, cy = int(self.x + ox), int(self.y + oy)
        r = int(self.radius * (1.0 + 0.28 * self.pulse))
        col = (255, 235, 95) if self.pulse > 0.1 else (255, 72, 165)
        pygame.draw.circle(screen, (32, 18, 48), (cx, cy), r)
        pygame.draw.circle(screen, col, (cx, cy), r, 3)
        pygame.draw.circle(screen, (255, 255, 255), (cx, cy), max(4, r // 3))


@dataclass
class BoostPad:
    x: float
    y: float
    width: float
    height: float
    boost_vx: float
    boost_vy: float
    phase: float = 0.0

    def update(self, dt: float) -> None:
        self.phase += dt * 5.0

    def draw(self, screen: pygame.Surface, ox: float = 0.0, oy: float = 0.0) -> None:
        r = pygame.Rect(int(self.x + ox), int(self.y + oy), int(self.width), int(self.height))
        pygame.draw.rect(screen, (18, 52, 42), r, border_radius=6)
        pygame.draw.rect(screen, COL_EMERALD, r, 2, border_radius=6)
        ang = math.atan2(self.boost_vy, self.boost_vx)
        ux, uy = math.cos(ang), math.sin(ang)
        px, py = -uy, ux
        for k in range(3):
            shift = ((self.phase + k * 0.9) % 2.7) / 2.7 - 0.5
            cx = r.centerx + ux * shift * (self.width * 0.62)
            cy = r.centery + uy * shift * (self.height * 0.62)
            tip = (cx + ux * 9, cy + uy * 9)
            w1 = (cx - ux * 6 + px * 7, cy - uy * 6 + py * 7)
            w2 = (cx - ux * 6 - px * 7, cy - uy * 6 - py * 7)
            pygame.draw.lines(screen, (150, 255, 205), False, [w1, tip, w2], 2)


@dataclass
class PortalPair:
    ax: float
    ay: float
    bx: float
    by: float
    radius: float = 30.0
    phase: float = 0.0

    def update(self, dt: float) -> None:
        self.phase += dt * 3.8

    def draw(self, screen: pygame.Surface, ox: float = 0.0, oy: float = 0.0) -> None:
        for (px, py, col) in [(self.ax, self.ay, (0, 225, 255)), (self.bx, self.by, (255, 145, 32))]:
            cx, cy = int(px + ox), int(py + oy)
            pygame.draw.circle(screen, (12, 16, 28), (cx, cy), int(self.radius))
            pygame.draw.circle(screen, col, (cx, cy), int(self.radius), 4)
            pygame.draw.circle(screen, (240, 250, 255), (cx, cy), int(self.radius * (0.58 + 0.12 * math.sin(self.phase))), 2)


@dataclass
class StarOrb:
    x: float
    y: float
    radius: float = 15.0
    collected: bool = False
    phase: float = 0.0

    def update(self, dt: float) -> None:
        self.phase += dt * 4.0

    def draw(self, screen: pygame.Surface, ox: float = 0.0, oy: float = 0.0) -> None:
        if self.collected:
            return
        cx = self.x + ox
        cy = self.y + oy + math.sin(self.phase) * 4.5
        r = self.radius
        pts = []
        for i in range(8):
            a = self.phase * 0.6 + i * (math.pi * 0.25)
            rad = r if i % 2 == 0 else r * 0.44
            pts.append((cx + math.cos(a) * rad, cy + math.sin(a) * rad))
        pygame.draw.polygon(screen, COL_GOLD, pts)
        pygame.draw.aalines(screen, (255, 250, 210), True, pts)


@dataclass
class GoalZone:
    rect: pygame.Rect
    top_bin_rect: Optional[pygame.Rect] = None
    phase: float = 0.0

    def update(self, dt: float) -> None:
        self.phase += dt * 3.2

    def draw(self, screen: pygame.Surface, ox: float = 0.0, oy: float = 0.0) -> None:
        r = self.rect.move(int(ox), int(oy))
        layer = pygame.Surface((r.width, r.height), pygame.SRCALPHA)
        pulse = int(34 + 16 * math.sin(self.phase))
        layer.fill((46, 235, 155, pulse))
        pygame.draw.rect(layer, (90, 255, 185, 165), layer.get_rect(), 2, border_radius=6)
        screen.blit(layer, r.topleft)

        if self.top_bin_rect is not None:
            tb = self.top_bin_rect.move(int(ox), int(oy))
            cx, cy = tb.center
            rad = min(tb.width, tb.height) // 2
            pygame.draw.circle(screen, COL_GOLD, (cx, cy), rad, 3)
            pygame.draw.circle(screen, (255, 95, 120), (cx, cy), max(6, int(rad * (0.55 + 0.12 * math.sin(self.phase * 2.0)))), 2)
