"""
AAA Glassmorphic Broadcast HUD & Interactive Widgets:
- Cross-platform Vietnamese-compatible font system (Segoe UI / Bahnschrift / Consolas)
- Interactive 3D Spin Strike-Point Pad (EA Sports / Pro Billiards style)
- Real-Time Oscilloscope Physics Telemetry & Live Force Vectors on Ball
- 8-Ball Material Carousel with 3D Rendered Mini-Spheres
- Sandbox Studio Spawner Toolbar & Broadcast Action Replay Overlay
"""

import math
import os
from typing import Dict, List, Optional, Tuple
import numpy as np
import pygame

from .config import (
    BALL_ORDER,
    BALL_SPECS,
    COL_ACCENT,
    COL_ACCENT_ALT,
    COL_DANGER,
    COL_EMERALD,
    COL_GOLD,
    COL_PANEL,
    COL_PANEL_BORDER,
    COL_TEXT,
    COL_TEXT_DIM,
    ENV_PRESETS,
    PIXELS_PER_METER,
    SCREEN_H,
    SCREEN_W,
    STRINGS,
)
from .physics import BallEntity, PhysicsWorld
from .renderer3d import SphereRenderer3D


class FontBank:
    """Loads crisp regular/bold fonts with full Vietnamese UTF-8 glyph support."""

    def __init__(self) -> None:
        win_fonts = os.path.join(os.environ.get("WINDIR", "C:\\Windows"), "Fonts")
        reg_candidates = [
            os.path.join(win_fonts, "segoeui.ttf"),
            os.path.join(win_fonts, "arial.ttf"),
            os.path.join(win_fonts, "tahoma.ttf"),
        ]
        bold_candidates = [
            os.path.join(win_fonts, "segoeuib.ttf"),
            os.path.join(win_fonts, "bahnschrift.ttf"),
            os.path.join(win_fonts, "arialbd.ttf"),
        ]
        mono_candidates = [
            os.path.join(win_fonts, "consola.ttf"),
            os.path.join(win_fonts, "segoeui.ttf"),
        ]
        self.reg_path = next((p for p in reg_candidates if os.path.isfile(p)), None)
        self.bold_path = next((p for p in bold_candidates if os.path.isfile(p)), None)
        self.mono_path = next((p for p in mono_candidates if os.path.isfile(p)), None)
        self._cache: Dict[Tuple[str, int], pygame.font.Font] = {}

    def get(self, style: str, size: int) -> pygame.font.Font:
        key = (style, size)
        if key in self._cache:
            return self._cache[key]
        path = {"regular": self.reg_path, "bold": self.bold_path, "mono": self.mono_path}.get(style)
        if path:
            f = pygame.font.Font(path, size)
        else:
            f = pygame.font.SysFont("Segoe UI,Arial,DejaVu Sans", size, bold=(style == "bold"))
        self._cache[key] = f
        return f


def draw_star_icon(
    screen: pygame.Surface,
    cx: float,
    cy: float,
    outer_r: float = 7.5,
    filled: bool = True,
    color: Tuple[int, int, int] = COL_GOLD,
) -> None:
    pts = []
    inner_r = outer_r * 0.44
    for i in range(10):
        ang = -math.pi * 0.5 + i * (math.pi / 5.0)
        r = outer_r if i % 2 == 0 else inner_r
        pts.append((cx + math.cos(ang) * r, cy + math.sin(ang) * r))
    if filled:
        pygame.draw.polygon(screen, color, pts)
        pygame.draw.aalines(screen, (255, 248, 210), True, pts)
    else:
        pygame.draw.polygon(screen, (22, 32, 52), pts)
        pygame.draw.aalines(screen, (95, 118, 155), True, pts)


def draw_glass_panel(
    screen: pygame.Surface,
    rect: pygame.Rect,
    bg_rgba: Tuple[int, int, int, int] = COL_PANEL,
    border_rgba: Tuple[int, int, int, int] = COL_PANEL_BORDER,
    radius: int = 12,
) -> None:
    panel = pygame.Surface((rect.width, rect.height), pygame.SRCALPHA)
    pygame.draw.rect(panel, bg_rgba, panel.get_rect(), border_radius=radius)
    pygame.draw.rect(panel, border_rgba, panel.get_rect(), 1, border_radius=radius)
    # Subtle top glass highlight bar
    if rect.width > 24:
        pygame.draw.line(panel, (255, 255, 255, 36), (12, 2), (rect.width - 12, 2), 1)
    screen.blit(panel, rect.topleft)


