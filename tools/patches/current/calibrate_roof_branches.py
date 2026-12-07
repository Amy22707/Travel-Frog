"""Align roof2 branch layers with the postcard edge and roof surface."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def main():
    path = ROOT / "server/config/picture_resource_positions_json.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    rows = {
        "12": {"path": "Picture/Normal/tree03", "xy": [[73.0, 0.0]], "evidence": "local_canvas_alignment"},
        "10": {"path": "Picture/Normal/tree04", "xy": [[282.0, 280.0]], "evidence": "local_canvas_alignment"},
    }
    for rid, name in ((1068, "mumianhua_mid"), (1069, "mumianhua_xyn_mid1"), (1070, "mumianhua_xyn_mid2"), (1071, "mumianhua_xyn_mid3")):
        rows[str(rid)] = {"path": "Picture/Normal/" + name, "xy": [[0.0, -236.0]], "evidence": "aligned_with_preserved_mid2_position"}
    if all(data["positions"].get(key) == value for key, value in rows.items()):
        return
    data["positions"].update(rows)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
