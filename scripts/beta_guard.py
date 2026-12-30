"""Run the private variant selector on a local historical export."""

import sys
from pathlib import Path
import json
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from private_studio.paint import proposals


def audit(folder):
    stats, images = proposals(folder, "model")
    if not stats or not stats.get("source_guard"):
        raise ValueError("No source comparison")
    report = stats["source_guard"]
    report["selected"] = stats["selected"]
    report["changed"] = int(
        np.any(
            np.asarray(images["original"]) != np.asarray(images["anchored"]), axis=2
        ).sum()
    )
    for key in ("original", "anchored"):
        report[key] = stats["scores"][key]
    return report


if __name__ == "__main__":
    print(json.dumps(audit(Path(sys.argv[1])), indent=2))
