"""Maya GUI wrapper for the digital-human viewport render."""

from pathlib import Path
import os
import runpy
import traceback

import maya.cmds as cmds

project = Path(__file__).resolve().parents[3]
out = project / "delivery" / "3d" / "SE-DIGITAL-HUMAN-001"
log = project / "collaboration" / "feedback" / "SE-DIGITAL-HUMAN-001-gui-render.log"
log.parent.mkdir(parents=True, exist_ok=True)
try:
    os.environ["SMARTEDU_DIGITAL_HUMAN_OUTPUT"] = str(out)
    runpy.run_path(
        str(project / "assets3d" / "maya" / "scripts" / "render_digital_human_viewport.py"),
        run_name="__main__",
    )
except Exception:
    log.write_text(traceback.format_exc(), encoding="utf-8")
    raise
finally:
    cmds.quit(force=True)
