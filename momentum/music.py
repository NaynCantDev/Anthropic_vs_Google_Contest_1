"""Procedural soundtrack.

Each world gets its own seamless loop (pads, arpeggios, bass, drums, side-chain
pump and a circular-convolution reverb so the tail wraps around the loop
point).  Tracks are rendered in a background thread and cached as WAV files.
"""
from __future__ import annotations

import math
import os
import threading
import wave

import numpy as np
import pygame

from . import config

SR = 32000
VERSION = 3

SONGS = {
    "menu": dict(bpm=100, chords=[[57, 60, 64, 67], [53, 57, 60, 64], [48, 55, 60, 64],
                                  [55, 59, 62, 67]], arp="tri", pattern=[0, 1, 2, 3, 2, 1, 2, 3],
                 drums=1, seed=1, bright=1.0),
    "grounds": dict(bpm=112, chords=[[50, 57, 60, 64, 65], [46, 53, 57, 60, 62],
                                     [53, 57, 60, 65], [48, 55, 59, 64]], arp="saw",
                    pattern=[0, 2, 1, 3, 2, 4, 3, 1], drums=2, seed=2, bright=1.1),
    "glacier": dict(bpm=92, chords=[[52, 56, 59, 63, 66], [49, 56, 59, 64], [45, 52, 56, 61],
                                    [47, 54, 59, 63]], arp="bell", pattern=[0, 2, 4, 3, 1, 3, 2, 4],
                    drums=1, seed=3, bright=0.9),
    "dunes": dict(bpm=98, chords=[[55, 58, 62, 65], [51, 55, 58, 62], [46, 53, 58, 62],
                                  [53, 57, 60, 65]], arp="pluck", pattern=[0, 1, 2, 3, 1, 2, 3, 2],
                  drums=2, seed=4, bright=1.0),
    "core": dict(bpm=124, chords=[[53, 56, 60, 63], [49, 53, 56, 60], [44, 51, 56, 60],
                                  [51, 55, 58, 63]], arp="square", pattern=[0, 3, 1, 2, 0, 3, 2, 1],
                 drums=3, seed=5, bright=1.2),
}
ORDER = ["menu", "grounds", "glacier", "dunes", "core"]


def midi_hz(m):
    return 440.0 * 2 ** ((m - 69) / 12.0)


def _table(kind, size=2048):
    ph = np.arange(size) / size * 2 * math.pi
    out = np.zeros(size, np.float64)
    if kind == "saw":
        for n in range(1, 16):
            out += np.sin(ph * n) / n
    elif kind == "square":
        for n in range(1, 16, 2):
            out += np.sin(ph * n) / n
    elif kind == "tri":
        for i, n in enumerate(range(1, 12, 2)):
            out += ((-1) ** i) * np.sin(ph * n) / (n * n)
    elif kind == "warm":
        for n in range(1, 7):
            out += np.sin(ph * n) / (n ** 1.5)
    else:
        out = np.sin(ph)
    return (out / np.max(np.abs(out))).astype(np.float32)


TABLES = {}


def osc(kind, freq, n, detune=0.0, phase=0.0):
    t = TABLES.get(kind)
    if t is None:
        t = TABLES[kind] = _table(kind)
    idx = (phase + np.arange(n) * (freq * (1 + detune) / SR)) % 1.0
    return t[(idx * len(t)).astype(np.int32)]


class Mixer:
    def __init__(self, n):
        self.n = n
        self.L = np.zeros(n, np.float32)
        self.R = np.zeros(n, np.float32)
        self.wetL = np.zeros(n, np.float32)
        self.wetR = np.zeros(n, np.float32)

    def add(self, start, sig, pan=0.0, wet=0.0, gain=1.0):
        start = int(start) % self.n
        gl = gain * math.cos((pan + 1) * math.pi / 4)
        gr = gain * math.sin((pan + 1) * math.pi / 4)
        m = len(sig)
        pos = 0
        while pos < m:
            s0 = (start + pos) % self.n
            take = min(m - pos, self.n - s0)
            chunk = sig[pos:pos + take]
            self.L[s0:s0 + take] += chunk * gl
            self.R[s0:s0 + take] += chunk * gr
            if wet:
                self.wetL[s0:s0 + take] += chunk * gl * wet
                self.wetR[s0:s0 + take] += chunk * gr * wet
            pos += take


