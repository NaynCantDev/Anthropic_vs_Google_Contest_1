"""Procedural audio: every sound effect is synthesised with numpy at start-up.

Impacts are physically flavoured: rubber thumps with a pitch drop, steel rings
with inharmonic partials, the aero ball 'pomfs', gel splats.  Volume and
stereo pan follow impact speed and screen position.
"""
from __future__ import annotations

import math
import random

import numpy as np
import pygame

SR = 44100


def _t(dur):
    return np.arange(int(SR * dur), dtype=np.float32) / SR


def _env(n, attack=0.002, decay=0.2, curve=1.0):
    t = np.arange(n, dtype=np.float32) / SR
    a = np.clip(t / max(attack, 1e-4), 0, 1)
    d = np.exp(-t / max(decay, 1e-4)) ** curve
    return a * d


def _noise(n, seed=None):
    rng = np.random.default_rng(seed)
    return rng.uniform(-1, 1, n).astype(np.float32)


def _lowpass(x, cutoff):
    """First-order low-pass response applied in the frequency domain."""
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    H = 1.0 / np.sqrt(1 + (f / max(cutoff, 1)) ** 2)
    return np.fft.irfft(X * H, len(x)).astype(np.float32)


def _bandpass(x, lo, hi):
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    H = 1.0 / np.sqrt(1 + (f / max(hi, 1)) ** 4) * (1 - 1.0 / np.sqrt(1 + (f / max(lo, 1)) ** 4))
    return np.fft.irfft(X * H, len(x)).astype(np.float32)


def _highpass(x, cutoff):
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    H = 1 - 1.0 / np.sqrt(1 + (f / max(cutoff, 1)) ** 4)
    return np.fft.irfft(X * H, len(x)).astype(np.float32)


def _sweep(f0, f1, dur, curve=3.0):
    t = _t(dur)
    f = f1 + (f0 - f1) * np.exp(-t * curve / dur * 3)
    ph = np.cumsum(f) / SR * 2 * math.pi
    return np.sin(ph).astype(np.float32), t


def _norm(x, peak=0.9):
    m = np.max(np.abs(x)) + 1e-9
    return (x / m * peak).astype(np.float32)


# ----------------------------------------------------------------- designs
def snd_rubber(pitch=1.0):
    s, t = _sweep(260 * pitch, 95 * pitch, 0.22, 2.4)
    body = s * _env(len(t), 0.001, 0.07)
    twang, _ = _sweep(520 * pitch, 380 * pitch, 0.22, 1.0)
    twang *= _env(len(t), 0.002, 0.05) * 0.25
    click = _highpass(_noise(len(t)), 1800) * _env(len(t), 0.0005, 0.006) * 0.5
    return _norm(body + twang + click, 0.95)


def snd_steel(pitch=1.0):
    t = _t(0.9)
    out = np.zeros_like(t)
    partials = [(1.0, 1.0, 0.55), (2.76, 0.6, 0.35), (5.40, 0.38, 0.22), (8.93, 0.22, 0.13),
                (13.3, 0.12, 0.08)]
    base = 330 * pitch
    for ratio, amp, dec in partials:
        out += np.sin(2 * math.pi * base * ratio * t + random.random() * 6) * amp * \
            np.exp(-t / dec)
    thud, _ = _sweep(160 * pitch, 60, 0.9, 3.0)
    out += thud * _env(len(t), 0.001, 0.05) * 1.2
    out += _highpass(_noise(len(t)), 3000) * _env(len(t), 0.0003, 0.004) * 0.8
    return _norm(out, 0.9)


def snd_beach(pitch=1.0):
    t = _t(0.3)
    body, _ = _sweep(140 * pitch, 70 * pitch, 0.3, 2.0)
    body *= _env(len(t), 0.004, 0.09)
    air = _lowpass(_noise(len(t)), 900) * _env(len(t), 0.002, 0.05) * 0.9
    skin, _ = _sweep(420 * pitch, 300 * pitch, 0.3, 1.0)
    skin *= _env(len(t), 0.001, 0.03) * 0.3
    return _norm(body + air + skin, 0.85)


