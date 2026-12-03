"""MOMENTUM — a ball physics odyssey.

Run:  python main.py            (title screen)
      python main.py --lab      (straight into the Physics Lab)
      python main.py --level=2-1
"""
import sys

if sys.version_info < (3, 8):
    sys.exit("MOMENTUM needs Python 3.8+")

try:
    import numpy  # noqa: F401
    import pygame  # noqa: F401
except ImportError as exc:  # pragma: no cover
    sys.exit(f"Missing dependency: {exc.name}. Install with:  pip install -r requirements.txt")

from momentum.app import main

if __name__ == "__main__":
    main()