class SpinPadWidget:
    """Interactive bottom-right 3D Spin Strike Reticle (Topspin / Backspin / Side-Curve)."""

    def __init__(self) -> None:
        self.panel_rect = pygame.Rect(SCREEN_W - 196, SCREEN_H - 186, 178, 146)
        self.cx = self.panel_rect.centerx
        self.cy = self.panel_rect.y + 78
        self.pad_r = 40
        self.spin_top = 0.0   # -1.0 (heavy backspin) -> +1.0 (heavy topspin)
        self.spin_side = 0.0  # -1.0 -> +1.0 (3D visual curve / side english)
        self.dragging = False

    def handle_event(self, event: pygame.event.Event) -> bool:
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if math.hypot(event.pos[0] - self.cx, event.pos[1] - self.cy) <= self.pad_r + 12:
                self.dragging = True
                self._update_from_mouse(event.pos)
                return True
        elif event.type == pygame.MOUSEMOTION and self.dragging:
            self._update_from_mouse(event.pos)
            return True
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1 and self.dragging:
            self.dragging = False
            return True
        elif event.type == pygame.MOUSEWHEEL:
            self.spin_top = float(np.clip(self.spin_top + event.y * 0.14, -1.0, 1.0))
            return True
        return False

    def _update_from_mouse(self, pos: Tuple[int, int]) -> None:
        dx = (pos[0] - self.cx) / self.pad_r
        dy = -(pos[1] - self.cy) / self.pad_r  # Drag UP on ball = Topspin (+), DOWN = Backspin (-)
        mag = math.hypot(dx, dy)
        if mag > 1.0:
            dx /= mag
            dy /= mag
        self.spin_side = float(dx)
        self.spin_top = float(dy)

    def adjust_topspin(self, delta: float) -> None:
        self.spin_top = float(np.clip(self.spin_top + delta, -1.0, 1.0))

    def get_omega_z(self, launch_vx: float) -> float:
        """Convert pad setting into clockwise omega_z matching shot direction!"""
        # Moving right (launch_vx >= 0): Topspin is +omega_z (clockwise); moving left: Topspin is -omega_z!
        dir_sign = 1.0 if launch_vx >= -10.0 else -1.0
        return self.spin_top * 58.0 * dir_sign

    def draw(
        self,
        screen: pygame.Surface,
        fonts: FontBank,
        renderer: SphereRenderer3D,
        ball_key: str,
        rot_preview: np.ndarray,
        lang: str,
    ) -> None:
        draw_glass_panel(screen, self.panel_rect)
        f_sm = fonts.get("bold", 12)
        f_mono = fonts.get("mono", 12)

        lbl = f_sm.render(STRINGS[lang]["spin_pad"], True, COL_ACCENT)
        screen.blit(lbl, lbl.get_rect(centerx=self.cx, y=self.panel_rect.y + 8))

        # Mini 3D ball inside reticle
        mini = renderer.render_sphere_3d(ball_key, self.pad_r, rot_preview, BALL_SPECS[ball_key].glow_color)
        screen.blit(mini, mini.get_rect(center=(self.cx, self.cy)))
        pygame.draw.circle(screen, (120, 195, 255), (self.cx, self.cy), self.pad_r + 2, 1)
        pygame.draw.line(screen, (90, 130, 175), (self.cx - self.pad_r, self.cy), (self.cx + self.pad_r, self.cy), 1)
        pygame.draw.line(screen, (90, 130, 175), (self.cx, self.cy - self.pad_r), (self.cx, self.cy + self.pad_r), 1)

        # Red glowing contact crosshair
        rx = int(self.cx + self.spin_side * self.pad_r * 0.85)
        ry = int(self.cy - self.spin_top * self.pad_r * 0.85)
        pygame.draw.circle(screen, (255, 55, 85), (rx, ry), 7)
        pygame.draw.circle(screen, (255, 255, 255), (rx, ry), 7, 2)

        rpm = int(abs(self.spin_top) * 550)
        if self.spin_top > 0.12:
            mode_txt = f"TOPSPIN +{rpm} RPM [Q/E]"
            col = COL_ACCENT_ALT
        elif self.spin_top < -0.12:
            mode_txt = f"BACKSPIN -{rpm} RPM [Q/E]"
            col = COL_ACCENT
        else:
            mode_txt = "KNUCKLE 0 RPM [Q/E]"
            col = COL_TEXT_DIM
        st_s = f_mono.render(mode_txt, True, col)
        screen.blit(st_s, st_s.get_rect(centerx=self.cx, y=self.panel_rect.bottom - 22))


