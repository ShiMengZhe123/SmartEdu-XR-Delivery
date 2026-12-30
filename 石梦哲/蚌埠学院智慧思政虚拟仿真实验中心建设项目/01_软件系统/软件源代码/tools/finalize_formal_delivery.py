"""Copy final ZIPs into the formal delivery directory and index hashes."""

import hashlib
import json
import shutil
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
COMMIT = (
    __import__("subprocess")
    .check_output(["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"], text=True)
    .strip()
)
OUTGOING = ROOT / "collaboration" / "outgoing"
FORMAL = ROOT / "delivery" / "\u6b63\u5f0f\u4ea4\u4ed8" / "SmartEdu-XR-V1.0"
(FORMAL / "\u6e90\u7801\u5305").mkdir(parents=True, exist_ok=True)
(FORMAL / "\u8d44\u4ea7\u538b\u7f29\u5305").mkdir(parents=True, exist_ok=True)


def digest(path):
    value = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


files = []
for source in sorted(OUTGOING.glob(f"*{COMMIT}.zip")):
    if "-source-" in source.name:
        target = FORMAL / "\u6e90\u7801\u5305" / source.name
    elif "-models-" in source.name:
        target = FORMAL / "\u8d44\u4ea7\u538b\u7f29\u5305" / source.name
    else:
        continue
    shutil.copy2(source, target)
    files.append(
        {
            "file": target.relative_to(FORMAL).as_posix(),
            "bytes": target.stat().st_size,
            "sha256": digest(target),
        }
    )

windows = FORMAL / "Windows\u5ba2\u6237\u7aef" / "SmartEdu-XR-Windows-1.0.0-win-x64.zip"
if windows.is_file():
    files.append(
        {
            "file": windows.relative_to(FORMAL).as_posix(),
            "bytes": windows.stat().st_size,
            "sha256": digest(windows),
        }
    )

(FORMAL / "\u4ea4\u4ed8\u5305\u6e05\u5355.json").write_text(
    json.dumps({"commit": COMMIT, "files": files}, ensure_ascii=False, indent=2),
    encoding="utf-8",
)
(FORMAL / "SHA256SUMS.txt").write_text(
    "\n".join(f"{item['sha256']}  {item['file']}" for item in files) + "\n",
    encoding="utf-8",
)
print(json.dumps({"commit": COMMIT, "files": files}, ensure_ascii=False, indent=2))