def snd_gel(pitch=1.0):
    t = _t(0.35)
    n = _lowpass(_noise(len(t)), 1400) * _env(len(t), 0.002, 0.06)
    wob = np.sin(2 * math.pi * (180 * pitch) * t + 3 * np.sin(2 * math.pi * 23 * t)) * \
        _env(len(t), 0.004, 0.11) * 0.7
    bub = np.sin(2 * math.pi * (600 + 900 * t) * pitch * t) * _env(len(t), 0.03, 0.05) * 0.2
    return _norm(n + wob + bub, 0.85)


def snd_glass():
    t = _t(1.1)
    out = _highpass(_noise(len(t)), 2500) * _env(len(t), 0.001, 0.12) * 0.9
    rng = np.random.default_rng(7)
    for _ in range(26):
        f = rng.uniform(2500, 7800)
        st = int(rng.uniform(0, 0.45) * SR)
        dec = rng.uniform(0.04, 0.2)
        seg = len(t) - st
        tt = np.arange(seg) / SR
        out[st:] += np.sin(2 * math.pi * f * tt) * np.exp(-tt / dec) * rng.uniform(0.15, 0.4)
    thump, _ = _sweep(200, 70, 1.1, 3)
    out += thump * _env(len(t), 0.001, 0.06) * 0.8
    return _norm(out, 0.9)


def snd_wood_break():
    t = _t(0.7)
    out = _bandpass(_noise(len(t)), 200, 2200) * _env(len(t), 0.001, 0.08)
    rng = np.random.default_rng(3)
    for _ in range(9):
        st = int(rng.uniform(0, 0.3) * SR)
        f = rng.uniform(180, 520)
        tt = np.arange(len(t) - st) / SR
        out[st:] += np.sin(2 * math.pi * f * tt) * np.exp(-tt / 0.03) * 0.6
    return _norm(out, 0.9)


def snd_splash(big=False):
    d = 0.9 if big else 0.55
    t = _t(d)
    out = _lowpass(_noise(len(t)), 2200 if big else 3200) * _env(len(t), 0.003, 0.15 if big else 0.08)
    rng = np.random.default_rng(5)
    for _ in range(14 if big else 7):
        st = int(rng.uniform(0.02, d * 0.6) * SR)
        f0 = rng.uniform(500, 1400)
        tt = np.arange(len(t) - st) / SR
        out[st:] += np.sin(2 * math.pi * (f0 + 3500 * tt) * tt) * np.exp(-tt / 0.025) * 0.35
    return _norm(out, 0.85)


def snd_launch():
    t = _t(0.32)
    n = _bandpass(_noise(len(t)), 400, 4000)
    sweep = np.linspace(0, 1, len(t))
    env = np.sin(np.clip(sweep * 1.4, 0, 1) * math.pi) ** 1.5
    tone, _ = _sweep(180, 700, 0.32, -0.5)
    out = n * env * 0.7 + tone * env * 0.35
    return _norm(out, 0.8)


def snd_gem():
    out = np.zeros(int(SR * 0.9), np.float32)
    for i, f in enumerate((1318.5, 1760.0, 2637.0)):
        st = int(i * 0.055 * SR)
        tt = np.arange(len(out) - st) / SR
        tone = (np.sin(2 * math.pi * f * tt) + 0.3 * np.sin(2 * math.pi * f * 2.01 * tt)) * \
            np.exp(-tt / 0.22)
        out[st:] += tone * 0.5
    return _norm(out, 0.75)


def snd_goal():
    d = 2.6
    t = _t(d)
    out = np.zeros_like(t)
    for i, f in enumerate((523.25, 659.25, 783.99, 1046.5, 1318.5)):
        st = int(i * 0.07 * SR)
        tt = np.arange(len(t) - st) / SR
        out[st:] += (np.sin(2 * math.pi * f * tt) * 0.6 + np.sin(2 * math.pi * f * 1.5 * tt) * 0.12) * \
            np.exp(-tt / 0.9) * np.clip(tt / 0.01, 0, 1)
    whoosh = _bandpass(_noise(len(t)), 300, 3000) * np.exp(-((t - 0.25) / 0.18) ** 2) * 0.5
    sub, _ = _sweep(90, 45, d, 2)
    out += whoosh + sub * _env(len(t), 0.01, 0.5) * 0.5
    return _norm(out, 0.85)