class HUDManager:
    SANDBOX_TOOLS = [
        ("flick", "Bắn / Lăn", "Flick / Roll"),
        ("spawn_ball", "+Thêm Bóng", "+Spawn Ball"),
        ("wall", "Vẽ Tường", "Draw Ramp"),
        ("glass", "Vẽ Kính", "Draw Glass"),
        ("bumper", "+Bumper", "+Bumper"),
        ("well", "+Hố Đen", "+Grav Well"),
        ("planet", "Đổi Hành Tinh", "Cycle Planet"),
        ("clear", "Xóa Đạo Cụ", "Clear Extra"),
    ]

    def __init__(self, fonts: FontBank, renderer: SphereRenderer3D) -> None:
        self.fonts = fonts
        self.renderer = renderer
        self.spin_pad = SpinPadWidget()
        self.mini_icons: Dict[str, pygame.Surface] = {}
        self.sandbox_tool = "flick"
        self._bake_mini_icons()

    def _bake_mini_icons(self) -> None:
        ident = np.eye(3, dtype=np.float32)
        for key in BALL_ORDER:
            self.mini_icons[key] = self.renderer.render_sphere_3d(key, 15, ident, BALL_SPECS[key].glow_color)

    def draw_ball_carousel(self, screen: pygame.Surface, active_key: str, lang: str) -> List[Tuple[pygame.Rect, str]]:
        card_w, card_h, gap = 64, 52, 6
        total_w = len(BALL_ORDER) * card_w + (len(BALL_ORDER) - 1) * gap
        x0 = (SCREEN_W - total_w) // 2 - 40
        y0 = SCREEN_H - 82
        hitboxes: List[Tuple[pygame.Rect, str]] = []
        f_num = self.fonts.get("bold", 11)

        # Glass backing pill for active ball description
        cap_rect = pygame.Rect(x0 - 16, y0 - 44, total_w + 32, 38)
        draw_glass_panel(screen, cap_rect, (10, 16, 30, 212), (52, 88, 138, 140), radius=8)

        for idx, key in enumerate(BALL_ORDER):
            r = pygame.Rect(x0 + idx * (card_w + gap), y0, card_w, card_h)
            is_sel = key == active_key
            bg = (26, 48, 82, 235) if is_sel else (12, 18, 32, 205)
            bdr = (*BALL_SPECS[key].glow_color, 245) if is_sel else (55, 85, 130, 120)
            draw_glass_panel(screen, r, bg, bdr, radius=9)

            icon = self.mini_icons[key]
            screen.blit(icon, icon.get_rect(center=(r.centerx, r.y + 22)))
            tag = f_num.render(f"[{idx + 1}]", True, COL_GOLD if is_sel else COL_TEXT_DIM)
            screen.blit(tag, tag.get_rect(centerx=r.centerx, bottom=r.bottom - 3))
            hitboxes.append((r, key))

        # Active ball material caption right inside glass pill
        spec = BALL_SPECS[active_key]
        title = spec.name_vn if lang == "VN" else spec.name_en
        desc = spec.desc_vn if lang == "VN" else spec.desc_en
        f_b = self.fonts.get("bold", 12)
        f_r = self.fonts.get("regular", 11)
        t_surf = f_b.render(f"{title}  |  {spec.mass:.2f} kg  |  COR e={spec.restitution:.2f}", True, spec.glow_color)
        d_surf = f_r.render(desc, True, COL_TEXT)
        screen.blit(t_surf, t_surf.get_rect(centerx=cap_rect.centerx, y=cap_rect.y + 4))
        screen.blit(d_surf, d_surf.get_rect(centerx=cap_rect.centerx, y=cap_rect.y + 20))
        return hitboxes

    def draw_telemetry_panel(self, screen: pygame.Surface, world: PhysicsWorld, fps: float, lang: str) -> None:
        panel = pygame.Rect(24, 112, 296, 218)
        draw_glass_panel(screen, panel)
        f_title = self.fonts.get("bold", 12)
        f_mono = self.fonts.get("mono", 12)

        hdr = f_title.render(STRINGS[lang]["telemetry"], True, COL_ACCENT)
        screen.blit(hdr, (panel.x + 12, panel.y + 8))

        # Oscilloscope chart box
        chart = pygame.Rect(panel.x + 12, panel.y + 30, panel.width - 24, 78)
        pygame.draw.rect(screen, (6, 10, 18), chart, border_radius=6)
        pygame.draw.rect(screen, (40, 72, 115), chart, 1, border_radius=6)

        tot_hist = list(world.telemetry_history["total"])
        ke_hist = list(world.telemetry_history["ke"])
        pe_hist = list(world.telemetry_history["pe"])
        peak = max(12.0, max(tot_hist) if tot_hist else 12.0)

        for series, col in [(pe_hist, COL_GOLD), (ke_hist, COL_ACCENT), (tot_hist, COL_EMERALD)]:
            if len(series) >= 2:
                pts = [
                    (
                        chart.x + (i / (len(series) - 1)) * chart.width,
                        chart.bottom - 4 - min(1.0, val / peak) * (chart.height - 8),
                    )
                    for i, val in enumerate(series)
                ]
                pygame.draw.aalines(screen, col, False, pts)

        b = world.primary_ball
        if b is not None:
            spd_ms = math.hypot(b.vx, b.vy) / PIXELS_PER_METER
            spd_kmh = spd_ms * 3.6
            rpm = b.omega_z * 9.5493
            wind_ms = world.global_wind_vx / PIXELS_PER_METER
            lines = [
                (f"Vận tốc / Speed : {spd_kmh:6.1f} km/h ({spd_ms:4.1f} m/s)", COL_TEXT),
                (f"Tốc độ xoáy     : {rpm:+6.0f} RPM", COL_ACCENT_ALT),
                (f"Lực Magnus/Cản  : {b.last_magnus_n:5.2f} N / {b.last_drag_n:5.2f} N", COL_ACCENT),
                (f"Năng lượng E_k  : {ke_hist[-1]:5.1f} J | E_p: {pe_hist[-1]:5.1f} J", COL_EMERALD),
                (f"Trọng trường / G: {world.gravity_m:4.2f} m/s² | {b.last_g_force:4.1f} G", COL_GOLD),
                (f"Gió: {wind_ms:+4.1f} m/s | Bóng: {len(world.balls)} | {fps:4.0f} FPS", COL_TEXT_DIM),
            ]
            for i, (txt, col) in enumerate(lines):
                s = f_mono.render(txt, True, col)
                screen.blit(s, (panel.x + 12, chart.bottom + 8 + i * 16))

            # Draw Live Physical Force Vectors directly on the Primary Ball!
            bx, by = int(b.x), int(b.y)
            if spd_ms > 0.4:
                # Velocity vector (Cyan)
                vx_end = (bx + int(b.vx * 0.11), by + int(b.vy * 0.11))
                pygame.draw.line(screen, COL_ACCENT, (bx, by), vx_end, 2)
                pygame.draw.circle(screen, COL_ACCENT, vx_end, 4)

                # Magnus Force vector perpendicular to velocity (Magenta)
                if abs(b.omega_z) > 1.5:
                    mx = int(-b.vy * b.omega_z * 0.0032)
                    my = int(b.vx * b.omega_z * 0.0032)
                    pygame.draw.line(screen, COL_ACCENT_ALT, (bx, by), (bx + mx, by + my), 2)
                    pygame.draw.circle(screen, COL_ACCENT_ALT, (bx + mx, by + my), 4)

    def draw_sandbox_toolbar(self, screen: pygame.Surface, preset_idx: int, lang: str) -> List[Tuple[pygame.Rect, str]]:
        hitboxes: List[Tuple[pygame.Rect, str]] = []
        f_btn = self.fonts.get("bold", 12)
        bw, bh, gap = 108, 32, 6
        total_w = len(self.SANDBOX_TOOLS) * bw + (len(self.SANDBOX_TOOLS) - 1) * gap
        x0 = (SCREEN_W - total_w) // 2
        y0 = 66

        for idx, (t_id, vn_lbl, en_lbl) in enumerate(self.SANDBOX_TOOLS):
            r = pygame.Rect(x0 + idx * (bw + gap), y0, bw, bh)
            active = self.sandbox_tool == t_id
            bg = (0, 145, 195, 225) if active else (16, 24, 44, 210)
            bdr = (120, 240, 255, 255) if active else COL_PANEL_BORDER
            draw_glass_panel(screen, r, bg, bdr, radius=8)
            txt = vn_lbl if lang == "VN" else en_lbl
            if t_id == "planet":
                p = ENV_PRESETS[preset_idx % len(ENV_PRESETS)]
                txt = (p.name_vn if lang == "VN" else p.name_en).split(" (")[0] + " [G]"
            lbl = f_btn.render(txt, True, (255, 255, 255) if active else COL_TEXT)
            screen.blit(lbl, lbl.get_rect(center=r.center))
            hitboxes.append((r, t_id))
        return hitboxes

    def draw_replay_overlay(self, screen: pygame.Surface, progress: float, lang: str) -> None:
        # Broadcast cinema letterbox bars & REC indicator
        pygame.draw.rect(screen, (4, 6, 12), (0, 0, SCREEN_W, 44))
        pygame.draw.rect(screen, (4, 6, 12), (0, SCREEN_H - 44, SCREEN_W, 44))
        f_b = self.fonts.get("bold", 16)
        txt = f_b.render(STRINGS[lang]["replay_active"], True, COL_GOLD)
        screen.blit(txt, txt.get_rect(center=(SCREEN_W // 2, 22)))

        # Progress scrub bar
        bar_bg = pygame.Rect(SCREEN_W // 2 - 220, SCREEN_H - 26, 440, 8)
        pygame.draw.rect(screen, (35, 50, 75), bar_bg, border_radius=4)
        fill = pygame.Rect(bar_bg.x, bar_bg.y, int(bar_bg.width * np.clip(progress, 0.0, 1.0)), 8)
        pygame.draw.rect(screen, COL_ACCENT_ALT, fill, border_radius=4)
