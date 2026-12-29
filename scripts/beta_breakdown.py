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


def verify_local(cases, records, failed):
    from scripts.beta_manifest import HOME, sha
    from scripts.beta_review import read

    if (
        len(cases) != 100
        or set(records) != set(cases) - failed
        or any(n != 20 for n in Counter(r["category"] for r in cases.values()).values())
    ):
        raise ValueError("Incomplete first-attempt evidence")
    for key, case in cases.items():
        job = HOME / "jobs" / key
        if (
            sha(job / "source.png") != case["sheet_sha256"]
            or read(job / "request.json") != case["request"]
        ):
            raise ValueError(f"Source changed for {key}")
        if key in failed:
            continue
        record = records[key]
        result = record["result"]
        if (
            not result.get("godot")
            or result != read(job / "result.json")
            or record["review"] != read(job / "review.json")
            or sha(job / "model.glb") != result["model_sha256"]
            or sha(HOME / "review" / "source" / (key + ".glb"))
            != result["model_sha256"]
            or not (job / "comparison.png").is_file()
        ):
            raise ValueError(f"Inconsistent local evidence for {key}")
    print(
        len(cases),
        "inputs,",
        len(records),
        "Godot models,",
        len(failed),
        "interruptions",
    )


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
    if "--verify-local" in sys.argv:
        verify_local(cases, records, failed)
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
