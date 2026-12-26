"""Ensure tests resolve the FILCAST application modules under ../app directly."""
from pathlib import Path
import sys

APP_DIR = str(Path(__file__).resolve().parent.parent / "app")
if APP_DIR not in sys.path:
    sys.path.insert(0, APP_DIR)
