"""Refresh Maya source copies and hashes after an approved source restoration."""

import csv
import hashlib
import json
import shutil
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DELIVERY = ROOT / "delivery" / "\u4e2d\u6587\u8d44\u4ea7\u4ea4\u4ed8"
manifest_path = DELIVERY / "\u6a21\u578b\u8d44\u4ea7\u6e05\u5355.json"
records = json.loads(manifest_path.read_text(encoding="utf-8"))


def digest(path):
    value = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


for record in records:
    if not record["delivery_path"].lower().endswith(".ma"):
        continue
    source = ROOT / record["runtime_source"]
    target = DELIVERY / record["delivery_path"]
    shutil.copy2(source, target)
    record["bytes"] = target.stat().st_size
    record["sha256"] = digest(target)

manifest_path.write_text(
    json.dumps(records, ensure_ascii=False, indent=2),
    encoding="utf-8",
)
csv_path = DELIVERY / "\u6a21\u578b\u540d\u79f0\u4e0e\u8def\u5f84\u5bf9\u7167\u8868.csv"
with csv_path.open("w", encoding="utf-8-sig", newline="") as handle:
    writer = csv.DictWriter(handle, fieldnames=list(records[0]))
    writer.writeheader()
    writer.writerows(records)
print(f"refreshed {sum(1 for item in records if item['delivery_path'].lower().endswith('.ma'))} Maya sources")
