"""Entry point for Vercel. Locally, run: python3 -m app.main"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app import main  # noqa: E402


class handler(main.handler):
    pass
