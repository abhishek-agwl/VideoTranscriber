#!/usr/bin/env python3
"""Thin double-click launcher used when a frozen PyInstaller build is unavailable."""
from pathlib import Path
import sys

resources = Path(__file__).resolve().parent.parent / "Resources"
sys.path.insert(0, str(resources))
from app.server import run

run(open_browser=True)
