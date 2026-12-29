"""Cross-check committed visual decisions, counting each failed criterion once per model."""

from collections import Counter
from pathlib import Path
import sys
import json

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_manifest import ROOT, MANIFEST
from scripts.beta_review import decisions, verdict, first_attempt, interruptions


def summarize(cases, reviews):
    stats = {}
    for key, record in reviews.items():
        case = cases[key]
        result, review = record["result"], record["review"]
        expected = decisions(case["request"]["animated_parts"])
        views = review["views"]
        if (
            result["id"] != key
            or not result.get("model_sha256")
            or review["model_sha256"] != result["model_sha256"]
            or set(views) != set(expected)
        ):
            raise ValueError(key)
        errors = set()
        for role, fields in expected.items():
            for field in fields:
                value = views[role].get(field)
                if type(value) is not bool:
                    raise ValueError((key, role, field))
                if not value:
                    errors.add(field)
        for category in ("all", case["category"]):
            totals = stats.setdefault(category, Counter())
            totals["reviewed"] += 1
            totals[verdict(case, result, review)] += 1
            totals["motion_requested"] += int(case["request"]["animated_parts"])
            totals["missing_motion"] += int(result["stage"] == "missing-motion")
            totals.update(sorted(errors))
            if errors == {"paint"}:
                totals["only_paint"] += 1
    return stats


def main():
    folder = ROOT / "docs/experimentos"
    records = {}
    for path in sorted(folder.glob("beta-*.json")):
        batch = json.loads(path.read_text(encoding="utf-8-sig"))
        if records.keys() & batch.keys():
            raise ValueError("Duplicate review")
        records.update(batch)
    cases = {
        c["id"]: c
        for c in json.loads(MANIFEST.read_text(encoding="utf-8-sig"))["cases"]
    }
    history = interruptions()
    failed = {key for key, case in cases.items() if first_attempt(case, None, history)}
    stats = summarize(
        cases, {key: record for key, record in records.items() if key not in failed}
    )
    for key in failed:
        for group in ("all", cases[key]["category"]):
            stats.setdefault(group, Counter()).update(["failed", "interrupted"])
    print(stats)
    (folder / "review-counts.json").write_text(
        json.dumps(stats, indent=2, sort_keys=True) + "\n"
    )


if __name__ == "__main__":
    main()
