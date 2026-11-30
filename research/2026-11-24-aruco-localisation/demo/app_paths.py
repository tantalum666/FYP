"""Standalone checkout entry points share the application engine and station assets."""
from pathlib import Path
import sys

DEMO = Path(__file__).resolve().parent
DESK = DEMO.parents[2] / "desk-companion"
sys.path.insert(0, str(DESK / "backend"))
STATION = DESK / "frontend" / "src" / "workspace" / "media" / "station"