def snd_death():
    t = _t(0.7)
    s, _ = _sweep(500, 60, 0.7, 1.5)
    crush = np.sign(s) * np.abs(s) ** 0.3
    out = crush * _env(len(t), 0.001, 0.25) * 0.6 + _lowpass(_noise(len(t)), 1200) * \
        _env(len(t), 0.001, 0.15)
    return _norm(out, 0.8)


def snd_ui(kind="hover"):
    if kind == "hover":
        t = _t(0.05)
        return _norm(np.sin(2 * math.pi * 2200 * t) * _env(len(t), 0.0005, 0.012), 0.35)
    if kind == "back":
        s, t = _sweep(700, 380, 0.12, 1.0)
        return _norm(s * _env(len(t), 0.001, 0.04), 0.5)
    s, t = _sweep(520, 1040, 0.12, -1.0)
    return _norm(s * _env(len(t), 0.001, 0.05) + np.sin(2 * math.pi * 1560 * t) *
                 _env(len(t), 0.001, 0.03) * 0.3, 0.55)


def snd_bumper():
    t = _t(0.35)
    a = np.sin(2 * math.pi * 880 * t) + np.sin(2 * math.pi * 1320 * t) * 0.6
    s, _ = _sweep(300, 120, 0.35, 2)
    return _norm(a * _env(len(t), 0.001, 0.07) + s * _env(len(t), 0.001, 0.05), 0.8)


def snd_pad():
    s, t = _sweep(120, 600, 0.4, -1.5)
    spring = np.sin(2 * math.pi * 90 * t + 4 * np.sin(2 * math.pi * 14 * t))
    return _norm(s * _env(len(t), 0.002, 0.12) + spring * _env(len(t), 0.002, 0.2) * 0.5, 0.85)


def snd_switch():
    t = _t(0.25)
    a = np.sin(2 * math.pi * (600 + 1200 * t) * t) * _env(len(t), 0.001, 0.05)
    b = _bandpass(_noise(len(t)), 2000, 8000) * _env(len(t), 0.001, 0.03) * 0.6
    return _norm(a + b, 0.6)


def snd_magnet():
    t = _t(0.5)
    a = np.sin(2 * math.pi * 110 * t) * (0.6 + 0.4 * np.sin(2 * math.pi * 31 * t))
    return _norm(a * _env(len(t), 0.02, 0.2), 0.5)


def snd_skip():
    t = _t(0.18)
    out = _bandpass(_noise(len(t)), 900, 5000) * _env(len(t), 0.001, 0.03)
    tone = np.sin(2 * math.pi * (900 + 2000 * t) * t) * _env(len(t), 0.001, 0.04) * 0.4
    return _norm(out + tone, 0.7)


def snd_star(i=0):
    f = (880.0, 1108.7, 1318.5)[i % 3]
    t = _t(0.6)
    out = (np.sin(2 * math.pi * f * t) + 0.4 * np.sin(2 * math.pi * f * 2 * t)) * np.exp(-t / 0.25)
    thump, _ = _sweep(160, 60, 0.6, 2)
    return _norm(out * 0.6 + thump * _env(len(t), 0.001, 0.06) * 0.6, 0.8)


def loop_roll():
    t = _t(1.5)
    n = _lowpass(_noise(len(t), 11), 260)
    n += _lowpass(_noise(len(t), 12), 900) * 0.25
    n *= 0.8 + 0.2 * np.sin(2 * math.pi * 8 * t)
    return _norm(n, 0.9)


def loop_wind():
    t = _t(2.0)
    n = _bandpass(_noise(len(t), 21), 300, 2400)
    n *= 0.7 + 0.3 * np.sin(2 * math.pi * 0.5 * t)
    return _norm(n, 0.9)


def loop_fan():
    t = _t(1.0)
    hum = np.sin(2 * math.pi * 75 * t) * 0.5 + np.sin(2 * math.pi * 150 * t) * 0.2
    air = _bandpass(_noise(len(t), 31), 500, 3000) * 0.5
    return _norm((hum + air) * (0.85 + 0.15 * np.sin(2 * math.pi * 25 * t)), 0.9)