def render_song(name):
    spec = SONGS[name]
    rng = np.random.default_rng(spec["seed"])
    bpm = spec["bpm"]
    beat = 60.0 / bpm
    bars = 16
    n = int(round(bars * 4 * beat * SR))
    mix = Mixer(n)
    bs = beat * SR
    chords = spec["chords"]
    duck = np.ones(n, np.float32)

    # drums --------------------------------------------------------------
    def kick():
        d = int(0.38 * SR)
        t = np.arange(d) / SR
        f = 45 + 110 * np.exp(-t * 32)
        s = np.sin(np.cumsum(f) / SR * 2 * math.pi) * np.exp(-t / 0.16)
        s[:40] += np.linspace(0.6, 0, 40)
        return s.astype(np.float32)

    def snare():
        d = int(0.25 * SR)
        t = np.arange(d) / SR
        nz = rng.uniform(-1, 1, d)
        nz = nz - np.concatenate([[0], nz[:-1]]) * 0.7
        s = nz * np.exp(-t / 0.07) * 0.6 + np.sin(2 * math.pi * 190 * t) * np.exp(-t / 0.05) * 0.5
        return s.astype(np.float32)

    def hat(open_=False):
        d = int((0.18 if open_ else 0.05) * SR)
        t = np.arange(d) / SR
        nz = rng.uniform(-1, 1, d)
        nz = nz - np.concatenate([[0], nz[:-1]])
        return (nz * np.exp(-t / (0.06 if open_ else 0.012)) * 0.3).astype(np.float32)

    K, S, H, HO = kick(), snare(), hat(), hat(True)
    level = spec["drums"]
    for bar in range(bars):
        section = "intro" if bar < 4 else ("break" if bar >= 12 else "full")
        for b in range(4):
            st = (bar * 4 + b) * bs
            if section == "full" or (section == "break" and b % 2 == 0 and level >= 2):
                mix.add(st, K, 0, 0.0, 0.95)
                kl = int(0.25 * SR)
                s0 = int(st) % n
                e = 1 - 0.55 * np.exp(-np.arange(kl) / SR / 0.11)
                end = min(n, s0 + kl)
                duck[s0:end] = np.minimum(duck[s0:end], e[:end - s0])
            if section == "full" and b in (1, 3):
                mix.add(st, S, 0.05, 0.18, 0.55)
            if section != "intro" or level >= 3:
                mix.add(st + bs / 2, HO if (level >= 2 and b == 3) else H, 0.3, 0.0, 0.5)
                if level >= 3 and section == "full":
                    mix.add(st + bs / 4, H, -0.3, 0.0, 0.3)
                    mix.add(st + bs * 3 / 4, H, -0.3, 0.0, 0.3)

    # pads ----------------------------------------------------------------
    padbuf = Mixer(n)
    for bar in range(bars):
        ch = chords[bar % len(chords)]
        st = bar * 4 * bs
        dur = int(4 * bs + 0.8 * SR)
        t = np.arange(dur) / SR
        env = np.clip(t / 0.35, 0, 1) * np.clip((4 * beat + 0.8 - t) / 0.8, 0, 1)
        for i, m in enumerate(ch):
            f = midi_hz(m)
            for dt_, pan in ((-0.0025, -0.5), (0.0025, 0.5)):
                sig = osc("warm", f, dur, dt_, rng.random()) * env * 0.11
                padbuf.add(st, sig, pan, 0.55)
    mix.L += padbuf.L * duck
    mix.R += padbuf.R * duck
    mix.wetL += padbuf.wetL
    mix.wetR += padbuf.wetR

    # bass ----------------------------------------------------------------
    for bar in range(4, bars):
        root = chords[bar % len(chords)][0] - 12
        if root > 45:
            root -= 12
        for e8 in range(8):
            if e8 % 2 == 0 or (spec["drums"] >= 2 and e8 in (3, 7)):
                st = (bar * 4 * bs) + e8 * bs / 2
                d = int(bs / 2 * 0.95)
                t = np.arange(d) / SR
                f = midi_hz(root + (12 if e8 == 7 else 0))
                s = np.sin(2 * math.pi * f * t) + 0.35 * np.sin(4 * math.pi * f * t)
                s = np.tanh(s * 1.6) * np.exp(-t / 0.22) * np.clip(t / 0.004, 0, 1) * 0.36
                mix.add(st, s.astype(np.float32), 0.0, 0.0, 1.0)

    # arpeggio --------------------------------------------------------------
    arp_kind = spec["arp"]
    pattern = spec["pattern"]
    for bar in range(bars):
        if bar < 2:
            continue
        ch = sorted(chords[bar % len(chords)])
        tones = ch + [x + 12 for x in ch]
        for s16 in range(16):
            if bar >= 12 and s16 % 2 == 1:
                continue
            idx = pattern[s16 % len(pattern)] % len(tones)
            m = tones[idx] + 12
            st = bar * 4 * bs + s16 * bs / 4
            d = int(0.42 * SR)
            t = np.arange(d) / SR
            f = midi_hz(m)
            if arp_kind == "bell":
                s = (np.sin(2 * math.pi * f * t) + 0.5 * np.sin(2 * math.pi * f * 2.76 * t) *
                     np.exp(-t / 0.08)) * np.exp(-t / 0.3)
            else:
                tbl = {"tri": "tri", "saw": "saw", "pluck": "warm", "square": "square"}[arp_kind]
                s = osc(tbl, f, d) * np.exp(-t / (0.09 if arp_kind != "pluck" else 0.13))
            s = s * np.clip(t / 0.003, 0, 1) * 0.085 * spec["bright"]
            acc = 1.25 if s16 % 4 == 0 else 1.0
            pan = math.sin(s16 / 16 * 2 * math.pi) * 0.6
            mix.add(st, s.astype(np.float32), pan, 0.4, acc)

    # reverb: circular convolution so the tail wraps seamlessly --------------
    ir_len = int(2.4 * SR)
    t = np.arange(ir_len) / SR
    for wet, out, seed in ((mix.wetL, "L", 11), (mix.wetR, "R", 12)):
        r = np.random.default_rng(seed)
        ir = r.uniform(-1, 1, ir_len) * np.exp(-t / 0.55)
        ir[:int(0.012 * SR)] = 0
        irp = np.zeros(n, np.float32)
        irp[:min(n, ir_len)] = ir[:n]
        conv = np.fft.irfft(np.fft.rfft(wet) * np.fft.rfft(irp), n).astype(np.float32)
        conv *= 0.06
        if out == "L":
            mix.L += conv
        else:
            mix.R += conv

    stereo = np.stack([mix.L, mix.R], axis=1)
    stereo = np.tanh(stereo * 1.1)
    stereo /= max(1e-6, np.max(np.abs(stereo))) / 0.82
    return (stereo * 32767).astype(np.int16)


