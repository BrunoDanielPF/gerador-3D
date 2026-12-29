"""Select at LOD0 only, then audit on LOD1/2. No per-model hand settings."""

import json
import itertools
import numpy as np
from PIL import Image
from beta_chassis_fit import TREAD, OUT, SOURCES, ROLES, ROOT, export, godot
from beta_chassis_review import normalized, framing, compare
from beta_chassis_levels import BASE as LEVELS

BASE = OUT / "search"


def render(plans, choices, levels):
    src = BASE / "source"
    src.mkdir(parents=True, exist_ok=True)
    items = []
    for k, options in choices.items():
        for i in levels:
            for label, (x, y) in options.items():
                if label in ("22", "44"):
                    continue
                plan = plans[k].copy()
                plan["scale"] = (
                    1 + np.array([x, y]) * (np.array(plan["scale"]) - 1)
                ).tolist()
                tag = f"{k}-{i}-{label}"
                export(
                    TREAD / k / "pack" / f"motion-{i}.glb", src / (tag + ".glb"), plan
                )
                items.append(dict(id=tag, unlit=True))
    (BASE / "sources.json").write_text(json.dumps(items))
    if items:
        godot(BASE, "render_beta.gd", [], False)


def pics(k, i, label):
    mapping = {"22": "half", "44": "full", "before": "before"}
    path = (
        (LEVELS if label in mapping else BASE)
        / "renders"
        / f"{k}-{i}-{mapping.get(label, label)}.png"
    )
    with Image.open(path) as im:
        for v in range(8):
            x, y = v % 4 * 768, v // 4 * 768
            tile = im.crop((x, y, x + 768, y + 768))
            yield normalized(tile, framing(tile))


def score(k, i, labels):
    refs = []
    for role in ROLES:
        with Image.open(SOURCES[k] / "references" / (role + ".png")) as im:
            refs.append(normalized(im.convert("RGBA"), framing(im)))
    before = list(pics(k, i, "before"))
    rows = {}
    for label in labels:
        scores = np.array(
            [compare(*p) for p in zip(refs, before, pics(k, i, label), strict=True)]
        )
        delta = scores[:, 1] - scores[:, 0]
        rows[label] = dict(
            mean=delta.mean(0).tolist(),
            worst=[float(delta[:, 0].min()), *delta[:, 1:].max(0).tolist()],
            passed=bool(
                (delta[:, 0] >= 0).all()
                and (delta[:, 1:] <= 0).all()
                and delta[:, 1].mean() < 0
            ),
        )
    return rows


def run():
    plans = json.loads((OUT / "plan.json").read_text())
    # Require improvements in projected aspect for all views before exploring strength.
    options = {
        k: {
            f"{x}{y}": (x / 4, y / 4) for x, y in itertools.product([2, 3, 4], repeat=2)
        }
        for k, p in plans.items()
        if (abs(np.array(p["final"])) < abs(np.array(p["initial"]))).all()
    }
    render(plans, options, [0])
    report = {}
    winners = {}
    for k in plans:
        if k not in options:
            report[k] = dict(reason="aspect")
            continue
        rows = score(k, 0, options[k])
        chosen = min(
            (name for name, v in rows.items() if v["passed"]),
            key=lambda name: rows[name]["mean"][1],
            default=None,
        )
        report[k] = dict(scores=rows, choice=chosen)
        print(k, chosen, flush=True)
        if chosen:
            winners[k] = {chosen: options[k][chosen]}
    render(plans, winners, [1, 2])
    for k, labels in winners.items():
        label = report[k]["choice"]
        report[k]["checks"] = [score(k, i, labels)[label] for i in (1, 2)]
        print(k, report[k]["checks"])
    (ROOT / "docs/experimentos/chassis-search.json").write_text(
        json.dumps(report, indent=2) + "\n"
    )


if __name__ == "__main__":
    run()
