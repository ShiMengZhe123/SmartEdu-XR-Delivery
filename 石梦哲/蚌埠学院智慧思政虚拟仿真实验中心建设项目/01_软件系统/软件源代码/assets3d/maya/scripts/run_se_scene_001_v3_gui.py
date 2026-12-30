"""Maya GUI wrapper for SE-SCENE-001 V3 preview rendering."""

from pathlib import Path
import os
import runpy
import traceback

import maya.cmds as cmds

PROJECT = Path(__file__).resolve().parents[3]
OUTPUT = PROJECT / "delivery" / "3d" / "SE-SCENE-001-V3-candidate-05"
LOG = PROJECT / "collaboration" / "feedback" / "SE-SCENE-001-V3-candidate-05-gui-render.log"
LOG.unlink(missing_ok=True)
try:
    os.environ["SMARTEDU_V3_OUTPUT"] = str(OUTPUT)
    runpy.run_path(
        str(PROJECT / "assets3d" / "maya" / "scripts" / "render_se_scene_001_v3_viewport.py"),
        run_name="__main__",
    )
except Exception:
    LOG.write_text(traceback.format_exc(), encoding="utf-8")
    raise
finally:
    cmds.quit(force=True)
