"""Project-scoped Maya startup hook for repeatable viewport preview rendering."""

from __future__ import annotations

import os
import traceback
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
SCENE = ROOT / "assets3d" / "maya" / "scenes" / "original_ideological_education_hall.ma"
LOG = ROOT / "assets3d" / "manifests" / "maya-viewport-preview.log"


if os.environ.get("SMARTEDU_MAYA_RENDER_BOOTSTRAP") == "1":
    import maya.utils

    def _render_previews() -> None:
        try:
            import maya.cmds as cmds

            cmds.file(str(SCENE), open=True, force=True)
            target = Path(__file__).with_name("run_render_previews_with_log.py")
            namespace = {"__name__": "__main__", "__file__": str(target)}
            exec(compile(target.read_text(encoding="utf-8"), str(target), "exec"), namespace)
            LOG.write_text(
                f"{datetime.now(timezone.utc).isoformat()} Maya startup preview completed.\n",
                encoding="utf-8",
            )
        except Exception:
            LOG.write_text(traceback.format_exc(), encoding="utf-8")

    maya.utils.executeDeferred(_render_previews)

