"""
scripts/run_dashboard.py — Launch TerraPulse Local Analytical Dashboard.

Runs the local FastAPI dashboard server on http://localhost:8000.

Usage:
  python scripts/run_dashboard.py [--port 8000] [--host 127.0.0.1]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import uvicorn
from terrapulse.dashboard.app import app


def main() -> None:
    parser = argparse.ArgumentParser(description="Run TerraPulse Analytical Dashboard")
    parser.add_argument("--host", type=str, default="127.0.0.1", help="Host interface (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8000, help="Port (default: 8000)")
    args = parser.parse_args()

    print("\n" + "=" * 70)
    print(f"  TerraPulse Dashboard starting on http://{args.host}:{args.port}")
    print("  Press Ctrl+C to stop.")
    print("=" * 70 + "\n")

    uvicorn.run(app, host=args.host, port=args.port, log_level="info")


if __name__ == "__main__":
    main()
