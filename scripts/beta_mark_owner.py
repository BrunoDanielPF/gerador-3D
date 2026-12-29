"""Check local ownership on parallel textures against the eight Godot views."""

import sys
import json
import shutil
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_parallel_levels import (
    HOME,
    ROOT,
    read,
    views,
    measure,
    godot,
    update,
    load_paint_mesh,
    parallel_cameras,
    project,
)
from scripts.beta_surface_owner import KEYS
from private_studio.mark_owner import repair

BRIDGE = "--bridge" in sys.argv
PAIRED = "--paired" in sys.argv or BRIDGE
RUN = "mark-bridge" if BRIDGE else "mark-pairs" if PAIRED else "mark-owner"
OUT = HOME.parent / RUN


def prepare():
    src = OUT / "source"
    src.mkdir(exist_ok=True, parents=True)
    report = {}
    items = []
    for k in ["easyenemy__Frog", "kaykit__Knight", *KEYS]:
        job = HOME / "jobs" / k
        folder = OUT / k
        folder.mkdir(exist_ok=True)
        mesh = load_paint_mesh(job / "model.glb")
        fitted = parallel_cameras(mesh, job)
        saved = HOME.parent / "parallel-projection" / k / "spread"
        if k == "easyenemy__Frog":
            saved = HOME.parent / "parallel-levels" / k
        if not (saved / "model.glb").exists() and BRIDGE:
            saved = HOME.parent / "mark-pairs" / k / "control"
        if not (saved / "model.glb").exists():
            saved = folder / "control"
            saved.mkdir(exist_ok=True)
            with Image.open(job / "diagnostics/model-conflicts.png") as im:
                variants, _ = project(
                    mesh, fitted, np.asarray(im.convert("RGB")), spread=True
                )
            update(
                job,
                saved,
                "model.glb",
                np.asarray(mesh.visual.material.baseColorTexture.convert("RGB")),
                variants["spread"],
            )
        old = load_paint_mesh(
            saved / "model.glb"
        ).visual.material.baseColorTexture.convert("RGB")
        new, marks = repair(mesh, fitted, old, paired=PAIRED, bridge=BRIDGE)
        report[k] = dict(marks=marks)
        print(k, len(marks), flush=True)
        if not marks:
            if not np.array_equal(new, old):
                raise ValueError("Unexpected change")
            continue
        update(saved, folder, "model.glb", np.asarray(old), new)
        for method, base in [("parallel", saved), ("owner", folder)]:
            tag = f"{k}-{method}"
            shutil.copyfile(base / "model.glb", src / (tag + ".glb"))
            items.append(dict(id=tag, unlit=True))
    (OUT / "sources.json").write_text(json.dumps(items))
    (OUT / "plan.json").write_text(json.dumps(report))
    godot(OUT, "render_beta.gd", [], False)


def audit():
    report = json.loads((OUT / "plan.json").read_text())
    keys = [k for k in report if report[k]["marks"]]
    board = Image.new("RGB", (750, 48 + 230 * len(keys) * 2), "white")
    draw = ImageDraw.Draw(board)
    draw.rectangle((0, 0, 750, 48), fill="#173449")
    for j, title in enumerate(
        [
            "Referência",
            "Projeção paralela",
            "Faixa frontal" if BRIDGE else "Pares" if PAIRED else "Fonte única",
        ]
    ):
        draw.text(
            (125 + j * 250, 24),
            title,
            anchor="mm",
            fill="white",
            font=ImageFont.truetype("arial.ttf", 21),
        )
    for n, k in enumerate(keys):
        ref = views(read(HOME, k))
        before, after = [
            views(read(OUT, f"{k}-{label}")) for label in ["parallel", "owner"]
        ]
        rows = [measure(a, b, c) for a, b, c in zip(ref, before, after, strict=True)]
        report[k]["views"] = rows
        print(
            k,
            np.mean(
                [np.subtract(r["anchored"], r["original"])[:2] for r in rows], axis=0
            ),
        )
        for i, v in enumerate(
            [1, 2] if k.startswith(("easyenemy", "animatedmonster")) else [0, 1]
        ):
            for j, frame in enumerate([ref, before, after]):
                im = Image.fromarray(frame[v])
                x, y, w, h = im.getchannel("A").getbbox()
                if k.startswith("kaykit"):
                    im = im.crop(
                        (
                            int((x + w) / 2 - 0.2 * (h - y)),
                            y,
                            int((x + w) / 2 + 0.2 * (h - y)),
                            int(y + 0.48 * (h - y)),
                        )
                    )
                else:
                    im = im.crop((x, y, w, h))
                im.thumbnail((240, 218), Image.Resampling.LANCZOS)
                board.paste(
                    im,
                    (
                        125 + 250 * j - im.width // 2,
                        163 + 230 * (n * 2 + i) - im.height // 2,
                    ),
                    im,
                )
    board.save(OUT / "phone.png")
    (ROOT / "docs/experimentos" / (RUN + ".json")).write_text(
        json.dumps(report, indent=2) + "\n"
    )


if __name__ == "__main__":
    prepare()
    audit()
