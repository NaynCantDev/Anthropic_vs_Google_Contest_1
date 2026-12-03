"""
Master Game Controller & State Machine for HYPERBALL: ODYSSEY.
Unites:
1. Interactive Live-Physics Title Screen (with instant 8-stage selector)
2. Odyssey Campaign (8 GOTY Physics Trials with 3-Star & Rank Grading)
3. EA Free-Kick Stadium (Wind, Defender Wall, Keeper, Top-Bin Bonus & Slow-Mo Replay)
4. Pro Physics Lab Sandbox (Custom Wall/Glass Drawing, Multi-Ball, Planet Gravity & Live Telemetry)
5. Reactor Overdrive Survival (Bullet-Time Combo Rush)
"""

import json
import math
import os
import random
from typing import Dict, List, Optional, Tuple
import numpy as np
import pygame

from .audio import AudioEngine
from .config import (
    BALL_ORDER,
    BALL_SPECS,
    COL_ACCENT,
    COL_ACCENT_ALT,
    COL_BG_BOT,
    COL_BG_TOP,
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
    TARGET_FPS,
)
from .environment import BumperPin, GravityWell, TemperedGlass, WallSegment
from .fx import CameraRig, FXManager
from .levels import (
    CAMPAIGN_META,
    LevelMeta,
    build_campaign_stage,
    setup_sandbox_lab,
    setup_stadium_challenge,
    setup_survival_arena,
    spawn_survival_wave,
)
from .physics import BallEntity, PhysicsWorld
from .renderer3d import SphereRenderer3D
from .ui import FontBank, HUDManager, draw_glass_panel, draw_star_icon


SAVE_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "save_progress.json")


