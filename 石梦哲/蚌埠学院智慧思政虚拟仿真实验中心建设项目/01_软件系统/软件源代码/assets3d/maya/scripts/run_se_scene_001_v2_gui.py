"""Launch the V2 Viewport 2.0 preview capture in a Maya GUI session."""

from pathlib import Path
import os
import runpy
import traceback

import maya.cmds as cmds


PROJECT = Path(__file__).resolve().parents[3]
OUTPUT = PROJECT / "delivery" / "3d" / "SE-SCENE-001-V2-candidate-09"
LOG = PROJECT / "collaboration" / "feedback" / "SE-SCENE-001-V2-gui-render.log"

LOG.unlink(missing_ok=True)
try:
    os.environ["SMARTEDU_V2_OUTPUT"] = str(OUTPUT)
    runpy.run_path(
        str(PROJECT / "assets3d" / "maya" / "scripts" / "render_se_scene_001_v2_viewport.py"),
        run_name="__main__",
    )
except Exception:
    LOG.write_text(traceback.format_exc(), encoding="utf-8")
    raise
finally:
    cmds.quit(force=True)
