"""Settings and campaign progress, persisted as JSON in the user's home folder."""
from __future__ import annotations

import json
import os

from . import config

DEFAULTS = {
    "master": 0.8,
    "music": 0.55,
    "sfx": 0.9,
    "shake": 0.8,
    "fullscreen": False,
    "show_fps": False,
    "telemetry": True,
    "guide": 1.0,           # trajectory preview length (0..1)
    "unlock_all": False,
}


class Save:
    def __init__(self, path=None):
        self.path = path or os.path.join(config.SAVE_DIR, "save.json")
        self.settings = dict(DEFAULTS)
        self.progress = {}
        self.load()

    def load(self):
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                data = json.load(f)
            self.settings.update(data.get("settings", {}))
            self.progress = data.get("progress", {})
        except (OSError, ValueError):
            pass

    def write(self):
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump({"settings": self.settings, "progress": self.progress}, f, indent=1)
            os.replace(tmp, self.path)
        except OSError:
            pass

    def record(self, level_id, strokes, gems, time_s, score):
        """Returns dict of which records were beaten."""
        p = self.progress.get(level_id)
        beaten = {"strokes": False, "gems": False, "time": False, "score": False}
        if p is None:
            p = {"strokes": strokes, "gems": gems, "time": time_s, "score": score}
            beaten = {k: True for k in beaten}
        else:
            if strokes < p["strokes"]:
                p["strokes"], beaten["strokes"] = strokes, True
            if gems > p["gems"]:
                p["gems"], beaten["gems"] = gems, True
            if time_s < p["time"]:
                p["time"], beaten["time"] = time_s, True
            if score > p.get("score", 0):
                p["score"], beaten["score"] = score, True
        self.progress[level_id] = p
        self.write()
        return beaten

    def best(self, level_id):
        return self.progress.get(level_id)

    def medals(self, level_id, par, gem_total):
        p = self.progress.get(level_id)
        if not p:
            return 0
        m = 1
        if p["strokes"] <= par:
            m += 1
        if p["gems"] >= gem_total:
            m += 1
        return m

    def reset_progress(self):
        self.progress = {}
        self.write()
