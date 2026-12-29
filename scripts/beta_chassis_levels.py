"""Compare rest images at three LODs and two strengths on identical cameras."""

import json
import numpy as np
from PIL import Image
from beta_chassis_fit import OUT, TREAD, SOURCES, ROOT, godot, export, ROLES
from beta_chassis_review import normalized, framing, compare

BASE = OUT / "levels"


def prepare():
    plans = json.loads((OUT / "plan.json").read_text())
    src = BASE / "source"
    src.mkdir(parents=True, exist_ok=True)
    items = []
    for k in SOURCES:
        for i in range(3):
            original = TREAD / k / "pack" / f"motion-{i}.glb"
            for label, s in [("before", 0), ("half", 0.5), ("full", 1)]:
                tag = f"{k}-{i}-{label}"
                dest = src / (tag + ".glb")
                if not s:
                    dest.write_bytes(original.read_bytes())
                else:
                    plan = plans[k].copy()
                    plan["scale"] = (1 + s * (np.array(plan["scale"]) - 1)).tolist()
                    export(original, dest, plan)
                    if s == 1:
                        rig = k if k in ["capy", "cat"] else "car"
                        if (
                            dest.read_bytes()
                            != (OUT / k / rig / original.name).read_bytes()
                        ):
                            raise ValueError("Different replay")
                items.append(dict(id=tag, unlit=True))
    (BASE / "sources.json").write_text(json.dumps(items))
    godot(BASE, "render_beta.gd", [], False)


def audit():
    report = {}
    for key, folder in SOURCES.items():
        refs = []
        for role in ROLES:
            with Image.open(folder / "references" / (role + ".png")) as im:
                refs.append(normalized(im.convert("RGBA"), framing(im)))
        levels = report[key] = []
        for i in range(3):
            pictures = {}
            for label in ["before", "half", "full"]:
                with Image.open(BASE / "renders" / f"{key}-{i}-{label}.png") as im:
                    pics = []
                    for v in range(8):
                        x, y = v % 4 * 768, v // 4 * 768
                        tile = im.crop((x, y, x + 768, y + 768))
                        pics.append(normalized(tile, framing(tile)))
                    pictures[label] = pics
            row = {}
            for label in ["half", "full"]:
                values = np.array(
                    [
                        compare(*p)
                        for p in zip(
                            refs, pictures["before"], pictures[label], strict=True
                        )
                    ]
                )
                delta = values[:, 1] - values[:, 0]
                row[label] = dict(
                    mean=delta.mean(0).tolist(),
                    worst=[float(delta[:, 0].min()), *delta[:, 1:].max(0).tolist()],
                    views=delta.tolist(),
                )
                print(key, i, label, np.round(row[label]["worst"], 4), flush=True)
            levels.append(row)
    (ROOT / "docs/experimentos/chassis-levels.json").write_text(
        json.dumps(report, indent=2) + "\n"
    )


if __name__ == "__main__":
    prepare()
    audit()