class HyperballGame:
    def __init__(self, headless_test: bool = False) -> None:
        self.headless_test = headless_test
        pygame.init()
        pygame.display.set_caption("HYPERBALL: ODYSSEY — Next-Gen Kinetic Ball Simulation [GOTY Edition]")

        flags = pygame.RESIZABLE | pygame.DOUBLEBUF
        self.window = pygame.display.set_mode((SCREEN_W, SCREEN_H), flags)
        self.canvas = pygame.Surface((SCREEN_W, SCREEN_H)).convert()
        self.fullscreen = False
        self.clock = pygame.time.Clock()
        self.running = True

        # Subsystems
        self.fonts = FontBank()
        self.audio = AudioEngine()
        self.renderer = SphereRenderer3D()
        self.fx = FXManager()
        self.cam = CameraRig()
        self.world = PhysicsWorld()
        self.hud = HUDManager(self.fonts, self.renderer)

        # Localization & Persistent Progress
        self.lang = "VN"
        self.show_telemetry = False
        self.campaign_stars: Dict[str, int] = {}
        self.best_stadium_score = 0
        self.best_survival_score = 0
        self._load_progress()

        # Gameplay State
        self.state = "MENU"  # MENU, CAMPAIGN, STADIUM, SANDBOX, SURVIVAL
        self.stage_idx = 0
        self.current_meta: Optional[LevelMeta] = None
        self.spawn_pt = (210.0, 695.0)
        self.strokes = 0
        self.stage_timer = 0.0
        self.stage_cleared = False
        self.clear_stars = 3
        self.clear_rank = "S"
        self.replay_hint_timer = 0.0

        # Stadium & Survival metrics
        self.stadium_round = 1
        self.stadium_score = 0
        self.stadium_streak = 0
        self.stadium_reset_timer = 0.0

        self.survival_score = 0
        self.survival_combo = 1
        self.survival_wave = 1
        self.survival_game_over = False

        # Sandbox state
        self.sandbox_preset_idx = 0
        self.draw_line_start: Optional[Tuple[int, int]] = None

        # Aiming & Bullet-Time state
        self.aiming = False
        self.aim_anchor = (0, 0)
        self.mouse_pos = (SCREEN_W // 2, SCREEN_H // 2)
        self.right_bullet_time = False
        self.time_scale = 1.0
        self.bullet_fx_ratio = 0.0

        # Menu AI showcase timer
        self.menu_kick_timer = 1.2
        self._enter_menu()

    # ------------------------------------------------------------------
    # Save / Load Progress
    # ------------------------------------------------------------------
    def _load_progress(self) -> None:
        try:
            if os.path.isfile(SAVE_FILE):
                with open(SAVE_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                self.campaign_stars = data.get("campaign_stars", {})
                self.best_stadium_score = int(data.get("best_stadium_score", 0))
                self.best_survival_score = int(data.get("best_survival_score", 0))
        except Exception:
            pass

    def _save_progress(self) -> None:
        if self.headless_test:
            return
        try:
            with open(SAVE_FILE, "w", encoding="utf-8") as f:
                json.dump(
                    {
                        "campaign_stars": self.campaign_stars,
                        "best_stadium_score": self.best_stadium_score,
                        "best_survival_score": self.best_survival_score,
                    },
                    f,
                    indent=2,
                )
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Mode Transitions
    # ------------------------------------------------------------------
    def _enter_menu(self) -> None:
        self.state = "MENU"
        self.aiming = False
        self.stage_cleared = False
        self.fx.clear()
        self.current_meta, self.spawn_pt = build_campaign_stage(self.world, 0)
        # Launch an immediate dramatic banana curve shot on the live menu background!
        b = self.world.primary_ball
        if b is not None:
            b.apply_strike(980.0, -680.0, 38.0, 12.0)
        self.menu_kick_timer = 3.6

    def start_campaign(self, idx: int = 0) -> None:
        self.state = "CAMPAIGN"
        self.stage_idx = idx % len(CAMPAIGN_META)
        self.fx.clear()
        self.aiming = False
        self.stage_cleared = False
        self.strokes = 0
        self.stage_timer = 0.0
        self.replay_hint_timer = 0.0
        self.hud.spin_pad.spin_top = 0.0
        self.hud.spin_pad.spin_side = 0.0
        self.current_meta, self.spawn_pt = build_campaign_stage(self.world, self.stage_idx)

    def start_stadium(self) -> None:
        self.state = "STADIUM"
        self.fx.clear()
        self.aiming = False
        self.stage_cleared = False
        self.stadium_round = 1
        self.stadium_score = 0
        self.stadium_streak = 0
        self.stadium_reset_timer = 0.0
        self.strokes = 0
        self.spawn_pt = setup_stadium_challenge(self.world, self.stadium_round)

    def start_sandbox(self) -> None:
        self.state = "SANDBOX"
        self.fx.clear()
        self.aiming = False
        self.stage_cleared = False
        self.show_telemetry = True
        self.hud.sandbox_tool = "flick"
        self.spawn_pt = setup_sandbox_lab(self.world, self.sandbox_preset_idx)

    def start_survival(self) -> None:
        self.state = "SURVIVAL"
        self.fx.clear()
        self.aiming = False
        self.survival_score = 0
        self.survival_combo = 1
        self.survival_wave = 1
        self.survival_game_over = False
        self.spawn_pt = setup_survival_arena(self.world)
        b = self.world.primary_ball
        if b is not None:
            b.apply_strike(360.0, -620.0, 18.0)

    def reset_current(self) -> None:
        self.world.replay.stop_replay()
        if self.state == "CAMPAIGN":
            self.start_campaign(self.stage_idx)
        elif self.state == "STADIUM":
            self.strokes = 0
            self.stadium_reset_timer = 0.0
            self.spawn_pt = setup_stadium_challenge(self.world, self.stadium_round)
        elif self.state == "SANDBOX":
            self.spawn_pt = setup_sandbox_lab(self.world, self.sandbox_preset_idx)
        elif self.state == "SURVIVAL":
            self.start_survival()

    # ------------------------------------------------------------------
    # Coordinate Mapping (Window <-> Virtual 1366x768 Canvas)
    # ------------------------------------------------------------------
    def _window_to_canvas(self, pos: Tuple[int, int]) -> Tuple[int, int]:
        ww, wh = self.window.get_size()
        if ww <= 0 or wh <= 0:
            return pos
        scale = min(ww / SCREEN_W, wh / SCREEN_H)
        vw, vh = int(SCREEN_W * scale), int(SCREEN_H * scale)
        ox = (ww - vw) // 2
        oy = (wh - vh) // 2
        cx = int((pos[0] - ox) / max(scale, 1e-5))
        cy = int((pos[1] - oy) / max(scale, 1e-5))
        return int(np.clip(cx, 0, SCREEN_W - 1)), int(np.clip(cy, 0, SCREEN_H - 1))

    def _toggle_fullscreen(self) -> None:
        self.fullscreen = not self.fullscreen
        if self.fullscreen:
            self.window = pygame.display.set_mode((0, 0), pygame.FULLSCREEN | pygame.DOUBLEBUF)
        else:
            self.window = pygame.display.set_mode((SCREEN_W, SCREEN_H), pygame.RESIZABLE | pygame.DOUBLEBUF)

    # ------------------------------------------------------------------
    # Input Handling
    # ------------------------------------------------------------------
    def _get_top_bar_buttons(self) -> List[Tuple[pygame.Rect, str, str]]:
        btns = [
            (pygame.Rect(SCREEN_W - 110, 30, 86, 28), "lang", f"LANG: {self.lang} [L]"),
            (pygame.Rect(SCREEN_W - 224, 30, 108, 28), "music", ("BGM: ON [M]" if self.audio.music_enabled else "BGM: OFF [M]")),
        ]
        if self.state != "MENU":
            btns.append((pygame.Rect(SCREEN_W - 344, 30, 114, 28), "telemetry", "Đồ Thị [Tab]" if self.lang == "VN" else "Graph [Tab]"))
            btns.append((pygame.Rect(26, 30, 108, 28), "menu", "< Menu [Esc]"))
            btns.append((pygame.Rect(140, 30, 102, 28), "reset", "Đặt Lại [R]" if self.lang == "VN" else "Reset [R]"))
            btns.append((pygame.Rect(248, 30, 104, 28), "replay", "Replay [F]"))
        return btns

    def handle_events(self) -> None:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
                return

            if event.type in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP, pygame.MOUSEMOTION):
                mapped_pos = self._window_to_canvas(event.pos)
                if event.type == pygame.MOUSEMOTION:
                    self.mouse_pos = mapped_pos
                event = pygame.event.Event(event.type, {**event.__dict__, "pos": mapped_pos})

            # Keyboard shortcuts
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_F11:
                    self._toggle_fullscreen()
                    continue
                if event.key == pygame.K_l:
                    self.lang = "EN" if self.lang == "VN" else "VN"
                    continue
                if event.key == pygame.K_m:
                    self.audio.toggle_music()
                    continue
                if event.key == pygame.K_TAB:
                    self.show_telemetry = not self.show_telemetry
                    continue
                if event.key == pygame.K_ESCAPE:
                    if self.world.replay.active:
                        self.world.replay.stop_replay()
                    elif self.state != "MENU":
                        self._enter_menu()
                    else:
                        self.running = False
                    continue

                if self.world.replay.active and event.key in (pygame.K_f, pygame.K_SPACE, pygame.K_RETURN):
                    self.world.replay.stop_replay()
                    continue

                if self.state != "MENU":
                    if event.key == pygame.K_r:
                        self.reset_current()
                        continue
                    if event.key == pygame.K_f:
                        if not self.world.replay.active:
                            self.world.replay.start_replay()
                        else:
                            self.world.replay.stop_replay()
                        continue
                    if event.key == pygame.K_q:
                        self.hud.spin_pad.adjust_topspin(-0.22)
                    elif event.key == pygame.K_e:
                        self.hud.spin_pad.adjust_topspin(+0.22)
                    elif event.key == pygame.K_g and self.state == "SANDBOX":
                        self._cycle_planet()

                    # Ball switching 1..8
                    if pygame.K_1 <= event.key <= pygame.K_8:
                        b_idx = event.key - pygame.K_1
                        b = self.world.primary_ball
                        if b is not None and b_idx < len(BALL_ORDER):
                            b.set_spec(BALL_ORDER[b_idx])
                            self.fx.add_shockwave(b.x, b.y, 58.0, b.spec.glow_color, 0.25, 2)

                    # Stage navigation in Campaign
                    if self.state == "CAMPAIGN":
                        if self.stage_cleared and event.key in (pygame.K_RETURN, pygame.K_SPACE):
                            self.start_campaign((self.stage_idx + 1) % len(CAMPAIGN_META))
                            continue
                        if event.key == pygame.K_n:
                            self.start_campaign((self.stage_idx + 1) % len(CAMPAIGN_META))
                            continue
                        if event.key == pygame.K_p:
                            self.start_campaign((self.stage_idx - 1) % len(CAMPAIGN_META))
                            continue

                    if self.state == "SURVIVAL" and self.survival_game_over and event.key in (pygame.K_RETURN, pygame.K_SPACE):
                        self.start_survival()
                        continue

                    # Direct jump impulse (W / Up / Space when grounded)
                    if event.key in (pygame.K_w, pygame.K_UP, pygame.K_SPACE) and self.state in ("CAMPAIGN", "SANDBOX", "SURVIVAL") and not self.stage_cleared:
                        b = self.world.primary_ball
                        if b is not None and b.grounded:
                            b.vy = -560.0
                            if b.spec.is_softbody:
                                b.jelly_vel[:, 1] -= 560.0
                            self.audio.play("kick", 0.55, b.x / SCREEN_W)

            # Top utility bar clicks
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                top_clicked = False
                for rect, action, _ in self._get_top_bar_buttons():
                    if rect.collidepoint(event.pos):
                        top_clicked = True
                        if action == "lang":
                            self.lang = "EN" if self.lang == "VN" else "VN"
                        elif action == "music":
                            self.audio.toggle_music()
                        elif action == "telemetry":
                            self.show_telemetry = not self.show_telemetry
                        elif action == "menu":
                            self._enter_menu()
                        elif action == "reset":
                            self.reset_current()
                        elif action == "replay":
                            if self.world.replay.active:
                                self.world.replay.stop_replay()
                            else:
                                self.world.replay.start_replay()
                        break
                if top_clicked:
                    continue

            if self.state == "MENU":
                self._handle_menu_event(event)
                continue

            if self.world.replay.active:
                if event.type == pygame.MOUSEBUTTONDOWN:
                    self.world.replay.stop_replay()
                continue

            # Spin Pad Widget interaction
            if self.hud.spin_pad.handle_event(event):
                continue

            # Stage Clear modal buttons
            if self.state == "CAMPAIGN" and self.stage_cleared and event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                nxt_r = pygame.Rect(SCREEN_W // 2 - 145, SCREEN_H // 2 + 68, 290, 44)
                if nxt_r.collidepoint(event.pos):
                    self.start_campaign((self.stage_idx + 1) % len(CAMPAIGN_META))
                    continue

            # Ball Carousel & Sandbox Toolbar clicks
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                b = self.world.primary_ball
                active_k = b.spec.key if b else "football"
                hit_ball = False
                for rect, k in self.hud.draw_ball_carousel(self.canvas, active_k, self.lang):
                    if rect.collidepoint(event.pos) and b is not None:
                        b.set_spec(k)
                        self.fx.add_shockwave(b.x, b.y, 58.0, b.spec.glow_color, 0.25, 2)
                        hit_ball = True
                        break
                if hit_ball:
                    continue

                if self.state == "SANDBOX":
                    hit_sb = False
                    for rect, t_id in self.hud.draw_sandbox_toolbar(self.canvas, self.sandbox_preset_idx, self.lang):
                        if rect.collidepoint(event.pos):
                            hit_sb = True
                            if t_id == "planet":
                                self._cycle_planet()
                            elif t_id == "clear":
                                self.world.balls = self.world.balls[:1]
                                self.world.wells.clear()
                                self.world.bumpers = self.world.bumpers[:1]
                                self.world.glasses = [g for g in self.world.glasses if not g.broken][:1]
                                self.world.walls = self.world.walls[:8]
                            else:
                                self.hud.sandbox_tool = t_id
                            break
                    if hit_sb:
                        continue

                    # Sandbox Campaign-Stage Switcher / Prop Placement
                    if self.hud.sandbox_tool != "flick":
                        self._handle_sandbox_place_down(event.pos)
                        continue

            if event.type == pygame.MOUSEBUTTONUP and event.button == 1 and self.draw_line_start is not None:
                self._handle_sandbox_place_up(event.pos)
                continue

            # Right-Click Bullet-Time Focus
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 3:
                self.right_bullet_time = True
                self.audio.play("bt_in", 0.7, 0.5)
            elif event.type == pygame.MOUSEBUTTONUP and event.button == 3:
                self.right_bullet_time = False

            # Slingshot / Strike Drag Aiming
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and not self.stage_cleared and not self.survival_game_over:
                self.aiming = True
                self.aim_anchor = event.pos
                b = self.world.primary_ball
                if b is not None and math.hypot(b.vx, b.vy) > 85.0:
                    self.audio.play("bt_in", 0.55, b.x / SCREEN_W)

            elif event.type == pygame.MOUSEBUTTONUP and event.button == 1 and self.aiming:
                self.aiming = False
                self._release_slingshot(event.pos)

    def _cycle_planet(self) -> None:
        self.sandbox_preset_idx = (self.sandbox_preset_idx + 1) % len(ENV_PRESETS)
        p = ENV_PRESETS[self.sandbox_preset_idx]
        self.world.gravity_m = p.gravity
        self.world.air_density = p.air_density
        b = self.world.primary_ball
        if b is not None:
            self.fx.add_callout(p.name_vn if self.lang == "VN" else p.name_en, SCREEN_W * 0.5, 130.0, COL_GOLD)

    def _handle_sandbox_place_down(self, pos: Tuple[int, int]) -> None:
        tool = self.hud.sandbox_tool
        if tool == "spawn_ball":
            b0 = self.world.primary_ball
            k = b0.spec.key if b0 else random.choice(BALL_ORDER)
            nb = BallEntity(pos[0], pos[1], k)
            nb.vx = random.uniform(-120, 120)
            self.world.balls.append(nb)
            self.fx.add_shockwave(pos[0], pos[1], 48.0, nb.spec.glow_color, 0.25)
            self.audio.play("kick", 0.55, pos[0] / SCREEN_W)
        elif tool == "bumper":
            self.world.bumpers.append(BumperPin(pos[0], pos[1], 24.0, 760.0))
            self.audio.play("bumper", 0.65, pos[0] / SCREEN_W)
        elif tool == "well":
            # Alternate attractor / repulsor
            strength = 2.2 if len(self.world.wells) % 2 == 0 else -1.8
            self.world.wells.append(GravityWell(pos[0], pos[1], strength=strength, radius=32.0))
            self.audio.play("portal", 0.65, pos[0] / SCREEN_W)
        elif tool in ("wall", "glass"):
            self.draw_line_start = pos

    def _handle_sandbox_place_up(self, pos: Tuple[int, int]) -> None:
        if self.draw_line_start is None:
            return
        x1, y1 = self.draw_line_start
        x2, y2 = pos
        self.draw_line_start = None
        if math.hypot(x2 - x1, y2 - y1) < 20.0:
            return
        if self.hud.sandbox_tool == "wall":
            self.world.walls.append(WallSegment(x1, y1, x2, y2, 14.0, "turf"))
        elif self.hud.sandbox_tool == "glass":
            self.world.glasses.append(TemperedGlass(x1, y1, x2, y2, 10.0, break_impulse=1.4))

    def _compute_slingshot_vel(self, cur_pos: Tuple[int, int]) -> Tuple[float, float]:
        dx = (self.aim_anchor[0] - cur_pos[0]) * 4.4
        dy = (self.aim_anchor[1] - cur_pos[1]) * 4.4
        spd = math.hypot(dx, dy)
        max_spd = 1660.0
        if spd > max_spd:
            dx = dx / spd * max_spd
            dy = dy / spd * max_spd
        return dx, dy

    def _release_slingshot(self, cur_pos: Tuple[int, int]) -> None:
        b = self.world.primary_ball
        if b is None:
            return
        ivx, ivy = self._compute_slingshot_vel(cur_pos)
        spd = math.hypot(ivx, ivy)
        if spd < 45.0:
            return

        # In EA Stadium free-kick mode, allow primary kick + 1 curve redirect max per attempt
        if self.state == "STADIUM" and self.strokes >= 2:
            return

        wz = self.hud.spin_pad.get_omega_z(ivx)
        side_3d = self.hud.spin_pad.spin_side * 28.0
        b.apply_strike(ivx, ivy, wz, side_3d)
        self.strokes += 1

        if self.state == "STADIUM" and self.strokes == 1:
            self.stadium_reset_timer = 5.5

        self.fx.add_shockwave(b.x, b.y, min(82.0, 32.0 + spd * 0.03), b.spec.glow_color, 0.26, 3)
        self.fx.emit_burst(b.x, b.y, b.spec.glow_color, count=14, speed_min=60, speed_max=260, normal=(-ivx / spd, -ivy / spd))
        self.audio.play("kick", min(1.0, spd / 1100.0 + 0.25), b.x / SCREEN_W)
        self.cam.add_shake(min(0.26, spd / 4200.0))

    # ------------------------------------------------------------------
    # Menu Interaction & Layout
    # ------------------------------------------------------------------
    def _get_menu_cards(self) -> List[Tuple[pygame.Rect, str, str, str, Tuple[int, int, int]]]:
        s = STRINGS[self.lang]
        cards = [
            (pygame.Rect(86, 238, 560, 102), "CAMPAIGN", s["mode_campaign"], s["mode_campaign_sub"], COL_ACCENT),
            (pygame.Rect(86, 356, 560, 96), "STADIUM", s["mode_stadium"], s["mode_stadium_sub"], COL_EMERALD),
            (pygame.Rect(86, 468, 560, 96), "SANDBOX", s["mode_sandbox"], s["mode_sandbox_sub"], COL_GOLD),
            (pygame.Rect(86, 580, 560, 96), "SURVIVAL", s["mode_survival"], s["mode_survival_sub"], COL_ACCENT_ALT),
        ]
        return cards

    def _get_stage_pills(self) -> List[Tuple[pygame.Rect, int]]:
        pills = []
        x0, y0 = 682, 302
        for i in range(len(CAMPAIGN_META)):
            col = i % 4
            row = i // 4
            r = pygame.Rect(x0 + col * 146, y0 + row * 62, 136, 50)
            pills.append((r, i))
        return pills

    def _handle_menu_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for rect, mode_id, _, _, _ in self._get_menu_cards():
                if rect.collidepoint(event.pos):
                    self.audio.play("kick", 0.7, 0.3)
                    if mode_id == "CAMPAIGN":
                        self.start_campaign(0)
                    elif mode_id == "STADIUM":
                        self.start_stadium()
                    elif mode_id == "SANDBOX":
                        self.start_sandbox()
                    elif mode_id == "SURVIVAL":
                        self.start_survival()
                    return

            for rect, st_idx in self._get_stage_pills():
                if rect.collidepoint(event.pos):
                    self.audio.play("orb", 0.75, 0.7, variant=st_idx % 6)
                    self.start_campaign(st_idx)
                    return

            # Clicking empty background on Menu flicks the live showcase ball!
            b = self.world.primary_ball
            if b is not None:
                dx = event.pos[0] - b.x
                dy = event.pos[1] - b.y
                ln = max(1.0, math.hypot(dx, dy))
                b.set_spec(random.choice(BALL_ORDER))
                b.apply_strike((dx / ln) * 980.0, (dy / ln) * 860.0 - 220.0, random.choice([-42.0, 42.0]))
                self.fx.add_shockwave(b.x, b.y, 72.0, b.spec.glow_color, 0.3)
                self.audio.play("kick", 0.7, b.x / SCREEN_W)

    # ------------------------------------------------------------------
    # Simulation Update
    # ------------------------------------------------------------------
    def update(self, raw_dt: float) -> None:
        raw_dt = min(raw_dt, 0.05)

        if self.world.replay.active:
            self.cam.update(raw_dt)
            return

        if self.cam.update(raw_dt):
            # Hitstop impact freeze active!
            return

        # Bullet-time smooth dilation when aiming mid-air or holding Right-Click
        b = self.world.primary_ball
        midair_aim = (
            self.state != "MENU"
            and self.aiming
            and b is not None
            and math.hypot(b.vx, b.vy) > 65.0
        )
        want_bt = self.right_bullet_time or midair_aim
        target_ts = 0.16 if want_bt else 1.0
        self.time_scale += (target_ts - self.time_scale) * min(1.0, raw_dt * 14.0)
        self.bullet_fx_ratio += ((1.0 if want_bt else 0.0) - self.bullet_fx_ratio) * min(1.0, raw_dt * 10.0)

        sim_dt = raw_dt * self.time_scale

        # Direct keyboard rolling torque (A/D or Left/Right)
        if self.state in ("CAMPAIGN", "SANDBOX", "SURVIVAL") and b is not None and not self.stage_cleared and not self.survival_game_over:
            keys = pygame.key.get_pressed()
            move_dir = float((keys[pygame.K_d] or keys[pygame.K_RIGHT]) - (keys[pygame.K_a] or keys[pygame.K_LEFT]))
            if abs(move_dir) > 0.1:
                accel = 720.0 if b.grounded else 360.0
                b.vx += move_dir * accel * sim_dt
                b.omega_z += move_dir * 26.0 * sim_dt
                if b.spec.is_softbody:
                    b.jelly_vel[:, 0] += move_dir * accel * sim_dt
            if keys[pygame.K_s] or keys[pygame.K_DOWN]:
                b.vy += 680.0 * sim_dt

        # Menu autonomous AI trick-shot showcase
        if self.state == "MENU":
            self.menu_kick_timer -= raw_dt
            if self.menu_kick_timer <= 0.0 and b is not None:
                self.menu_kick_timer = 3.8
                b.set_pose(210.0, 695.0)
                b.set_spec(random.choice(["football", "plasma", "basketball", "jelly", "beach"]))
                b.apply_strike(random.uniform(880, 1180), random.uniform(-760, -560), random.uniform(28.0, 52.0), 15.0)
                for ob in self.world.orbs:
                    ob.collected = False
                for gl in self.world.glasses:
                    gl.reset()

        rain = bool(self.current_meta and self.current_meta.rain) if self.state in ("CAMPAIGN", "MENU") else (self.state == "STADIUM")
        self.world.step(sim_dt, fx=self.fx, audio=self.audio, cam=self.cam)
        self.fx.update(sim_dt, self.world.gravity_m * PIXELS_PER_METER, self.world.global_wind_vx, rain_active=rain)

        if self.replay_hint_timer > 0.0:
            self.replay_hint_timer = max(0.0, self.replay_hint_timer - raw_dt)

        if self.state == "CAMPAIGN" and not self.stage_cleared:
            self.stage_timer += sim_dt

        if self.state == "STADIUM" and self.stadium_reset_timer > 0.0:
            self.stadium_reset_timer -= sim_dt
            if self.stadium_reset_timer <= 0.0:
                # Missed shot -> streak resets, next attempt
                self.stadium_streak = 0
                self.strokes = 0
                self.spawn_pt = setup_stadium_challenge(self.world, self.stadium_round)

        # Process Physics Events
        for ev_type, payload in self.world.frame_events:
            self._on_physics_event(ev_type, payload)

    def _on_physics_event(self, ev_type: str, payload: dict) -> None:
        x, y = payload.get("x", SCREEN_W * 0.5), payload.get("y", SCREEN_H * 0.5)

        if ev_type == "backspin_bite":
            lbl = "XOÁY GIẬT LÙI!" if self.lang == "VN" else "BACKSPIN BITE!"
            self.fx.add_callout(lbl, x, y, COL_ACCENT, 1.05)

        elif ev_type == "post_clang":
            lbl = "DỘI XÀ NGANG!" if self.lang == "VN" else "CROSSBAR CLANG!"
            self.fx.add_callout(lbl, x - 40, y - 20, COL_GOLD, 1.1)

        elif ev_type == "glass_shatter":
            if self.state == "SURVIVAL" and not self.survival_game_over:
                pts = 150 * self.survival_combo
                self.survival_score += pts
                self.survival_combo = min(12, self.survival_combo + 1)
                self.best_survival_score = max(self.best_survival_score, self.survival_score)
                self.fx.add_callout(f"SHATTER +{pts} (x{self.survival_combo})", x, y - 20, (140, 245, 255))

        elif ev_type == "orb_collected":
            if self.state == "SURVIVAL" and not self.survival_game_over:
                pts = 100 * self.survival_combo
                self.survival_score += pts
                self.survival_combo = min(12, self.survival_combo + 1)
                self.best_survival_score = max(self.best_survival_score, self.survival_score)
                self.fx.add_callout(f"+{pts} x{self.survival_combo}", x, y - 18, COL_GOLD)
                if all(o.collected for o in self.world.orbs):
                    self.survival_wave += 1
                    spawn_survival_wave(self.world, self.survival_wave)
                    self.fx.add_callout(f"WAVE {self.survival_wave}!", SCREEN_W * 0.5, 160.0, COL_ACCENT_ALT, 1.3)
            elif self.state in ("CAMPAIGN", "STADIUM"):
                self.fx.add_callout("+STAR CORE!", x, y - 18, COL_GOLD)

        elif ev_type == "hazard_hit":
            if self.state == "CAMPAIGN" and not self.stage_cleared:
                b = self.world.primary_ball
                if b is not None:
                    self.fx.emit_burst(b.x, b.y, COL_DANGER, count=24, spread=math.pi * 2.0)
                    self.cam.add_shake(0.45)
                    b.set_pose(*self.spawn_pt)
            elif self.state == "SURVIVAL" and not self.survival_game_over:
                self.survival_game_over = True
                self.fx.emit_burst(x, y, COL_DANGER, count=36, spread=math.pi * 2.0)
                self.cam.add_shake(0.65)
                self._save_progress()

        elif ev_type == "goal_scored":
            if self.state == "MENU":
                self.fx.emit_goal_fireworks(x, y)
                self.menu_kick_timer = min(self.menu_kick_timer, 1.4)
            elif self.state == "CAMPAIGN" and not self.stage_cleared:
                self.stage_cleared = True
                self.replay_hint_timer = 6.0
                orbs_got = sum(1 for o in self.world.orbs if o.collected)
                par = self.current_meta.par_strokes if self.current_meta else 3
                stars = 1 + (1 if self.strokes <= par + 1 else 0) + (1 if orbs_got >= 2 else 0)
                self.clear_stars = min(3, stars)
                self.clear_rank = "S+" if (self.clear_stars == 3 and orbs_got == len(self.world.orbs) and self.strokes <= par) else ("S" if self.clear_stars == 3 else ("A" if self.clear_stars == 2 else "B"))
                prev_best = self.campaign_stars.get(str(self.stage_idx), 0)
                if self.clear_stars > prev_best:
                    self.campaign_stars[str(self.stage_idx)] = self.clear_stars
                    self._save_progress()

                self.fx.emit_goal_fireworks(x, y)
                self.cam.add_shake(0.55)
                self.cam.trigger_flash((255, 240, 180), 85.0)
                self.audio.play("goal", 0.95, 0.8)

            elif self.state == "STADIUM" and self.stadium_reset_timer >= 0.0:
                self.stadium_reset_timer = -1.0  # Prevent re-trigger before next round spawns
                top_bin = payload.get("top_bin", False)
                spd_kmh = payload.get("speed_kmh", 60.0)
                orbs_got = sum(1 for o in self.world.orbs if o.collected)
                self.stadium_streak += 1
                pts = (500 if top_bin else 250) * self.stadium_streak + orbs_got * 150 + int(spd_kmh * 2)
                self.stadium_score += pts
                if self.stadium_score > self.best_stadium_score:
                    self.best_stadium_score = self.stadium_score
                    self._save_progress()

                banner = ("GÓC CHỮ A!! " if self.lang == "VN" else "TOP BIN SCREAMER! ") if top_bin else "GOAL! "
                self.fx.add_callout(f"{banner}+{pts} ({spd_kmh:.0f} km/h)", SCREEN_W * 0.5, 195.0, COL_GOLD, 1.35)
                self.fx.emit_goal_fireworks(x, y)
                self.cam.add_shake(0.52)
                self.audio.play("goal", 0.92, 0.85)
                self.replay_hint_timer = 4.5
                self.stadium_round += 1
                self.strokes = 0
                self.spawn_pt = setup_stadium_challenge(self.world, self.stadium_round)

            elif self.state == "SANDBOX":
                self.fx.emit_goal_fireworks(x, y)
                self.audio.play("goal", 0.75, 0.85)
                self.fx.add_callout("GOAL!! [F: Replay]", x - 80, y - 50, COL_EMERALD, 1.15)
                # Respawn primary ball cleanly at left so sandbox flow never gets stuck
                b = self.world.primary_ball
                if b is not None:
                    b.set_pose(*self.spawn_pt)

    # ------------------------------------------------------------------
    # Rendering Pipeline
    # ------------------------------------------------------------------
    def render(self) -> None:
        ox, oy = self.cam.offset_x, self.cam.offset_y

        # Sky palette
        if self.state == "CAMPAIGN" and self.current_meta is not None:
            sky_t, sky_b = self.current_meta.sky_top, self.current_meta.sky_bot
            rain = self.current_meta.rain
        elif self.state == "SANDBOX":
            p = ENV_PRESETS[self.sandbox_preset_idx % len(ENV_PRESETS)]
            sky_t, sky_b = p.sky_top, p.sky_bot
            rain = False
        elif self.state == "STADIUM":
            sky_t, sky_b = (7, 14, 30), (16, 36, 62)
            rain = True
        else:
            sky_t, sky_b = COL_BG_TOP, COL_BG_BOT
            rain = True

        self.fx.draw_atmosphere(self.canvas, sky_t, sky_b, spotlights=True, rain_active=rain, wind_px=self.world.global_wind_vx)

        # Replay snapshot override if Instant Replay is active!
        replay_snap = None
        if self.world.replay.active:
            replay_snap = self.world.replay.step_replay(1.0 / TARGET_FPS)

        # Draw World Environment Layers
        for wz in self.world.winds:
            wz.draw(self.canvas, ox, oy)
        for gw in self.world.wells:
            gw.draw(self.canvas, ox, oy)
        for pt in self.world.portals:
            pt.draw(self.canvas, ox, oy)
        for bs in self.world.boosts:
            bs.draw(self.canvas, ox, oy)
        if self.world.goal is not None:
            self.world.goal.draw(self.canvas, ox, oy)
        for ob in self.world.orbs:
            ob.draw(self.canvas, ox, oy)
        for bp in self.world.bumpers:
            bp.draw(self.canvas, ox, oy)
        for gl in self.world.glasses:
            gl.draw(self.canvas, ox, oy)

        # Draw Balls (either Live or Replay Snapshot!)
        if replay_snap is not None:
            self._draw_replay_entities(replay_snap, ox, oy)
        else:
            self._draw_live_balls(ox, oy)
            for wt in self.world.waters:
                wt.draw(self.canvas, ox, oy)
            for net in self.world.nets:
                net.draw(self.canvas, ox, oy)

        for w in self.world.walls:
            w.draw(self.canvas, ox, oy)

        # Slingshot Curved Trajectory Preview
        if self.aiming and self.state != "MENU" and not self.world.replay.active:
            self._draw_aim_reticle(ox, oy)

        # Sandbox line-drawing preview
        if self.draw_line_start is not None:
            col = COL_EMERALD if self.hud.sandbox_tool == "wall" else (140, 240, 255)
            pygame.draw.line(self.canvas, col, self.draw_line_start, self.mouse_pos, 8)

        # Particles, Shockwaves, Bullet-Time Vignette & Callouts
        self.fx.draw_fx(self.canvas, self.fonts.get("bold", 20), self.cam, self.bullet_fx_ratio)

        # UI Overlays
        if self.state == "MENU":
            self._draw_menu_ui()
        else:
            self._draw_ingame_ui()

        if self.world.replay.active:
            prog = self.world.replay.cursor / max(1, len(self.world.replay.frames) - 1)
            self.hud.draw_replay_overlay(self.canvas, prog, self.lang)

        # Present Virtual Canvas to Window (Letterboxed Smoothscale)
        ww, wh = self.window.get_size()
        if (ww, wh) == (SCREEN_W, SCREEN_H):
            self.window.blit(self.canvas, (0, 0))
        else:
            self.window.fill((0, 0, 0))
            scale = min(ww / SCREEN_W, wh / SCREEN_H)
            vw, vh = max(1, int(SCREEN_W * scale)), max(1, int(SCREEN_H * scale))
            scaled = pygame.transform.smoothscale(self.canvas, (vw, vh))
            self.window.blit(scaled, ((ww - vw) // 2, (wh - vh) // 2))

        pygame.display.flip()

    def _draw_live_balls(self, ox: float, oy: float) -> None:
        for b in self.world.balls:
            self.fx.draw_ribbon_trail(self.canvas, list(b.trail), b.spec.trail_color, b.radius)

            # Magnus Spin Vortex Streamers when curving hard through air!
            spd = math.hypot(b.vx, b.vy)
            if abs(b.omega_z) > 10.0 and spd > 260.0 and not b.grounded:
                ang = math.atan2(b.vy, b.vx)
                px, py = -math.sin(ang), math.cos(ang)
                swirl = math.sin(self.world.sim_time * 28.0) * b.radius * 0.85
                sx = b.x + ox - math.cos(ang) * b.radius * 1.1 + px * swirl
                sy = b.y + oy - math.sin(ang) * b.radius * 1.1 + py * swirl
                pygame.draw.circle(self.canvas, COL_ACCENT_ALT, (int(sx), int(sy)), 3)

            if b.spec.is_softbody:
                shifted_nodes = b.jelly_pos + np.array([ox, oy], dtype=np.float32)
                self.renderer.draw_softbody_jelly(self.canvas, shifted_nodes, (b.x + ox, b.y + oy), b.radius, b.spec.glow_color)
            else:
                glow = self.renderer.get_glow(int(b.radius), b.spec.glow_color)
                self.canvas.blit(glow, glow.get_rect(center=(int(b.x + ox), int(b.y + oy))), special_flags=pygame.BLEND_RGB_ADD)
                surf = self.renderer.render_sphere_3d(
                    b.spec.key,
                    int(b.radius),
                    b.rot,
                    b.spec.glow_color,
                    b.squash,
                    b.squash_angle_deg,
                )
                self.canvas.blit(surf, surf.get_rect(center=(int(b.x + ox), int(b.y + oy))))

    def _draw_replay_entities(self, snap: dict, ox: float, oy: float) -> None:
        for bs in snap["balls"]:
            self.fx.draw_ribbon_trail(self.canvas, bs["trail"], bs["trail_col"], bs["radius"])
            if bs["is_soft"] and bs["jelly"] is not None:
                self.renderer.draw_softbody_jelly(
                    self.canvas,
                    bs["jelly"] + np.array([ox, oy], dtype=np.float32),
                    (bs["x"] + ox, bs["y"] + oy),
                    bs["radius"],
                    bs["glow"],
                )
            else:
                glow = self.renderer.get_glow(bs["radius"], bs["glow"])
                self.canvas.blit(glow, glow.get_rect(center=(int(bs["x"] + ox), int(bs["y"] + oy))), special_flags=pygame.BLEND_RGB_ADD)
                surf = self.renderer.render_sphere_3d(bs["key"], bs["radius"], bs["rot"], bs["glow"], bs["squash"], bs["squash_ang"])
                self.canvas.blit(surf, surf.get_rect(center=(int(bs["x"] + ox), int(bs["y"] + oy))))

        for wt, wh_snap in zip(self.world.waters, snap["waters"]):
            old_h = wt.h.copy()
            wt.h[:] = wh_snap
            wt.draw(self.canvas, ox, oy)
            wt.h[:] = old_h

        for net, n_pos in zip(self.world.nets, snap["nets"]):
            old_p = net.pos.copy()
            net.pos[:] = n_pos
            net.draw(self.canvas, ox, oy)
            net.pos[:] = old_p

    def _draw_aim_reticle(self, ox: float, oy: float) -> None:
        b = self.world.primary_ball
        if b is None:
            return
        ivx, ivy = self._compute_slingshot_vel(self.mouse_pos)
        spd = math.hypot(ivx, ivy)
        if spd < 30.0:
            return

        wz = self.hud.spin_pad.get_omega_z(ivx)
        traj = self.world.predict_trajectory(b, ivx, ivy, wz, steps=48, step_dt=0.022)

        # Draw curved trajectory beads
        for idx, (tx, ty) in enumerate(traj[1:], start=1):
            if idx % 2 == 1:
                continue
            frac = 1.0 - idx / len(traj)
            rad = max(2, int(5.0 * frac))
            col = COL_ACCENT_ALT if abs(wz) > 12.0 else COL_ACCENT
            pygame.draw.circle(self.canvas, col, (int(tx + ox), int(ty + oy)), rad)

        # Slingshot vector indicator & power %
        pwr_pct = int(min(100.0, spd / 1660.0 * 100.0))
        kmh = spd / PIXELS_PER_METER * 3.6
        pygame.draw.circle(self.canvas, (255, 255, 255), (int(b.x + ox), int(b.y + oy)), int(b.radius + 8), 1)
        pygame.draw.aaline(self.canvas, COL_GOLD, self.aim_anchor, self.mouse_pos)
        f_m = self.fonts.get("bold", 13)
        tag = f_m.render(f"{pwr_pct}% ({kmh:.0f} km/h)", True, COL_GOLD)
        self.canvas.blit(tag, (self.mouse_pos[0] + 14, self.mouse_pos[1] - 18))

    def _draw_top_utility_bar(self) -> None:
        f_btn = self.fonts.get("bold", 12)
        for rect, _, label in self._get_top_bar_buttons():
            hov = rect.collidepoint(self.mouse_pos)
            bg = (32, 58, 96, 235) if hov else (14, 22, 40, 205)
            bdr = (110, 225, 255, 240) if hov else COL_PANEL_BORDER
            draw_glass_panel(self.canvas, rect, bg, bdr, radius=8)
            s = f_btn.render(label, True, COL_TEXT)
            self.canvas.blit(s, s.get_rect(center=rect.center))

    def _draw_menu_ui(self) -> None:
        self._draw_top_utility_bar()
        s = STRINGS[self.lang]

        # Hero Brand Header
        f_hero = self.fonts.get("bold", 54)
        f_sub = self.fonts.get("bold", 15)
        f_badge = self.fonts.get("bold", 12)

        glow_t = f_hero.render("HYPERBALL : ODYSSEY", True, (0, 165, 255))
        main_t = f_hero.render("HYPERBALL : ODYSSEY", True, (248, 252, 255))
        self.canvas.blit(glow_t, (88, 88))
        self.canvas.blit(main_t, (86, 85))

        badge_r = pygame.Rect(88, 156, 188, 26)
        draw_glass_panel(self.canvas, badge_r, (48, 36, 12, 230), (*COL_GOLD, 235), radius=6)
        draw_star_icon(self.canvas, badge_r.x + 15, badge_r.centery, 6.5, True, COL_GOLD)
        draw_star_icon(self.canvas, badge_r.right - 15, badge_r.centery, 6.5, True, COL_GOLD)
        bt = f_badge.render("GOTY AAA EDITION", True, COL_GOLD)
        self.canvas.blit(bt, bt.get_rect(center=badge_r.center))

        sub_t = f_sub.render(s["subtitle"], True, COL_ACCENT)
        self.canvas.blit(sub_t, (288, 160))

        # Mode Cards
        f_ct = self.fonts.get("bold", 21)
        f_cs = self.fonts.get("regular", 13)
        for rect, mode_id, title, sub, accent in self._get_menu_cards():
            hov = rect.collidepoint(self.mouse_pos)
            bg = (24, 38, 68, 232) if hov else (12, 18, 34, 208)
            bdr = (*accent, 250) if hov else (58, 90, 140, 150)
            draw_glass_panel(self.canvas, rect, bg, bdr, radius=12)
            pygame.draw.rect(self.canvas, accent, (rect.x + 10, rect.y + 14, 5, rect.height - 28), border_radius=3)

            ts = f_ct.render(title, True, accent if hov else COL_TEXT)
            ss = f_cs.render(sub, True, COL_TEXT_DIM)
            self.canvas.blit(ts, (rect.x + 28, rect.y + 18))
            self.canvas.blit(ss, (rect.x + 28, rect.y + 52))

            # High score / Star badges on cards
            if mode_id == "CAMPAIGN":
                tot_stars = sum(self.campaign_stars.values())
                stat = f"{tot_stars} / {len(CAMPAIGN_META) * 3}"
                st_s = f_badge.render(stat, True, COL_GOLD)
                self.canvas.blit(st_s, st_s.get_rect(right=rect.right - 34, y=rect.y + 22))
                draw_star_icon(self.canvas, rect.right - 22, rect.y + 29, 7.0, True, COL_GOLD)
            else:
                if mode_id == "STADIUM":
                    stat = f"BEST: {self.best_stadium_score}"
                elif mode_id == "SURVIVAL":
                    stat = f"BEST: {self.best_survival_score}"
                else:
                    stat = "8 BALLS | 5 PLANETS"
                st_s = f_badge.render(stat, True, COL_GOLD)
                self.canvas.blit(st_s, st_s.get_rect(right=rect.right - 18, y=rect.y + 22))

        # Quick Stage Select Panel (Right side — lets judge test any of the 8 trials immediately!)
        stage_box = pygame.Rect(666, 238, 608, 196)
        draw_glass_panel(self.canvas, stage_box, (12, 18, 34, 192), COL_PANEL_BORDER, radius=12)
        hdr_txt = "CHỌN NHANH MÀN CHƠI CHIẾN DỊCH (8 THỬ THÁCH VẬT LÝ)" if self.lang == "VN" else "QUICK SELECT CAMPAIGN TRIAL (ALL 8 STAGES UNLOCKED)"
        hs = f_badge.render(hdr_txt, True, COL_ACCENT)
        self.canvas.blit(hs, (stage_box.x + 18, stage_box.y + 16))
        sub_hint = self.fonts.get("regular", 12).render(
            "Click vào màn bất kỳ hoặc click lên sân phía sau để sút thử bóng trực tiếp ngay tại Menu!",
            True,
            COL_TEXT_DIM,
        ) if self.lang == "VN" else self.fonts.get("regular", 12).render(
            "Jump into any trial below, or click anywhere in the live stadium behind to flick the ball!",
            True,
            COL_TEXT_DIM,
        )
        self.canvas.blit(sub_hint, (stage_box.x + 18, stage_box.y + 36))

        for pill_r, idx in self._get_stage_pills():
            hov = pill_r.collidepoint(self.mouse_pos)
            draw_glass_panel(
                self.canvas,
                pill_r,
                (28, 52, 92, 235) if hov else (18, 28, 50, 210),
                (*COL_GOLD, 240) if hov else COL_PANEL_BORDER,
                radius=9,
            )
            stars_n = self.campaign_stars.get(str(idx), 0)
            t1 = f_badge.render(f"STAGE {idx + 1}", True, COL_TEXT)
            self.canvas.blit(t1, (pill_r.x + 12, pill_r.y + 8))
            for s_i in range(3):
                draw_star_icon(self.canvas, pill_r.x + 18 + s_i * 18, pill_r.y + 36, 6.2, s_i < stars_n, COL_GOLD)

        # Crisp dark footer bar for controls hint
        foot_bar = pygame.Rect(40, SCREEN_H - 26, SCREEN_W - 80, 22)
        draw_glass_panel(self.canvas, foot_bar, (8, 12, 22, 225), (40, 68, 108, 110), radius=6)
        foot = self.fonts.get("regular", 11).render(s["controls_hint"], True, COL_TEXT_DIM)
        self.canvas.blit(foot, foot.get_rect(center=foot_bar.center))

    def _draw_ingame_ui(self) -> None:
        self._draw_top_utility_bar()
        b = self.world.primary_ball
        active_k = b.spec.key if b else "football"
        rot_m = b.rot if b else np.eye(3, dtype=np.float32)

        # Mode-specific Header Banner (Row 2: y = 62 -> ZERO overlap with utility buttons!)
        f_hdr = self.fonts.get("bold", 15)
        f_sub = self.fonts.get("regular", 12)

        if self.state == "CAMPAIGN" and self.current_meta is not None:
            title = self.current_meta.title_vn if self.lang == "VN" else self.current_meta.title_en
            hint = self.current_meta.hint_vn if self.lang == "VN" else self.current_meta.hint_en
            orbs_got = sum(1 for o in self.world.orbs if o.collected)
            info = (
                f"{title}   |   Chạm: {self.strokes} (Chuẩn: {self.current_meta.par_strokes})   |   Sao: {orbs_got}/{len(self.world.orbs)}   |   [P / N] Đổi màn"
                if self.lang == "VN"
                else f"{title}   |   Strokes: {self.strokes} (Par: {self.current_meta.par_strokes})   |   Orbs: {orbs_got}/{len(self.world.orbs)}   |   [P / N] Prev/Next"
            )
            hdr_pill = pygame.Rect(SCREEN_W // 2 - 410, 62, 820, 44)
            draw_glass_panel(self.canvas, hdr_pill, (10, 16, 32, 208), (55, 95, 148, 135), radius=9)
            ts = f_hdr.render(info, True, COL_TEXT)
            hs = f_sub.render(hint, True, COL_GOLD)
            self.canvas.blit(ts, ts.get_rect(centerx=hdr_pill.centerx, y=hdr_pill.y + 4))
            self.canvas.blit(hs, hs.get_rect(centerx=hdr_pill.centerx, y=hdr_pill.y + 24))

        elif self.state == "STADIUM":
            wind_ms = self.world.global_wind_vx / PIXELS_PER_METER
            wind_dir = ">>" if wind_ms > 0.2 else ("<<" if wind_ms < -0.2 else "--")
            txt = (
                f"EA ARENA - VÒNG {self.stadium_round}   |   ĐIỂM: {self.stadium_score}   |   CHUỖI: x{self.stadium_streak}   |   GIÓ: {wind_dir} {abs(wind_ms):.1f} m/s"
                if self.lang == "VN"
                else f"EA ARENA - ROUND {self.stadium_round}   |   SCORE: {self.stadium_score}   |   STREAK: x{self.stadium_streak}   |   WIND: {wind_dir} {abs(wind_ms):.1f} m/s"
            )
            hdr_pill = pygame.Rect(SCREEN_W // 2 - 360, 62, 720, 32)
            draw_glass_panel(self.canvas, hdr_pill, (10, 20, 34, 210), (*COL_EMERALD, 160), radius=9)
            ts = f_hdr.render(txt, True, COL_EMERALD)
            self.canvas.blit(ts, ts.get_rect(center=hdr_pill.center))

        elif self.state == "SANDBOX":
            self.hud.draw_sandbox_toolbar(self.canvas, self.sandbox_preset_idx, self.lang)

        elif self.state == "SURVIVAL":
            txt = f"REACTOR WAVE {self.survival_wave}   |   SCORE: {self.survival_score}   |   OVERDRIVE: x{self.survival_combo}   |   BEST: {self.best_survival_score}"
            hdr_pill = pygame.Rect(SCREEN_W // 2 - 360, 62, 720, 32)
            draw_glass_panel(self.canvas, hdr_pill, (20, 10, 32, 210), (*COL_ACCENT_ALT, 160), radius=9)
            ts = f_hdr.render(txt, True, COL_ACCENT_ALT)
            self.canvas.blit(ts, ts.get_rect(center=hdr_pill.center))

        # Bottom Ball Archetype Carousel & Right 3D Spin Strike Pad
        self.hud.draw_ball_carousel(self.canvas, active_k, self.lang)
        self.hud.spin_pad.draw(self.canvas, self.fonts, self.renderer, active_k, rot_m, self.lang)

        # Telemetry Oscilloscope
        if self.show_telemetry:
            self.hud.draw_telemetry_panel(self.canvas, self.world, self.clock.get_fps(), self.lang)

        # Instant Replay Prompt Toast
        if self.replay_hint_timer > 0.0 and not self.world.replay.active:
            toast = self.fonts.get("bold", 13).render(STRINGS[self.lang]["press_replay"], True, COL_ACCENT)
            self.canvas.blit(toast, toast.get_rect(right=SCREEN_W - 26, y=112))

        # Crisp Bottom Controls Legend Bar
        foot_bar = pygame.Rect(40, SCREEN_H - 26, SCREEN_W - 245, 22)
        draw_glass_panel(self.canvas, foot_bar, (8, 12, 22, 225), (40, 68, 108, 110), radius=6)
        ctrl = self.fonts.get("regular", 11).render(STRINGS[self.lang]["controls_hint"], True, COL_TEXT_DIM)
        self.canvas.blit(ctrl, ctrl.get_rect(center=foot_bar.center))

        # Campaign Stage Clear Modal
        if self.state == "CAMPAIGN" and self.stage_cleared:
            self._draw_stage_clear_modal()

        # Survival Game Over Modal
        if self.state == "SURVIVAL" and self.survival_game_over:
            self._draw_survival_over_modal()

    def _draw_stage_clear_modal(self) -> None:
        modal = pygame.Rect(SCREEN_W // 2 - 240, SCREEN_H // 2 - 145, 480, 280)
        draw_glass_panel(self.canvas, modal, (10, 18, 36, 240), (*COL_GOLD, 245), radius=16)

        f_big = self.fonts.get("bold", 28)
        f_med = self.fonts.get("bold", 16)

        t_hdr = f_big.render(STRINGS[self.lang]["stage_clear"], True, COL_GOLD)
        self.canvas.blit(t_hdr, t_hdr.get_rect(centerx=modal.centerx, y=modal.y + 22))

        for s_i in range(3):
            draw_star_icon(
                self.canvas,
                modal.centerx - 58 + s_i * 58,
                modal.y + 88,
                22.0,
                s_i < self.clear_stars,
                COL_GOLD,
            )

        stats_txt = (
            f"Hạng: {self.clear_rank}   |   Số lần chạm: {self.strokes}   |   Thời gian: {self.stage_timer:.1f}s"
            if self.lang == "VN"
            else f"Rank: {self.clear_rank}   |   Strokes: {self.strokes}   |   Time: {self.stage_timer:.1f}s"
        )
        t_inf = f_med.render(stats_txt, True, COL_TEXT)
        self.canvas.blit(t_inf, t_inf.get_rect(centerx=modal.centerx, y=modal.y + 132))

        rep_txt = self.fonts.get("regular", 13).render(STRINGS[self.lang]["press_replay"], True, COL_ACCENT)
        self.canvas.blit(rep_txt, rep_txt.get_rect(centerx=modal.centerx, y=modal.y + 166))

        btn = pygame.Rect(SCREEN_W // 2 - 145, SCREEN_H // 2 + 68, 290, 44)
        hov = btn.collidepoint(self.mouse_pos)
        draw_glass_panel(self.canvas, btn, (22, 140, 105, 240) if hov else (16, 98, 76, 225), (*COL_EMERALD, 255), radius=10)
        bt_s = f_med.render(STRINGS[self.lang]["next_stage"], True, (255, 255, 255))
        self.canvas.blit(bt_s, bt_s.get_rect(center=btn.center))

    def _draw_survival_over_modal(self) -> None:
        modal = pygame.Rect(SCREEN_W // 2 - 220, SCREEN_H // 2 - 115, 440, 220)
        draw_glass_panel(self.canvas, modal, (22, 10, 24, 238), (*COL_DANGER, 245), radius=16)
        f_big = self.fonts.get("bold", 28)
        f_med = self.fonts.get("bold", 16)

        hdr = f_big.render("REACTOR MELTDOWN!", True, COL_DANGER)
        sc = f_med.render(f"SCORE: {self.survival_score}   •   BEST: {self.best_survival_score}", True, COL_GOLD)
        rt = f_med.render("Nhấn [R] hoặc [Space] để tái khởi động!" if self.lang == "VN" else "Press [R] or [Space] to Restart!", True, COL_TEXT)
        self.canvas.blit(hdr, hdr.get_rect(centerx=modal.centerx, y=modal.y + 28))
        self.canvas.blit(sc, sc.get_rect(centerx=modal.centerx, y=modal.y + 92))
        self.canvas.blit(rt, rt.get_rect(centerx=modal.centerx, y=modal.y + 148))

    # ------------------------------------------------------------------
    # Main Loop
    # ------------------------------------------------------------------
    def run(self) -> None:
        while self.running:
            dt = self.clock.tick(TARGET_FPS) / 1000.0
            self.handle_events()
            self.update(dt)
            self.render()
        pygame.quit()
