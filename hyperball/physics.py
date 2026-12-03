"""
480Hz Sub-Stepped Ball Physics Engine:
- Full Newtonian Rigid-Sphere Dynamics + 3D Rodrigues Rotation Matrix Integration
- Quadratic Aerodynamic Drag + Real Magnus Lift Force (Topspin dip & Backspin rise/curve)
- Coulomb Friction Cone Spin-Transfer Impulse Solver (Backspin zip-back & Spin bite)
- 24-Node Ideal-Gas Pressurized Soft-Body Jelly Simulation
- Multi-Ball Elastic + Spin Collisions
- Real-Time Trajectory Curve Predictor & 300-Frame Instant Slow-Mo Replay Buffer
"""

from collections import deque
import math
from typing import Deque, Dict, List, Optional, Tuple
import numpy as np
import pygame

from .config import BALL_SPECS, BallSpec, PIXELS_PER_METER, PHYSICS_SUBSTEPS, SCREEN_H, SCREEN_W
from .environment import (
    BoostPad,
    BumperPin,
    GoalZone,
    GravityWell,
    PortalPair,
    StarOrb,
    TemperedGlass,
    VerletClothNet,
    WallSegment,
    WaterPool,
    WindZone,
)


def rodrigues_step(rot: np.ndarray, wx: float, wy: float, wz: float, dt: float) -> np.ndarray:
    """Integrate 3D angular velocity onto orthonormal rotation matrix R."""
    w_norm = math.sqrt(wx * wx + wy * wy + wz * wz)
    if w_norm < 1e-6:
        return rot
    theta = w_norm * dt
    kx, ky, kz = wx / w_norm, wy / w_norm, wz / w_norm
    c = math.cos(theta)
    s = math.sin(theta)
    v = 1.0 - c
    # Rotation matrix for axis k by angle theta
    dR = np.array(
        [
            [kx * kx * v + c, kx * ky * v - kz * s, kx * kz * v + ky * s],
            [ky * kx * v + kz * s, ky * ky * v + c, ky * kz * v - kx * s],
            [kz * kx * v - ky * s, kz * ky * v + kx * s, kz * kz * v + c],
        ],
        dtype=np.float32,
    )
    new_r = dR @ rot
    # Fast Gram-Schmidt re-orthonormalization to eliminate floating-point drift
    r0 = new_r[0]
    r0 /= np.linalg.norm(r0)
    r1 = new_r[1] - np.dot(new_r[1], r0) * r0
    r1 /= np.linalg.norm(r1)
    r2 = np.cross(r0, r1)
    return np.stack([r0, r1, r2], axis=0)


class BallEntity:
    N_JELLY = 24

    def __init__(self, x: float, y: float, spec_key: str = "football") -> None:
        self.x = float(x)
        self.y = float(y)
        self.vx = 0.0
        self.vy = 0.0
        self.omega_z = 0.0   # In-plane physics spin (rad/s, +clockwise)
        self.omega_x = 0.0   # 3D visual tumble X
        self.omega_y = 0.0   # 3D visual gyroscopic Y
        self.rot = np.eye(3, dtype=np.float32)

        self.spec: BallSpec = BALL_SPECS[spec_key]
        self.squash = 0.0
        self.squash_vel = 0.0
        self.squash_angle_deg = 0.0
        self.grounded = False
        self.portal_cooldown = 0.0
        self.boost_cooldown = 0.0
        self.sound_cooldown = 0.0

        # Telemetry metrics (SI units)
        self.last_g_force = 0.0
        self.last_magnus_n = 0.0
        self.last_drag_n = 0.0
        self.trail: Deque[Tuple[float, float, float]] = deque(maxlen=34)

        # Soft-body 24-node state
        self.jelly_pos = np.zeros((self.N_JELLY, 2), dtype=np.float32)
        self.jelly_vel = np.zeros((self.N_JELLY, 2), dtype=np.float32)
        self._init_jelly_nodes()

    @property
    def mass(self) -> float:
        return self.spec.mass

    @property
    def radius(self) -> float:
        return float(self.spec.radius)

    @property
    def inertia(self) -> float:
        # Solid/hollow blended sphere moment of inertia I = 0.48 * m * R^2
        return 0.48 * self.mass * (self.radius ** 2)

    def _init_jelly_nodes(self) -> None:
        angles = np.linspace(0.0, 2.0 * math.pi, self.N_JELLY, endpoint=False, dtype=np.float32)
        self.jelly_pos[:, 0] = self.x + np.cos(angles) * self.radius
        self.jelly_pos[:, 1] = self.y + np.sin(angles) * self.radius
        self.jelly_vel[:, 0] = self.vx
        self.jelly_vel[:, 1] = self.vy

    def set_spec(self, spec_key: str) -> None:
        if spec_key not in BALL_SPECS:
            return
        was_soft = self.spec.is_softbody
        self.spec = BALL_SPECS[spec_key]
        if self.spec.is_softbody and not was_soft:
            self._init_jelly_nodes()

    def set_pose(self, x: float, y: float) -> None:
        self.x = float(x)
        self.y = float(y)
        self.vx = 0.0
        self.vy = 0.0
        self.omega_x = 0.0
        self.omega_y = 0.0
        self.omega_z = 0.0
        self.squash = 0.0
        self.squash_vel = 0.0
        self.trail.clear()
        self._init_jelly_nodes()

    def apply_strike(self, ivx: float, ivy: float, spin_z: float, spin_side_3d: float = 0.0) -> None:
        self.vx = ivx
        self.vy = ivy
        self.omega_z = spin_z
        # Add realistic 3D seam precession from side-spin & forward travel
        spd = math.hypot(ivx, ivy)
        if spd > 10.0:
            self.omega_y = spin_side_3d * 0.75 + (ivx / max(20.0, self.radius)) * 0.28
            self.omega_x = -(ivy / max(20.0, self.radius)) * 0.28
        if self.spec.is_softbody:
            rel = self.jelly_pos - np.array([self.x, self.y], dtype=np.float32)
            self.jelly_vel[:, 0] = ivx - spin_z * rel[:, 1] * 0.65
            self.jelly_vel[:, 1] = ivy + spin_z * rel[:, 0] * 0.65
        # Launch stretch along velocity vector
        self.squash = -0.22 * self.spec.softness
        self.squash_angle_deg = math.degrees(math.atan2(ivy, ivx))

    def trigger_impact_squash(self, nx: float, ny: float, norm_speed: float) -> None:
        amp = min(0.42, (norm_speed / 950.0) * (0.22 + 0.78 * self.spec.softness))
        if amp > abs(self.squash) * 0.6:
            self.squash = amp
            self.squash_vel = 0.0
            self.squash_angle_deg = math.degrees(math.atan2(ny, nx))


