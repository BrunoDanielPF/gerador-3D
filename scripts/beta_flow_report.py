"""Aggregate independent projection scores without counting visual approvals."""

from collections import Counter
from pathlib import Path
import sys
import json
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_flow import CASES, ROOT
from private_studio.flow_paint import MODES, choose, verify, DIAGONALS, errors_by_view


def report(rows):
    source = [choose(r) for r in rows]
    checked = [verify(r) for r in rows]
    summary = dict(
        count=len(rows), proposed=dict(Counter(source)), retained=dict(Counter(checked))
    )
    data = np.stack([errors_by_view(r, DIAGONALS) for r in rows])
    for mode in [*MODES[1:], "proposed", "retained"]:
        names = (
            source
            if mode == "proposed"
            else checked
            if mode == "retained"
            else [mode] * len(rows)
        )
        result = data[np.arange(len(rows)), [MODES.index(k) for k in names]]
        delta = result - data[:, 0]
        summary[mode + "_scores"] = dict(
            mean_change=delta.mean((0, 1)).round(6).tolist(),
            improved_means=int((delta.mean(1) < 0).all(1).sum()),
            all_four=int(((delta <= 0).all((1, 2)) & (delta.mean(1) < 0).all(1)).sum()),
            worse_views=int((delta > 0).any(2).sum()),
        )
    return summary


def reimport(records, godot):
    """Check whether the choices made at 512 px survive engine reimport at 768 px."""
    comparison = {}
    for key, views in godot.items():
        scores = records[key]["errors"]
        planned = choose(scores)
        accepted = verify(scores)
        errors = {
            r: {m: [v["rgb"], v["edges"]] for m, v in modes.items()}
            for r, modes in views.items()
        }
        diagonals = errors_by_view(errors, DIAGONALS)
        delta = diagonals[MODES.index(planned)] - diagonals[0]
        comparison[key] = dict(
            planned=planned,
            accepted=accepted,
            worse_diagonals=int((delta > 0).any(1).sum()),
            delta=delta.mean(0).tolist(),
        )
    return comparison


def run():
    directory = ROOT / "docs/experimentos"
    records = json.loads((directory / "flow.json").read_text())
    ids = {c["id"]: c["category"] for c in CASES}
    if len(ids) != 100 or {k: v["category"] for k, v in records.items()} != ids:
        raise ValueError("Incomplete control set")
    result = {}
    for cat in [*sorted(set(ids.values())), "total"]:
        rows = [
            r["errors"] for r in records.values() if cat in ("total", r["category"])
        ]
        result[cat] = report(rows)
        if len(rows) != (100 if cat == "total" else 20):
            raise ValueError("Sample imbalance")
    result["godot"] = reimport(
        records, json.loads((directory / "flow-godot.json").read_text())
    )
    (directory / "flow-summary.json").write_text(json.dumps(result, indent=2) + "\n")
    print(result["total"])


if __name__ == "__main__":
    run()
