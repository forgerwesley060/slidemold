"""Application identity and read-only resources in source and packaged builds."""
from pathlib import Path
import sys

APP_NAME = "幻灯模具"
VERSION = "1.0.0"


def resource_path(*parts):
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return base.joinpath(*parts)
