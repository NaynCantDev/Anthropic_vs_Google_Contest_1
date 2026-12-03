"""
Procedural Physical-Modeling Audio Engine & Dynamic Synthwave Soundtrack.
100% self-contained (zero external audio files) with positional stereo panning.
"""

import math
from typing import Dict, List, Optional
import numpy as np
import pygame


class AudioEngine:
    def __init__(self) -> None:
        self.enabled = False
        self.music_enabled = True
        self.sfx_volume = 0.78
        self.music_volume = 0.28
        self.sample_rate = 44100
        self.sounds: Dict[str, List[pygame.mixer.Sound]] = {}
        self.music_channel: Optional[pygame.mixer.Channel] = None
        self.music_sound: Optional[pygame.mixer.Sound] = None

        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=self.sample_rate, size=-16, channels=2, buffer=512)
            pygame.mixer.set_num_channels(24)
            self.enabled = True
            self._build_sound_bank()
            self._start_music()
        except Exception:
            self.enabled = False

    def _to_sound(self, mono_or_stereo: np.ndarray) -> pygame.mixer.Sound:
        arr = np.clip(mono_or_stereo, -1.0, 1.0)
        if arr.ndim == 1:
            stereo = np.column_stack((arr, arr))
        else:
            stereo = arr
        pcm = (stereo * 32767.0).astype(np.int16)
        return pygame.sndarray.make_sound(np.ascontiguousarray(pcm))

    def _env(self, n: int, attack: float, decay_power: float = 2.5) -> np.ndarray:
        t = np.linspace(0.0, 1.0, n, dtype=np.float32)
        att_n = max(1, int(n * attack))
        env = np.power(1.0 - t, decay_power)
        env[:att_n] *= np.linspace(0.0, 1.0, att_n, dtype=np.float32)
        return env

    def _build_sound_bank(self) -> None:
        sr = self.sample_rate
        rng = np.random.default_rng(42)

        # 1. Multi-pitch Bounce Library (Rubber/Leather, Wood/Court, Billiard/Hard, Heavy, Soft)
        for pitch_idx, p_scale in enumerate([0.82, 1.0, 1.22, 1.48]):
            # Standard athletic ball thump + leather snap
            dur = 0.14
            n = int(sr * dur)
            t = np.linspace(0, dur, n, dtype=np.float32)
            freq_sweep = (135.0 * p_scale) * np.exp(-t * 22.0) + 52.0 * p_scale
            phase = 2.0 * np.pi * np.cumsum(freq_sweep) / sr
            body = np.sin(phase) * np.exp(-t * 24.0)
            ring = 0.28 * np.sin(2.0 * np.pi * 390.0 * p_scale * t) * np.exp(-t * 42.0)
            snap = 0.22 * rng.standard_normal(n).astype(np.float32) * np.exp(-t * 95.0)
            self.sounds.setdefault("bounce", []).append(self._to_sound((body + ring + snap) * 0.78))

            # Phenolic Billiard / Hard click
            dur_h = 0.08
            nh = int(sr * dur_h)
            th = np.linspace(0, dur_h, nh, dtype=np.float32)
            clack = (
                0.65 * np.sin(2 * np.pi * 1680 * p_scale * th) * np.exp(-th * 85.0)
                + 0.45 * np.sin(2 * np.pi * 2890 * p_scale * th) * np.exp(-th * 120.0)
                + 0.30 * rng.standard_normal(nh).astype(np.float32) * np.exp(-th * 180.0)
            )
            self.sounds.setdefault("clack", []).append(self._to_sound(clack * 0.72))

        # 2. Crossbar / Metal Post CLANG! (Authentic hollow stadium goal post)
        dur = 0.55
        n = int(sr * dur)
        t = np.linspace(0, dur, n, dtype=np.float32)
        clang = (
            0.50 * np.sin(2 * np.pi * 587.0 * t) * np.exp(-t * 7.5)
            + 0.38 * np.sin(2 * np.pi * 884.0 * t) * np.exp(-t * 9.5)
            + 0.26 * np.sin(2 * np.pi * 1395.0 * t) * np.exp(-t * 13.0)
            + 0.20 * np.sin(2 * np.pi * 2140.0 * t) * np.exp(-t * 22.0)
            + 0.35 * np.sin(2 * np.pi * 145.0 * t) * np.exp(-t * 28.0)
        )
        self.sounds["metal_clang"] = [self._to_sound(clang * 0.75)]

        # 3. Tempered Glass Shatter (Multi-grain crystal shards)
        for seed_offset in range(2):
            dur = 0.48
            n = int(sr * dur)
            t = np.linspace(0, dur, n, dtype=np.float32)
            burst = rng.standard_normal(n).astype(np.float32) * np.exp(-t * 22.0) * 0.42
            # High crystal partials with staggered micro-onsets
            chimes = np.zeros(n, dtype=np.float32)
            for _ in range(14):
                onset = int(rng.uniform(0.0, 0.16) * sr)
                freq = float(rng.uniform(2200.0, 6800.0))
                rem = n - onset
                ts = np.linspace(0, rem / sr, rem, dtype=np.float32)
                chimes[onset:] += 0.16 * np.sin(2 * np.pi * freq * ts) * np.exp(-ts * rng.uniform(18.0, 42.0))
            self.sounds.setdefault("shatter", []).append(self._to_sound((burst + chimes) * 0.85))

        # 4. Verlet Net Swish (Filtered noise envelope + cord thrum)
        dur = 0.34
        n = int(sr * dur)
        t = np.linspace(0, dur, n, dtype=np.float32)
        raw = rng.standard_normal(n).astype(np.float32)
        # Moving-average bandpass feel for silky cloth swish
        kernel = np.hanning(18).astype(np.float32)
        kernel /= kernel.sum()
        swish = np.convolve(raw, kernel, mode="same") * (np.maximum(0.0, np.sin(np.pi * np.clip(t / dur, 0, 1))) ** 1.4)
        cord = 0.28 * np.sin(2 * np.pi * (95.0 + 40.0 * np.exp(-t * 14.0)) * t) * np.exp(-t * 16.0)
        self.sounds["net_swish"] = [self._to_sound((swish * 1.35 + cord) * 0.72)]

        # 5. Water Splash (Droplet pitch sweeps + filtered spray)
        dur = 0.42
        n = int(sr * dur)
        t = np.linspace(0, dur, n, dtype=np.float32)
        spray = np.convolve(rng.standard_normal(n).astype(np.float32), np.ones(10, dtype=np.float32) / 10.0, mode="same")
        spray *= np.exp(-t * 9.0) * 0.40
        plops = np.zeros(n, dtype=np.float32)
        for onset_s, f0, f1 in [(0.0, 260, 520), (0.05, 380, 780), (0.11, 460, 960), (0.18, 540, 1120)]:
            idx = int(onset_s * sr)
            rem = min(int(0.09 * sr), n - idx)
            ts = np.linspace(0, rem / sr, rem, dtype=np.float32)
            f_inst = f0 + (f1 - f0) * (ts / (rem / sr))
            plops[idx : idx + rem] += 0.28 * np.sin(2 * np.pi * np.cumsum(f_inst) / sr) * np.exp(-ts * 26.0)
        self.sounds["splash"] = [self._to_sound((spray + plops) * 0.78)]

        # 6. Powerful Kick / Slingshot Launch
        dur = 0.18
        n = int(sr * dur)
        t = np.linspace(0, dur, n, dtype=np.float32)
        f_kick = 190.0 * np.exp(-t * 28.0) + 46.0
        kick = 0.80 * np.sin(2 * np.pi * np.cumsum(f_kick) / sr) * np.exp(-t * 18.0)
        whoosh = 0.25 * rng.standard_normal(n).astype(np.float32) * np.exp(-t * 35.0)
        self.sounds["kick"] = [self._to_sound((kick + whoosh) * 0.82)]

        # 7. Collectible Energy Orb (Musical ascending harmonic bells)
        base_notes = [523.25, 587.33, 659.25, 783.99, 880.0, 1046.5]
        for freq in base_notes:
            dur = 0.28
            n = int(sr * dur)
            t = np.linspace(0, dur, n, dtype=np.float32)
            chime = (
                0.55 * np.sin(2 * np.pi * freq * t) * np.exp(-t * 10.0)
                + 0.30 * np.sin(2 * np.pi * freq * 2.0 * t) * np.exp(-t * 16.0)
                + 0.15 * np.sin(2 * np.pi * freq * 3.0 * t) * np.exp(-t * 24.0)
            )
            self.sounds.setdefault("orb", []).append(self._to_sound(chime * 0.65))

        # 8. Bumper Zap & Portal Warp
        dur = 0.20
        n = int(sr * dur)
        t = np.linspace(0, dur, n, dtype=np.float32)
        zap = 0.65 * np.sin(2 * np.pi * np.cumsum(320.0 + 980.0 * np.exp(-t * 18.0)) / sr) * np.exp(-t * 14.0)
        self.sounds["bumper"] = [self._to_sound(zap * 0.72)]

        dur = 0.35
        n = int(sr * dur)
        t = np.linspace(0, dur, n, dtype=np.float32)
        warp = 0.55 * np.sin(2 * np.pi * np.cumsum(240.0 + 820.0 * np.sin(t * 24.0) + 600.0 * t) / sr) * self._env(n, 0.08, 1.8)
        self.sounds["portal"] = [self._to_sound(warp * 0.62)]

        # 9. Bullet-Time Enter / Exit
        dur = 0.26
        n = int(sr * dur)
        t = np.linspace(0, dur, n, dtype=np.float32)
        bt_in = 0.65 * np.sin(2 * np.pi * np.cumsum(420.0 * np.exp(-t * 8.0) + 55.0) / sr) * self._env(n, 0.05, 1.4)
        self.sounds["bt_in"] = [self._to_sound(bt_in * 0.65)]

        # 10. Goal / Stage Clear Fanfare + Stadium Roar
        dur = 1.35
        n = int(sr * dur)
        t = np.linspace(0, dur, n, dtype=np.float32)
        chord_freqs = [261.63, 329.63, 392.00, 523.25, 659.25]  # C Major9 stadium brass
        brass = np.zeros(n, dtype=np.float32)
        for cf in chord_freqs:
            brass += 0.18 * (np.sin(2 * np.pi * cf * t) + 0.4 * np.sin(4 * np.pi * cf * t)) * self._env(n, 0.04, 1.6)
        roar = np.convolve(rng.standard_normal(n).astype(np.float32), np.hanning(48) / 24.0, mode="same")
        roar *= (np.maximum(0.0, np.sin(np.pi * np.clip(t / dur, 0, 1))) ** 0.8) * 0.25
        # Stereo widen
        left = brass + roar
        right = np.roll(brass, 180) + roar * 0.95
        self.sounds["goal"] = [self._to_sound(np.column_stack((left, right)) * 0.78)]

    def _start_music(self) -> None:
        """Synthesize a seamless 12.8-second atmospheric Synthwave / EA Lounge loop."""
        sr = self.sample_rate
        beat = 0.40  # 150 eighth-notes / 4-bar chill progression
        bar_dur = 3.2
        total_dur = bar_dur * 4
        n = int(sr * total_dur)
        t = np.linspace(0, total_dur, n, endpoint=False, dtype=np.float32)

        left = np.zeros(n, dtype=np.float32)
        right = np.zeros(n, dtype=np.float32)

        # 4-bar chord progression: Fm9 -> DbMaj7 -> AbMaj7 -> Eb6
        chords = [
            (87.31, [174.61, 207.65, 261.63, 311.13, 392.00]),
            (69.30, [138.59, 174.61, 207.65, 261.63, 311.13]),
            (103.83, [207.65, 261.63, 311.13, 392.00, 466.16]),
            (77.78, [155.56, 196.00, 233.08, 261.63, 349.23]),
        ]

        bar_samples = n // 4
        for b_idx, (bass_f, pad_freqs) in enumerate(chords):
            s0 = b_idx * bar_samples
            s1 = s0 + bar_samples
            tb = np.linspace(0, bar_dur, bar_samples, endpoint=False, dtype=np.float32)
            bar_env = np.sin(np.pi * tb / bar_dur) ** 0.35

            # Warm detuned stereo pad
            pad_l = np.zeros(bar_samples, dtype=np.float32)
            pad_r = np.zeros(bar_samples, dtype=np.float32)
            for pf in pad_freqs:
                pad_l += 0.08 * np.sin(2 * np.pi * (pf * 0.998) * tb)
                pad_r += 0.08 * np.sin(2 * np.pi * (pf * 1.002) * tb + 0.5)

            # Pulsing eighth-note sub bass
            step_n = bar_samples // 8
            bass = np.zeros(bar_samples, dtype=np.float32)
            arp_l = np.zeros(bar_samples, dtype=np.float32)
            arp_r = np.zeros(bar_samples, dtype=np.float32)
            for st in range(8):
                i0 = st * step_n
                i1 = i0 + step_n
                ts = np.linspace(0, bar_dur / 8.0, i1 - i0, endpoint=False, dtype=np.float32)
                b_env = np.exp(-ts * 7.5)
                bass[i0:i1] = 0.24 * (np.sin(2 * np.pi * bass_f * ts) + 0.3 * np.sin(4 * np.pi * bass_f * ts)) * b_env

                # Crystalline stereo arpeggio pluck
                af = pad_freqs[st % len(pad_freqs)] * (2.0 if st in (3, 7) else 1.0)
                pluck = 0.075 * np.sin(2 * np.pi * af * ts) * np.exp(-ts * 12.5)
                if st % 2 == 0:
                    arp_l[i0:i1] += pluck
                    arp_r[i0:i1] += pluck * 0.45
                else:
                    arp_l[i0:i1] += pluck * 0.45
                    arp_r[i0:i1] += pluck

            left[s0:s1] += pad_l * bar_env + bass + arp_l
            right[s0:s1] += pad_r * bar_env + bass + arp_r

        self.music_sound = self._to_sound(np.column_stack((left, right)) * 0.65)
        self.music_channel = pygame.mixer.Channel(0)
        self.music_channel.set_volume(self.music_volume)
        self.music_channel.play(self.music_sound, loops=-1)

    def toggle_music(self) -> bool:
        self.music_enabled = not self.music_enabled
        if self.enabled and self.music_channel is not None:
            self.music_channel.set_volume(self.music_volume if self.music_enabled else 0.0)
        return self.music_enabled

    def play(
        self,
        name: str,
        volume: float = 1.0,
        x_norm: float = 0.5,
        variant: Optional[int] = None,
    ) -> None:
        if not self.enabled or name not in self.sounds:
            return
        bank = self.sounds[name]
        if variant is None:
            idx = int(np.clip(x_norm * len(bank), 0, len(bank) - 1)) if len(bank) > 1 else 0
        else:
            idx = int(np.clip(variant, 0, len(bank) - 1))

        ch = pygame.mixer.find_channel(False)
        if ch is None or ch == self.music_channel:
            # Find any non-music channel
            for cid in range(1, pygame.mixer.get_num_channels()):
                cand = pygame.mixer.Channel(cid)
                if not cand.get_busy():
                    ch = cand
                    break
            if ch is None:
                ch = pygame.mixer.Channel(1)

        pan = float(np.clip(x_norm, 0.05, 0.95))
        vol = float(np.clip(volume * self.sfx_volume, 0.02, 1.0))
        left_v = vol * math.cos(pan * math.pi * 0.5) * 1.25
        right_v = vol * math.sin(pan * math.pi * 0.5) * 1.25
        ch.set_volume(min(1.0, left_v), min(1.0, right_v))
        ch.play(bank[idx])
