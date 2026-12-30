"""Maya GUI entry that renders one curriculum candidate and exits."""

from pathlib import Path
import os
import runpy
import traceback

import maya.cmds as cmds


PROJECT = Path(__file__).resolve().parents[3]
scene_id = os.environ["SMARTEDU_SCENE_ID"]
output = PROJECT / "delivery" / "3d" / scene_id
log = PROJECT / "collaboration" / "feedback" / f"{scene_id}-gui-render.log"
log.parent.mkdir(parents=True, exist_ok=True)
log.unlink(missing_ok=True)
try:
    os.environ["SMARTEDU_SCENE_OUTPUT"] = str(output)
    runpy.run_path(
        str(PROJECT / "assets3d" / "maya" / "scripts" / "render_curriculum_scene_viewport.py"),
        run_name="__main__",
    )
except Exception:
    log.write_text(traceback.format_exc(), encoding="utf-8")
    raise
finally:
    cmds.quit(force=True)
