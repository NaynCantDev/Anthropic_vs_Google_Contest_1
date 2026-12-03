"""
HYPERBALL: ODYSSEY — Next-Gen Kinetic & Aerodynamic Ball Simulation [GOTY Edition]
Entry point. Run with:
    python main.py
"""

import ctypes
import os
import sys


def _enable_windows_dpi_awareness() -> None:
    if sys.platform == "win32":
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            try:
                ctypes.windll.user32.SetProcessDPIAware()
            except Exception:
                pass


def main() -> None:
    _enable_windows_dpi_awareness()
    # Ensure clean working directory regardless of invocation path
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    from hyperball.game import HyperballGame

    app = HyperballGame()
    app.run()


if __name__ == "__main__":
    main()
