"""Create the Chinese asset-library display catalog from the delivery manifest."""

import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
delivery = ROOT / "delivery" / "\u4e2d\u6587\u8d44\u4ea7\u4ea4\u4ed8"
records = json.loads((delivery / "模型资产清单.json").read_text(encoding="utf-8"))
seen = set()
rows = []
for record in records:
    if record["kind"] != "model":
        continue
    key = record["asset_id"]
    if key in seen:
        continue
    seen.add(key)
    rows.append(
        {
            "asset_id": key,
            "display_name": record["display_name"],
            "category": "三维模型",
            "delivery_path": record["delivery_path"],
            "runtime_source": record["runtime_source"],
        }
    )
rows.sort(key=lambda item: item["asset_id"])
output = delivery / "素材库显示名称表.csv"
with output.open("w", encoding="utf-8-sig", newline="") as handle:
    writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
print(output)