def song_path(name):
    return os.path.join(config.CACHE_DIR, f"music_{name}_v{VERSION}.wav")


def write_wav(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with wave.open(tmp, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(np.ascontiguousarray(data).tobytes())
    os.replace(tmp, path)


class Music:
    def __init__(self, settings, enabled=True):
        self.settings = settings
        self.enabled = enabled and bool(pygame.mixer.get_init())
        self.current = None
        self.wanted = None
        self.lock = threading.Lock()
        self.ready = set()
        for name in ORDER:
            if os.path.exists(song_path(name)):
                self.ready.add(name)
        self.thread = None
        self.fade = 1.0
        self.duck_amt = 1.0
        self.duck_target = 1.0
        if self.enabled:
            self.thread = threading.Thread(target=self._worker, daemon=True)
            self.thread.start()

    def _worker(self):
        for name in ORDER:
            if name in self.ready:
                continue
            try:
                data = render_song(name)
                write_wav(song_path(name), data)
                with self.lock:
                    self.ready.add(name)
            except Exception as exc:  # never let music crash the game
                print("music render failed:", name, exc)

    def volume(self):
        s = self.settings
        return s.get("master", 0.8) * s.get("music", 0.6)

    def all_ready(self):
        with self.lock:
            return len(self.ready) == len(ORDER)

    def play(self, name):
        self.wanted = name

    def update(self, dt=1 / 60):
        if not self.enabled:
            return
        if self.wanted is not None and self.wanted != self.current:
            with self.lock:
                ok = self.wanted in self.ready
            if ok:
                if self.current is not None and self.fade > 0.0:
                    # manual fade-out of the previous track
                    self.fade = max(0.0, self.fade - dt / 0.45)
                    pygame.mixer.music.set_volume(self.volume() * self.fade * self.duck_amt)
                    if self.fade > 0.0:
                        return
                try:
                    pygame.mixer.music.load(song_path(self.wanted))
                    pygame.mixer.music.set_volume(self.volume() * self.duck_amt)
                    pygame.mixer.music.play(-1, fade_ms=1200)
                    self.current = self.wanted
                    self.fade = 1.0
                except Exception as exc:
                    print("music play failed:", exc)
                    self.enabled = False
                return
        if self.current:
            target = self.duck_target
            self.duck_amt += (target - self.duck_amt) * min(1.0, dt * 4)
            pygame.mixer.music.set_volume(self.volume() * self.duck_amt)

    def duck(self, amount):
        self.duck_target = amount
