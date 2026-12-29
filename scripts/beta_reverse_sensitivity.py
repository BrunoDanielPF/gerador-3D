"""Model a 180 degree yaw by exchanging the two precomputed camera scores."""

from pathlib import Path
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_manifest import ROOT, MANIFEST
from private_studio.orientation import decision


def run():
    docs = ROOT / "docs/experimentos"
    data = json.loads((docs / "orientation-guard.json").read_text())
    categories = {
        case["id"]: case["category"]
        for case in json.loads(MANIFEST.read_text())["cases"]
    }
    result = {}
    for k, row in data.items():
        if row["orientation_scale_failed"]:
            continue
        current = decision([row["original"], row["opposite"]])
        if current["suggested_degrees"] != row["suggested_degrees"]:
            raise ValueError("Sensitivity to rounding")
        opposite = decision([row["opposite"], row["original"]])
        group = result.setdefault(
            categories[k], dict(count=0, detected=[], paired=[], false_alarms=[])
        )
        group["count"] += 1
        if current["suggested_degrees"]:
            group["false_alarms"].append(k)
        if opposite["paired"]:
            group["paired"].append(k)
        if opposite["suggested_degrees"]:
            group["detected"].append(k)
    for category, group in result.items():
        print(
            category, len(group["detected"]), group["count"], len(group["false_alarms"])
        )
    (docs / "reverse-sensitivity.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    run()