def _fade_loop(x, fade=0.03):
    n = int(SR * fade)
    x = x.copy()
    x[:n] *= np.linspace(0, 1, n)
    x[-n:] *= np.linspace(1, 0, n)
    return x


# ----------------------------------------------------------------- manager
class Audio:
    def __init__(self, settings):
        self.settings = settings
        self.ok = False
        self.sounds = {}
        self.loops = {}
        self.loop_channels = {}
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(SR, -16, 2, 512)
            pygame.mixer.set_num_channels(40)
            pygame.mixer.set_reserved(4)
            self.ok = True
        except Exception:
            self.ok = False

    def _make(self, mono):
        arr = np.clip(mono * 32767, -32768, 32767).astype(np.int16)
        stereo = np.ascontiguousarray(np.column_stack([arr, arr]))
        return pygame.mixer.Sound(buffer=stereo.tobytes())

    def build(self, progress=None):
        if not self.ok:
            return
        recipes = [
            ("rubber", [lambda p=p: snd_rubber(p) for p in (0.8, 1.0, 1.25)]),
            ("steel", [lambda p=p: snd_steel(p) for p in (0.85, 1.0, 1.2)]),
            ("beach", [lambda p=p: snd_beach(p) for p in (0.9, 1.1)]),
            ("gel", [lambda p=p: snd_gel(p) for p in (0.9, 1.1)]),
            ("glass", [snd_glass]), ("crate", [snd_wood_break]),
            ("splash", [lambda: snd_splash(False)]), ("splash_big", [lambda: snd_splash(True)]),
            ("launch", [snd_launch]), ("gem", [snd_gem]), ("goal", [snd_goal]),
            ("death", [snd_death]), ("hover", [lambda: snd_ui("hover")]),
            ("click", [lambda: snd_ui("click")]), ("back", [lambda: snd_ui("back")]),
            ("bumper", [snd_bumper]), ("pad", [snd_pad]), ("switch", [snd_switch]),
            ("magnet", [snd_magnet]), ("skip", [snd_skip]),
            ("star0", [lambda: snd_star(0)]), ("star1", [lambda: snd_star(1)]),
            ("star2", [lambda: snd_star(2)]),
        ]
        total = len(recipes) + 3
        for i, (name, makers) in enumerate(recipes):
            self.sounds[name] = [self._make(m()) for m in makers]
            if progress:
                progress((i + 1) / total)
        for j, (name, fn) in enumerate((("roll", loop_roll), ("wind", loop_wind),
                                        ("fan", loop_fan))):
            self.loops[name] = self._make(_fade_loop(fn(), 0.002))
            if progress:
                progress((len(recipes) + j + 1) / total)
        for i, name in enumerate(("roll", "wind", "fan")):
            ch = pygame.mixer.Channel(i)
            ch.play(self.loops[name], loops=-1)
            ch.set_volume(0.0)
            self.loop_channels[name] = ch

    def sfx_volume(self):
        s = self.settings
        return s.get("master", 0.8) * s.get("sfx", 0.9)

    def play(self, name, volume=1.0, pan=0.0, variant=None):
        if not self.ok or name not in self.sounds:
            return
        bank = self.sounds[name]
        snd = bank[variant if variant is not None else random.randrange(len(bank))]
        v = max(0.0, min(1.0, volume)) * self.sfx_volume()
        if v <= 0.005:
            return
        ch = pygame.mixer.find_channel(False)
        if ch is None:
            return
        pan = max(-1.0, min(1.0, pan))
        left = v * min(1.0, 1.0 - pan)
        right = v * min(1.0, 1.0 + pan)
        ch.play(snd)
        ch.set_volume(left, right)

    def impact(self, material, speed, pan=0.0):
        if speed < 70:
            return
        vol = min(1.0, (speed / 900.0) ** 0.9)
        bank = self.sounds.get(material)
        if not bank:
            return
        # harder hits -> brighter variant
        idx = min(len(bank) - 1, int(speed / 900.0 * len(bank)))
        self.play(material, vol, pan, variant=idx)

    def set_loop(self, name, volume):
        ch = self.loop_channels.get(name)
        if ch is not None:
            ch.set_volume(max(0.0, min(1.0, volume)) * self.sfx_volume())

    def silence_loops(self):
        for ch in self.loop_channels.values():
            ch.set_volume(0.0)
