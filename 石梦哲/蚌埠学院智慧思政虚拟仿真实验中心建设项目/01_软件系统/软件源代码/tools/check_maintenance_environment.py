"""Read-only checks for the SmartEdu maintenance entry point."""
from pathlib import Path
import json
import os
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def main():
    print("正在检查 SmartEdu XR 研发环境。", flush=True)
    if sys.version_info[:2] != (3, 12):
        print(f"项目需要 Python 3.12，当前为 {sys.version.split()[0]}。")
        return 1
    catalog = json.loads((ROOT / "delivery/3d/catalog.json").read_text(encoding="utf-8"))
    scenes = catalog["scenes"]
    assert {row["scene_id"] for row in scenes} == {f"SE-SCENE-{i:03d}" for i in range(1, 11)}
    for row in scenes:
        folder = ROOT / row["final"]["folder"]
        manifest = json.loads((folder / "reports/animation-manifest.json").read_text(encoding="utf-8"))
        for entry in (manifest["model"]["file"], manifest["full_fbx"],
                      manifest["runtime_glb"], manifest["mobile"]["file"]):
            with (folder / entry).open("rb") as asset:
                if asset.read(80).startswith(b"version https://git-lfs.github.com/spec/v1"):
                    print(f"素材仍为指针，请从经校验的交付包恢复原文件。{row['scene_id']} {entry}")
                    return 1
    maya = Path(os.environ.get("SMARTEDU_MAYA_EXE", r"E:\Maya2025\bin\maya.exe"))
    print(f"十馆正式 Maya、FBX、桌面及移动 GLB 文件可读。Maya 2025 {'已找到' if maya.is_file() else '未找到'}。", flush=True)
    return subprocess.call([sys.executable, "manage.py", "check"], cwd=ROOT)


if __name__ == "__main__":
    raise SystemExit(main())