class ReplayBuffer:
    """Stores 300 frames of world state for EA-style Instant Action Replay."""

    def __init__(self, maxlen: int = 300) -> None:
        self.frames: Deque[dict] = deque(maxlen=maxlen)
        self.active = False
        self.cursor = 0.0
        self.speed = 0.45

    def clear(self) -> None:
        self.frames.clear()
        self.active = False
        self.cursor = 0.0

    def record(self, balls: List[BallEntity], nets: List[VerletClothNet], waters: List[WaterPool]) -> None:
        if self.active:
            return
        b_snaps = []
        for b in balls:
            b_snaps.append(
                {
                    "key": b.spec.key,
                    "x": b.x,
                    "y": b.y,
                    "radius": int(b.radius),
                    "rot": b.rot.copy(),
                    "squash": b.squash,
                    "squash_ang": b.squash_angle_deg,
                    "is_soft": b.spec.is_softbody,
                    "jelly": b.jelly_pos.copy() if b.spec.is_softbody else None,
                    "trail": list(b.trail),
                    "glow": b.spec.glow_color,
                    "trail_col": b.spec.trail_color,
                }
            )
        self.frames.append(
            {
                "balls": b_snaps,
                "nets": [n.pos.copy() for n in nets],
                "waters": [w.h.copy() for w in waters],
            }
        )

    def start_replay(self) -> bool:
        if len(self.frames) < 20:
            return False
        self.active = True
        # Start up to 3.6 seconds back (~215 frames)
        self.cursor = float(max(0, len(self.frames) - 215))
        return True

    def stop_replay(self) -> None:
        self.active = False

    def step_replay(self, dt: float) -> Optional[dict]:
        if not self.active or not self.frames:
            self.active = False
            return None
        idx = min(len(self.frames) - 1, int(self.cursor))
        snap = self.frames[idx]
        self.cursor += dt * 60.0 * self.speed
        if self.cursor >= len(self.frames) - 1:
            self.active = False
        return snap


