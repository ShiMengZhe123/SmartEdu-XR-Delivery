"""Execute viewport previews and persist any Maya runtime error."""

from __future__ import annotations

import traceback
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
LOG_PATH = ROOT / "assets3d" / "manifests" / "maya-viewport-preview.log"
TARGET = Path(__file__).with_name("render_viewport_previews.py")


try:
    exec(
        compile(TARGET.read_text(encoding="utf-8"), str(TARGET), "exec"),
        {"__name__": "__main__", "__file__": str(TARGET)},
    )
    LOG_PATH.write_text(
        f"{datetime.now(timezone.utc).isoformat()} Viewport preview command completed.\n",
        encoding="utf-8",
    )
except Exception:
    LOG_PATH.write_text(traceback.format_exc(), encoding="utf-8")
    raise