class PhysicsWorld:
    def __init__(self) -> None:
        self.balls: List[BallEntity] = []
        self.walls: List[WallSegment] = []
        self.glasses: List[TemperedGlass] = []
        self.nets: List[VerletClothNet] = []
        self.waters: List[WaterPool] = []
        self.winds: List[WindZone] = []
        self.wells: List[GravityWell] = []
        self.bumpers: List[BumperPin] = []
        self.boosts: List[BoostPad] = []
        self.portals: List[PortalPair] = []
        self.orbs: List[StarOrb] = []
        self.goal: Optional[GoalZone] = None

        self.gravity_m = 9.81
        self.air_density = 1.225
        self.global_wind_vx = 0.0  # px/s
        self.global_wind_vy = 0.0
        self.sim_time = 0.0

        # Events emitted during current frame for Game/UI/Audio consumption
        self.frame_events: List[Tuple[str, dict]] = []
        self.telemetry_history: Dict[str, Deque[float]] = {
            "ke": deque([0.0] * 120, maxlen=120),
            "pe": deque([0.0] * 120, maxlen=120),
            "total": deque([0.0] * 120, maxlen=120),
            "speed": deque([0.0] * 120, maxlen=120),
        }
        self.replay = ReplayBuffer()

    def clear_all(self) -> None:
        self.balls.clear()
        self.walls.clear()
        self.glasses.clear()
        self.nets.clear()
        self.waters.clear()
        self.winds.clear()
        self.wells.clear()
        self.bumpers.clear()
        self.boosts.clear()
        self.portals.clear()
        self.orbs.clear()
        self.goal = None
        self.frame_events.clear()
        self.replay.clear()

    @property
    def primary_ball(self) -> Optional[BallEntity]:
        return self.balls[0] if self.balls else None

    def get_local_wind(self, x: float, y: float) -> Tuple[float, float]:
        wx, wy = self.global_wind_vx, self.global_wind_vy
        for wz in self.winds:
            if wz.rect.collidepoint(x, y):
                wx += wz.wind_vx
                wy += wz.wind_vy
        return wx, wy

    def _compute_aero_accel(
        self,
        spec: BallSpec,
        vx: float,
        vy: float,
        omega_z: float,
        x: float,
        y: float,
    ) -> Tuple[float, float, float, float]:
        """Returns (ax_px, ay_px, drag_force_N, magnus_force_N)."""
        wx, wy = self.get_local_wind(x, y)
        rvx = vx - wx
        rvy = vy - wy
        rel_spd_px = math.hypot(rvx, rvy)
        if rel_spd_px < 1e-3:
            return 0.0, 0.0, 0.0, 0.0

        # Quadratic aerodynamic drag in simulation space
        r_m = spec.radius / PIXELS_PER_METER
        area = math.pi * r_m * r_m
        rel_spd_m = rel_spd_px / PIXELS_PER_METER
        f_drag_n = 0.5 * self.air_density * spec.drag_coeff * area * (rel_spd_m ** 2)
        drag_acc_px = (f_drag_n / spec.mass) * PIXELS_PER_METER
        ax_d = -drag_acc_px * (rvx / rel_spd_px)
        ay_d = -drag_acc_px * (rvy / rel_spd_px)

        # Magnus Lift Force perpendicular to relative airflow: F_M ~ rho * C_M * omega x v_rel
        # Clockwise omega_z > 0 moving right (+rvx) pushes DOWN (+y) = topspin dip!
        mag_scale = self.air_density * spec.magnus_coeff * ((spec.radius / 25.0) ** 2) / max(0.08, spec.mass)
        ax_m = mag_scale * omega_z * (-rvy) * PIXELS_PER_METER
        ay_m = mag_scale * omega_z * (+rvx) * PIXELS_PER_METER
        f_mag_n = math.hypot(ax_m, ay_m) / PIXELS_PER_METER * spec.mass

        return ax_d + ax_m, ay_d + ay_m, f_drag_n, f_mag_n

    def predict_trajectory(
        self,
        ball: BallEntity,
        ivx: float,
        ivy: float,
        spin_z: float,
        steps: int = 52,
        step_dt: float = 0.022,
    ) -> List[Tuple[float, float]]:
        """Simulates exact future curved trajectory including Wind + Gravity + Magnus + 1st Bounce!"""
        px, py = ball.x, ball.y
        vx, vy = ivx, ivy
        wz = spin_z
        grav_px = self.gravity_m * PIXELS_PER_METER
        pts: List[Tuple[float, float]] = [(px, py)]
        bounced = False

        for _ in range(steps):
            ax, ay, _, _ = self._compute_aero_accel(ball.spec, vx, vy, wz, px, py)
            ay += grav_px
            # Gravity wells preview!
            for gw in self.wells:
                dx, dy = gw.x - px, gw.y - py
                d2 = max(900.0, dx * dx + dy * dy)
                d = math.sqrt(d2)
                f = (gw.strength * 180000.0) / d2
                ax += f * (dx / d)
                ay += f * (dy / d)

            vx += ax * step_dt
            vy += ay * step_dt
            wz *= max(0.0, 1.0 - 0.16 * step_dt)
            px += vx * step_dt
            py += vy * step_dt

            # Preview first solid wall bounce with spin transfer!
            if not bounced:
                for w in self.walls:
                    if w.material == "hazard":
                        continue
                    hit = self._closest_pt_segment(px, py, w.x1, w.y1, w.x2, w.y2)
                    dx, dy = px - hit[0], py - hit[1]
                    dist = math.hypot(dx, dy)
                    min_d = ball.radius + w.thickness * 0.5
                    if dist < min_d and dist > 1e-4:
                        nx, ny = dx / dist, dy / dist
                        vn = vx * nx + vy * ny
                        if vn < 0:
                            px = hit[0] + nx * min_d
                            py = hit[1] + ny * min_d
                            tx, ty = ny, -nx
                            vc_t = (vx * tx + vy * ty) + wz * ball.radius
                            jn = -(1.0 + ball.spec.restitution) * vn * ball.mass
                            jt = np.clip(-vc_t / (1.0 / ball.mass + (ball.radius ** 2) / ball.inertia), -ball.spec.friction * jn, ball.spec.friction * jn)
                            vx += (jn * nx + jt * tx) / ball.mass
                            vy += (jn * ny + jt * ty) / ball.mass
                            wz += (ball.radius * jt) / ball.inertia
                            bounced = True
                            break

            pts.append((px, py))
            if px < -80 or px > SCREEN_W + 80 or py > SCREEN_H + 120:
                break
        return pts

    @staticmethod
    def _closest_pt_segment(px: float, py: float, x1: float, y1: float, x2: float, y2: float) -> Tuple[float, float]:
        dx, dy = x2 - x1, y2 - y1
        l2 = dx * dx + dy * dy
        if l2 < 1e-6:
            return x1, y1
        t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / l2))
        return x1 + t * dx, y1 + t * dy

    def step(self, dt: float, fx=None, audio=None, cam=None) -> None:
        self.frame_events.clear()
        if dt <= 0.0:
            return

        self.sim_time += dt
        grav_px = self.gravity_m * PIXELS_PER_METER
        sub_dt = dt / PHYSICS_SUBSTEPS

        pb = self.primary_ball
        bx0 = pb.x if pb else -999.0
        by0 = pb.y if pb else -999.0
        bvx0 = pb.vx if pb else 0.0
        br0 = pb.radius if pb else 25.0

        # Update dynamic props once per frame
        for w in self.walls:
            w.update(self.sim_time, dt, bx0, by0, bvx0, br0)
        for wz in self.winds:
            wz.update(dt)
        for gw in self.wells:
            gw.update(dt)
        for bp in self.bumpers:
            bp.update(dt)
        for bs in self.boosts:
            bs.update(dt)
        for pt in self.portals:
            pt.update(dt)
        for ob in self.orbs:
            ob.update(dt)
        for gl in self.glasses:
            gl.update(dt, grav_px)
        if self.goal is not None:
            self.goal.update(dt)
        for wt in self.waters:
            wt.update(dt, self.balls, self.gravity_m, fx=fx, audio=audio, screen_w=SCREEN_W)

        # Reset frame peak G-force
        for b in self.balls:
            b.last_g_force *= 0.85
            b.grounded = False
            b.portal_cooldown = max(0.0, b.portal_cooldown - dt)
            b.boost_cooldown = max(0.0, b.boost_cooldown - dt)
            b.sound_cooldown = max(0.0, b.sound_cooldown - dt)

        # 480Hz Physics Sub-stepping
        for _ in range(PHYSICS_SUBSTEPS):
            for b in self.balls:
                if b.spec.is_softbody:
                    self._step_softbody_ball(b, sub_dt, grav_px, fx, audio, cam)
                else:
                    self._step_rigid_ball(b, sub_dt, grav_px, fx, audio, cam)
                self._check_triggers(b, fx, audio, cam)

            # Multi-ball elastic + spin collisions
            n_b = len(self.balls)
            if n_b > 1:
                for i in range(n_b):
                    for j in range(i + 1, n_b):
                        self._resolve_ball_pair(self.balls[i], self.balls[j], fx, audio)

        # Cloth net simulation (runs 2 substeps per frame for crisp stability)
        for net in self.nets:
            net.step(dt * 0.5, grav_px, self.global_wind_vx, self.balls, audio=audio, screen_w=SCREEN_W)
            net.step(dt * 0.5, grav_px, self.global_wind_vx, self.balls, audio=audio, screen_w=SCREEN_W)

        # Visual squash oscillator, 3D rotation integration & telemetry
        for b in self.balls:
            # Underdamped spring for juicy volume-conserving squash-and-stretch
            b.squash_vel += (-260.0 * b.squash - 16.5 * b.squash_vel) * dt
            b.squash += b.squash_vel * dt

            # Integrate 3D sphere rotation matrix
            b.rot = rodrigues_step(b.rot, b.omega_x, b.omega_y, b.omega_z, dt)
            b.omega_x *= max(0.0, 1.0 - 0.5 * dt)
            b.omega_y *= max(0.0, 1.0 - 0.5 * dt)

            spd = math.hypot(b.vx, b.vy)
            if not b.trail or math.hypot(b.x - b.trail[-1][0], b.y - b.trail[-1][1]) > 3.5:
                b.trail.append((b.x, b.y, spd))

        if pb is not None:
            v_m = math.hypot(pb.vx, pb.vy) / PIXELS_PER_METER
            h_m = max(0.0, (SCREEN_H - 40.0 - pb.y) / PIXELS_PER_METER)
            rot_ke = 0.5 * (0.48 * pb.mass * ((pb.radius / PIXELS_PER_METER) ** 2)) * (pb.omega_z ** 2)
            ke = 0.5 * pb.mass * (v_m ** 2) + rot_ke
            pe = pb.mass * self.gravity_m * h_m
            self.telemetry_history["ke"].append(ke)
            self.telemetry_history["pe"].append(pe)
            self.telemetry_history["total"].append(ke + pe)
            self.telemetry_history["speed"].append(v_m * 3.6)  # km/h

        self.replay.record(self.balls, self.nets, self.waters)

    def _step_rigid_ball(self, b: BallEntity, dt: float, grav_px: float, fx, audio, cam) -> None:
        ax, ay, f_drag, f_mag = self._compute_aero_accel(b.spec, b.vx, b.vy, b.omega_z, b.x, b.y)
        b.last_drag_n = f_drag
        b.last_magnus_n = f_mag
        ay += grav_px

        # Orbital Gravity Wells
        for gw in self.wells:
            dx, dy = gw.x - b.x, gw.y - b.y
            d2 = max(750.0, dx * dx + dy * dy)
            d = math.sqrt(d2)
            f = (gw.strength * 180000.0) / d2
            ax += f * (dx / d)
            ay += f * (dy / d)

        b.vx += ax * dt
        b.vy += ay * dt
        # Aerodynamic spin decay
        b.omega_z *= max(0.0, 1.0 - 0.14 * self.air_density * dt)

        b.x += b.vx * dt
        b.y += b.vy * dt

        # Collide with Tempered Glass Panes
        for gl in self.glasses:
            if gl.broken:
                continue
            cx, cy = self._closest_pt_segment(b.x, b.y, gl.x1, gl.y1, gl.x2, gl.y2)
            dx, dy = b.x - cx, b.y - cy
            dist = math.hypot(dx, dy)
            min_d = b.radius + gl.thickness * 0.5
            if dist < min_d:
                nx, ny = (dx / dist, dy / dist) if dist > 1e-5 else (0.0, -1.0)
                vn = b.vx * nx + b.vy * ny
                if vn < 0.0:
                    imp_si = b.mass * abs(vn / PIXELS_PER_METER)
                    if imp_si >= gl.break_impulse:
                        gl.shatter(cx, cy, b.vx, b.vy)
                        # Slight momentum loss on punch-through
                        loss = max(0.45, 1.0 - (gl.break_impulse / max(imp_si, 0.1)) * 0.35)
                        b.vx *= loss
                        b.vy *= loss
                        b.trigger_impact_squash(nx, ny, abs(vn) * 0.65)
                        if fx is not None:
                            fx.add_shockwave(cx, cy, 85.0, (140, 240, 255), 0.32, 3)
                            fx.emit_burst(cx, cy, (180, 248, 255), count=20, speed_min=100, speed_max=420, normal=(-nx, -ny))
                        if audio is not None:
                            audio.play("shatter", 0.92, cx / SCREEN_W)
                        if cam is not None:
                            cam.add_shake(0.32)
                            cam.trigger_hitstop(0.028)
                        self.frame_events.append(("glass_shatter", {"x": cx, "y": cy}))
                    else:
                        self._resolve_surface_impulse(b, cx, cy, nx, ny, min_d - dist, 0.0, 0.0, "metal", fx, audio, cam)

        # Collide with Architectural & Moving Walls
        for w in self.walls:
            cx, cy = self._closest_pt_segment(b.x, b.y, w.x1, w.y1, w.x2, w.y2)
            dx, dy = b.x - cx, b.y - cy
            dist = math.hypot(dx, dy)
            min_d = b.radius + w.thickness * 0.5
            if dist < min_d:
                nx, ny = (dx / dist, dy / dist) if dist > 1e-5 else (0.0, -1.0)
                if w.material == "hazard":
                    self.frame_events.append(("hazard_hit", {"x": b.x, "y": b.y}))
                self._resolve_surface_impulse(b, cx, cy, nx, ny, min_d - dist, w.vx, w.vy, w.material, fx, audio, cam)

    def _resolve_surface_impulse(
        self,
        b: BallEntity,
        cx: float,
        cy: float,
        nx: float,
        ny: float,
        penetration: float,
        surf_vx: float,
        surf_vy: float,
        material: str,
        fx,
        audio,
        cam,
    ) -> None:
        # Positional projection out of overlap
        b.x += nx * penetration
        b.y += ny * penetration
        if ny < -0.55:
            b.grounded = True

        rvx = b.vx - surf_vx
        rvy = b.vy - surf_vy
        vn = rvx * nx + rvy * ny
        if vn >= 0.0:
            return

        # Tangent vector t = (ny, -nx) so v_rot(contact) = omega_z * R * t
        tx, ty = ny, -nx
        vt = rvx * tx + rvy * ty
        vc_t = vt + b.omega_z * b.radius

        # Material modifiers
        mat_e = {"turf": 0.92, "metal": 1.02, "post": 1.06, "wood": 0.98, "rubber": 1.14, "hazard": 0.8}.get(material, 1.0)
        mat_mu = {"turf": 1.12, "metal": 0.65, "post": 0.55, "wood": 0.85, "rubber": 1.25, "hazard": 0.8}.get(material, 1.0)
        e = min(0.98, b.spec.restitution * mat_e)
        # Resting contact threshold eliminates micro-bounce jitter on floor!
        if abs(vn) < 42.0:
            e = 0.0

        jn = -(1.0 + e) * vn * b.mass
        denom_t = (1.0 / b.mass) + ((b.radius ** 2) / b.inertia)
        jt_unclamped = -vc_t / denom_t
        max_jt = b.spec.friction * mat_mu * jn
        jt = float(np.clip(jt_unclamped, -max_jt, max_jt))

        old_vx = b.vx
        b.vx += (jn * nx + jt * tx) / b.mass
        b.vy += (jn * ny + jt * ty) / b.mass
        b.omega_z += (b.radius * jt) / b.inertia
        # Rolling resistance when nearly resting on floor
        if e == 0.0:
            b.vx *= 0.996
            b.omega_z *= 0.996

        # Update 3D visual rolling axis to match surface travel seamlessly
        vt_after = (b.vx - surf_vx) * tx + (b.vy - surf_vy) * ty
        b.omega_y = (b.vx / max(18.0, b.radius)) * 0.22

        # Detect dramatic Backspin Reverse Bite for callout!
        if ny < -0.7 and abs(vn) > 180.0 and old_vx * b.vx < -1200.0 and abs(jt) > 0.3 * jn:
            self.frame_events.append(("backspin_bite", {"x": b.x, "y": b.y - 24}))

        g_impact = (jn / b.mass / PIXELS_PER_METER) / 9.81 * 6.0
        b.last_g_force = max(b.last_g_force, g_impact)

        if abs(vn) > 68.0:
            b.trigger_impact_squash(nx, ny, abs(vn))
            if fx is not None and abs(vn) > 155.0:
                p_col = {
                    "turf": (72, 235, 140),
                    "post": (255, 245, 200),
                    "metal": (125, 215, 255),
                    "rubber": (235, 95, 255),
                }.get(material, b.spec.glow_color)
                fx.emit_burst(
                    cx,
                    cy,
                    p_col,
                    count=min(22, int(abs(vn) / 65)),
                    speed_min=45.0,
                    speed_max=min(360.0, abs(vn) * 0.55),
                    normal=(nx, ny),
                )
                if abs(vn) > 520.0:
                    fx.add_shockwave(cx, cy, min(95.0, abs(vn) * 0.11), p_col, 0.28, 2)

            if cam is not None and abs(vn) > 360.0:
                cam.add_shake(min(0.45, (abs(vn) - 340.0) / 1400.0 * (0.6 + 0.12 * b.mass)))

            if audio is not None and b.sound_cooldown <= 0.0:
                vol = min(1.0, abs(vn) / 720.0)
                if material == "post" and abs(vn) > 210.0:
                    audio.play("metal_clang", vol, cx / SCREEN_W)
                    self.frame_events.append(("post_clang", {"x": cx, "y": cy}))
                elif b.spec.key in ("billiard", "bowling"):
                    audio.play("clack", vol, cx / SCREEN_W)
                else:
                    p_var = 0 if b.spec.pitch_mult < 0.85 else (3 if b.spec.pitch_mult > 1.35 else 1)
                    audio.play("bounce", vol, cx / SCREEN_W, variant=p_var)
                b.sound_cooldown = 0.042

    def _step_softbody_ball(self, b: BallEntity, dt: float, grav_px: float, fx, audio, cam) -> None:
        """True 24-node pressurized spring-mass perimeter ring for Bio-Slime Jelly Ball."""
        N = b.N_JELLY
        pos = b.jelly_pos
        vel = b.jelly_vel

        # External aerodynamic + gravitational forces on each membrane node
        ax_aero, ay_aero, f_d, f_m = self._compute_aero_accel(b.spec, b.vx, b.vy, b.omega_z, b.x, b.y)
        b.last_drag_n = f_d
        b.last_magnus_n = f_m
        forces = np.zeros_like(pos)
        forces[:, 0] = ax_aero
        forces[:, 1] = ay_aero + grav_px

        for gw in self.wells:
            diff = np.array([gw.x, gw.y], dtype=np.float32) - pos
            d2 = np.maximum(800.0, np.sum(diff * diff, axis=1))
            d = np.sqrt(d2)
            f_mag_w = (gw.strength * 180000.0) / d2
            forces += (diff / d[:, None]) * f_mag_w[:, None]

        # Structural & cross-chord springs
        for stride, k_sp, damp in [(1, 1450.0, 18.0), (3, 620.0, 10.0), (6, 360.0, 8.0)]:
            rest = 2.0 * b.radius * math.sin(math.pi * stride / N)
            nxt_p = np.roll(pos, -stride, axis=0)
            nxt_v = np.roll(vel, -stride, axis=0)
            delta = nxt_p - pos
            dist = np.maximum(np.linalg.norm(delta, axis=1, keepdims=True), 1e-4)
            u = delta / dist
            rel_v = np.sum((nxt_v - vel) * u, axis=1, keepdims=True)
            f_spring = u * ((dist - rest) * k_sp + rel_v * damp)
            forces += f_spring
            forces -= np.roll(f_spring, stride, axis=0)

        # Ideal-Gas Internal Pressure (Shoelace signed area)
        nxt_p = np.roll(pos, -1, axis=0)
        area = 0.5 * abs(float(np.sum(pos[:, 0] * nxt_p[:, 1] - nxt_p[:, 0] * pos[:, 1])))
        target_area = math.pi * (b.radius ** 2)
        pressure = 52000.0 * ((target_area / max(area, target_area * 0.28)) - 0.92)
        edge = nxt_p - pos
        edge_len = np.maximum(np.linalg.norm(edge, axis=1, keepdims=True), 1e-4)
        # Outward normal for clockwise angle parameterization in screen coords (+x right, +y down)
        out_n = np.stack([edge[:, 1], -edge[:, 0]], axis=1) / edge_len
        # Ensure normal points away from centroid
        centroid = pos.mean(axis=0)
        mid = 0.5 * (pos + nxt_p)
        flip = np.where(np.sum((mid - centroid) * out_n, axis=1, keepdims=True) < 0, -1.0, 1.0)
        out_n *= flip
        f_press = out_n * pressure * (edge_len / b.radius)
        forces += 0.5 * f_press + 0.5 * np.roll(f_press, 1, axis=0)

        vel += forces * dt
        pos += vel * dt

        # Collide perimeter nodes with walls & glass
        max_hit_vn = 0.0
        hit_pt = (b.x, b.y)
        for gl in self.glasses:
            if gl.broken:
                continue
            for idx in range(N):
                cx, cy = self._closest_pt_segment(float(pos[idx, 0]), float(pos[idx, 1]), gl.x1, gl.y1, gl.x2, gl.y2)
                dx, dy = float(pos[idx, 0]) - cx, float(pos[idx, 1]) - cy
                dist = math.hypot(dx, dy)
                min_d = gl.thickness * 0.5 + 2.5
                if dist < min_d:
                    nx, ny = (dx / dist, dy / dist) if dist > 1e-5 else (0.0, -1.0)
                    vn = float(vel[idx, 0]) * nx + float(vel[idx, 1]) * ny
                    if b.mass * abs(b.vx * nx + b.vy * ny) / PIXELS_PER_METER >= gl.break_impulse:
                        gl.shatter(cx, cy, b.vx, b.vy)
                        if audio is not None:
                            audio.play("shatter", 0.9, cx / SCREEN_W)
                        self.frame_events.append(("glass_shatter", {"x": cx, "y": cy}))
                        break
                    pos[idx, 0] = cx + nx * min_d
                    pos[idx, 1] = cy + ny * min_d
                    if vn < 0:
                        vel[idx, 0] -= 1.45 * vn * nx
                        vel[idx, 1] -= 1.45 * vn * ny

        for w in self.walls:
            for idx in range(N):
                cx, cy = self._closest_pt_segment(float(pos[idx, 0]), float(pos[idx, 1]), w.x1, w.y1, w.x2, w.y2)
                dx, dy = float(pos[idx, 0]) - cx, float(pos[idx, 1]) - cy
                dist = math.hypot(dx, dy)
                min_d = w.thickness * 0.5 + 2.5
                if dist < min_d:
                    nx, ny = (dx / dist, dy / dist) if dist > 1e-5 else (0.0, -1.0)
                    if w.material == "hazard":
                        self.frame_events.append(("hazard_hit", {"x": b.x, "y": b.y}))
                    pos[idx, 0] = cx + nx * min_d
                    pos[idx, 1] = cy + ny * min_d
                    if ny < -0.5:
                        b.grounded = True
                    rvx = float(vel[idx, 0]) - w.vx
                    rvy = float(vel[idx, 1]) - w.vy
                    vn = rvx * nx + rvy * ny
                    if vn < 0.0:
                        tx, ty = ny, -nx
                        vt = rvx * tx + rvy * ty
                        vel[idx, 0] = w.vx + (-0.45 * vn) * nx + (vt * 0.82) * tx
                        vel[idx, 1] = w.vy + (-0.45 * vn) * ny + (vt * 0.82) * ty
                        if abs(vn) > max_hit_vn:
                            max_hit_vn = abs(vn)
                            hit_pt = (cx, cy)

        if max_hit_vn > 160.0 and audio is not None and b.sound_cooldown <= 0.0:
            audio.play("bounce", min(0.85, max_hit_vn / 750.0), hit_pt[0] / SCREEN_W, variant=0)
            b.sound_cooldown = 0.06

        # Sync aggregate center of mass & spin
        com = pos.mean(axis=0)
        v_com = vel.mean(axis=0)
        b.x, b.y = float(com[0]), float(com[1])
        b.vx, b.vy = float(v_com[0]), float(v_com[1])
        rel_r = pos - com
        rel_v = vel - v_com
        r2_sum = float(np.sum(rel_r * rel_r))
        if r2_sum > 1.0:
            b.omega_z = float(np.sum(rel_r[:, 0] * rel_v[:, 1] - rel_r[:, 1] * rel_v[:, 0]) / r2_sum)

    def _check_triggers(self, b: BallEntity, fx, audio, cam) -> None:
        # Bumpers
        for bp in self.bumpers:
            dx, dy = b.x - bp.x, b.y - bp.y
            dist = math.hypot(dx, dy)
            min_d = b.radius + bp.radius
            if dist < min_d and dist > 1e-4:
                nx, ny = dx / dist, dy / dist
                b.x = bp.x + nx * (min_d + 1.0)
                b.y = bp.y + ny * (min_d + 1.0)
                spd = max(bp.kick_speed, math.hypot(b.vx, b.vy) * 1.18)
                b.apply_strike(nx * spd, ny * spd, b.omega_z)
                bp.pulse = 1.0
                if fx is not None:
                    fx.add_shockwave(bp.x, bp.y, 76.0, (255, 90, 190), 0.30, 3)
                    fx.emit_burst(bp.x, bp.y, (255, 195, 85), count=16, normal=(nx, ny))
                if audio is not None:
                    audio.play("bumper", 0.85, bp.x / SCREEN_W)
                if cam is not None:
                    cam.add_shake(0.28)
                self.frame_events.append(("bumper_hit", {"x": bp.x, "y": bp.y}))

        # Boost Pads
        if b.boost_cooldown <= 0.0:
            for bs in self.boosts:
                if bs.x - b.radius < b.x < bs.x + bs.width + b.radius and bs.y - b.radius < b.y < bs.y + bs.height + b.radius:
                    b.vx += bs.boost_vx
                    b.vy += bs.boost_vy
                    if b.spec.is_softbody:
                        b.jelly_vel[:, 0] += bs.boost_vx
                        b.jelly_vel[:, 1] += bs.boost_vy
                    b.boost_cooldown = 0.22
                    if fx is not None:
                        fx.emit_burst(b.x, b.y, (65, 255, 175), count=14)
                    if audio is not None:
                        audio.play("kick", 0.65, b.x / SCREEN_W)

        # Portals
        if b.portal_cooldown <= 0.0:
            for pt in self.portals:
                da = math.hypot(b.x - pt.ax, b.y - pt.ay)
                db = math.hypot(b.x - pt.bx, b.y - pt.by)
                if da < pt.radius:
                    dx_shift, dy_shift = pt.bx - b.x, pt.by - b.y
                    b.x, b.y = pt.bx, pt.by
                    if b.spec.is_softbody:
                        b.jelly_pos[:, 0] += dx_shift
                        b.jelly_pos[:, 1] += dy_shift
                    b.trail.clear()
                    b.portal_cooldown = 0.42
                    if fx is not None:
                        fx.add_shockwave(pt.ax, pt.ay, 64.0, (0, 225, 255), 0.28)
                        fx.add_shockwave(pt.bx, pt.by, 64.0, (255, 150, 35), 0.28)
                    if audio is not None:
                        audio.play("portal", 0.80, pt.bx / SCREEN_W)
                elif db < pt.radius:
                    dx_shift, dy_shift = pt.ax - b.x, pt.ay - b.y
                    b.x, b.y = pt.ax, pt.ay
                    if b.spec.is_softbody:
                        b.jelly_pos[:, 0] += dx_shift
                        b.jelly_pos[:, 1] += dy_shift
                    b.trail.clear()
                    b.portal_cooldown = 0.42
                    if fx is not None:
                        fx.add_shockwave(pt.bx, pt.by, 64.0, (255, 150, 35), 0.28)
                        fx.add_shockwave(pt.ax, pt.ay, 64.0, (0, 225, 255), 0.28)
                    if audio is not None:
                        audio.play("portal", 0.80, pt.ax / SCREEN_W)

        # Collectible Star Orbs
        for idx, ob in enumerate(self.orbs):
            if not ob.collected and math.hypot(b.x - ob.x, b.y - ob.y) < b.radius + ob.radius + 4.0:
                ob.collected = True
                if fx is not None:
                    fx.add_shockwave(ob.x, ob.y, 62.0, (255, 215, 70), 0.30, 3)
                    fx.emit_burst(ob.x, ob.y, (255, 222, 95), count=18, spread=math.pi * 2.0)
                if audio is not None:
                    collected_n = sum(1 for o in self.orbs if o.collected)
                    audio.play("orb", 0.85, ob.x / SCREEN_W, variant=collected_n - 1)
                self.frame_events.append(("orb_collected", {"x": ob.x, "y": ob.y, "idx": idx}))

        # Goal Zone Check (Primary ball)
        if self.goal is not None and b is self.primary_ball:
            if self.goal.rect.collidepoint(b.x, b.y):
                top_bin = self.goal.top_bin_rect is not None and self.goal.top_bin_rect.collidepoint(b.x, b.y)
                self.frame_events.append(
                    ("goal_scored", {"x": b.x, "y": b.y, "top_bin": top_bin, "speed_kmh": math.hypot(b.vx, b.vy) / PIXELS_PER_METER * 3.6})
                )

    def _resolve_ball_pair(self, a: BallEntity, b: BallEntity, fx, audio) -> None:
        dx = b.x - a.x
        dy = b.y - a.y
        dist = math.hypot(dx, dy)
        min_d = a.radius + b.radius
        if dist >= min_d or dist < 1e-5:
            return

        nx, ny = dx / dist, dy / dist
        overlap = min_d - dist
        inv_ma = 1.0 / a.mass
        inv_mb = 1.0 / b.mass
        inv_sum = inv_ma + inv_mb

        pa = overlap * (inv_ma / inv_sum)
        pb = overlap * (inv_mb / inv_sum)
        a.x -= nx * pa
        a.y -= ny * pa
        b.x += nx * pb
        b.y += ny * pb
        if a.spec.is_softbody:
            a.jelly_pos -= np.array([nx * pa, ny * pa], dtype=np.float32)
        if b.spec.is_softbody:
            b.jelly_pos += np.array([nx * pb, ny * pb], dtype=np.float32)

        rvx = b.vx - a.vx
        rvy = b.vy - a.vy
        vn = rvx * nx + rvy * ny
        if vn >= 0.0:
            return

        e = min(a.spec.restitution, b.spec.restitution)
        jn = -(1.0 + e) * vn / inv_sum

        # Spin transfer at mutual contact point
        tx, ty = ny, -nx
        vt = rvx * tx + rvy * ty - (a.omega_z * a.radius + b.omega_z * b.radius)
        mu = 0.5 * (a.spec.friction + b.spec.friction)
        jt = float(np.clip(-vt / (inv_sum + (a.radius ** 2) / a.inertia + (b.radius ** 2) / b.inertia), -mu * jn, mu * jn))

        ix, iy = jn * nx + jt * tx, jn * ny + jt * ty
        a.vx -= ix * inv_ma
        a.vy -= iy * inv_ma
        b.vx += ix * inv_mb
        b.vy += iy * inv_mb
        a.omega_z += (a.radius * jt) / a.inertia
        b.omega_z += (b.radius * jt) / b.inertia

        if a.spec.is_softbody:
            a.jelly_vel[:, 0] -= ix * inv_ma
            a.jelly_vel[:, 1] -= iy * inv_ma
        if b.spec.is_softbody:
            b.jelly_vel[:, 0] += ix * inv_mb
            b.jelly_vel[:, 1] += iy * inv_mb

        if abs(vn) > 95.0:
            a.trigger_impact_squash(-nx, -ny, abs(vn) * 0.7)
            b.trigger_impact_squash(nx, ny, abs(vn) * 0.7)
            mx, my = a.x + nx * a.radius, a.y + ny * a.radius
            if fx is not None and abs(vn) > 220.0:
                fx.emit_burst(mx, my, (255, 240, 195), count=10, speed_min=50, speed_max=220)
            if audio is not None and a.sound_cooldown <= 0.0:
                audio.play("clack", min(1.0, abs(vn) / 680.0), mx / SCREEN_W)
                a.sound_cooldown = 0.04
