"""Isolated replay with experimental partitioning, keeping all production checks."""

from pathlib import Path
import sys
import json
import shutil
from unittest.mock import patch
import trimesh
from PIL import Image, ImageDraw, ImageFont
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_manifest import HOME, ROOT, MANIFEST
from scripts.beta_run import ordered
from scripts.beta_wheel_review import stage, read_verified_export, godot
from private_studio.neck import neck
from private_studio.trailing import rejoin
from private_studio.paint_package import build_variant
from app.semantic_generation import deliver
from app.mesh import package_asset

OUT = HOME.parent / "trailing"


def preview(base):
    focus = base / "detail"
    (focus / "source").mkdir(exist_ok=True, parents=True)
    shutil.copyfile(base / "source/headturn.glb", focus / "source/head.glb")
    (focus / "sources.json").write_text(
        json.dumps([dict(id="head", motion=True, unlit=True, size=0.53, height=0.69)])
    )
    godot(focus, "render_beta.gd", [], False)
    boards = []
    for t in range(24):
        board = Image.new("RGB", (640, 680), "#e5ebef")
        draw = ImageDraw.Draw(board)
        draw.rectangle((0, 0, 640, 40), fill="#15304a")
        draw.text(
            (320, 20),
            "Giro de cabeça   /   Godot",
            anchor="mm",
            font=ImageFont.truetype("arial.ttf", 19),
            fill="white",
        )
        with Image.open(focus / "renders" / f"head-{t:02d}.png") as atlas:
            for j, i in enumerate([0, 1, 2, 3]):
                crop = atlas.crop((384 * i, 0, 384 * (i + 1), 384)).resize(
                    (318, 318), Image.Resampling.LANCZOS
                )
                board.paste(crop, (1 + 320 * (j % 2), 41 + 320 * (j // 2)), crop)
        boards.append(board)
    pal = Image.fromarray(np.vstack([np.asarray(f) for f in boards[::6]])).quantize(256)
    final = [f.quantize(palette=pal, dither=Image.Dither.NONE) for f in boards]
    final[0].save(
        base / "giro.gif", save_all=True, append_images=final[1:], duration=100, loop=0
    )
    boards[6].save(base / "giro.png")


def trial(folder):
    views = json.loads((folder / "observations.json").read_text())["views"]
    mesh = trimesh.load(folder / "model.glb", force="mesh", process=False)
    with Image.open(folder / "references/front.png") as im:
        if neck(mesh, views, im) is not None:
            return "standard"
        plan = neck(mesh, views, im, trailing=True)
    if plan is None:
        return "skip"
    body, moving, _ = rejoin(mesh, plan)
    plan["pivots"] = {"Head": moving["Head"][1]}
    base = OUT / folder.name
    dst = base / "candidate"
    if not dst.exists():
        meta = read_verified_export(folder)
        shutil.copytree(
            folder,
            dst,
            ignore=shutil.ignore_patterns(
                "*.log",
                "*.npz",
                "comparison.png",
                "review.json",
                "result.json",
                "godot-asset.zip",
            ),
        )
        # Only this standalone research process swaps the geometric cut.
        with patch("app.rigid_parts.partition", rejoin):
            motion = deliver(dst, meta, plan)
        print(folder.name, motion.get("accepted"), motion.get("reason"), flush=True)
        if not motion["accepted"]:
            raise ValueError(motion)
        meta["motion"] = motion
        (dst / "metadata.json").write_text(json.dumps(meta), encoding="utf8")
        package_asset(dst)
    meta = read_verified_export(dst)
    stage(base, {"headturn": dst}, "head")
    preview(base)
    summary = []
    for i, row in enumerate(meta["motion"]["levels"]):
        poses = json.loads((base / "headturn/head" / f"poses-{i}.json").read_text())
        if len(poses) != 33:
            raise ValueError("Incomplete motion")
        summary.append(
            dict(
                poses=len(poses),
                overlap=max(row["parts"]["Head"]["overlap"]),
                volume_error=row["relative_volume_error"],
                views=row["views"],
            )
        )
    if not (dst / "paint").exists() and not build_variant(dst):
        return dict(levels=summary, paint=None)
    stage(base / "paint", {"headturn": dst / "paint"}, "head")
    preview(base / "paint")
    return compare(base, summary)


def compare(base, summary):
    paint = read_verified_export(base / "candidate/paint")["paint_variant"]
    for i, level in enumerate(paint["levels"]):
        path = Path(f"headturn/head/poses-{i}.json")
        if json.loads((base / path).read_text()) != json.loads(
            (base / "paint" / path).read_text()
        ):
            raise ValueError("Poses changed")
        summary[i].update(
            gaps=level["gaps"], remaining=level["remaining"][level["exported"]]
        )
    for t in range(24):
        path = Path(f"renders/headturn-{t:02d}.png")
        with Image.open(base / path) as old, Image.open(base / "paint" / path) as new:
            if not np.array_equal(old.getchannel("A"), new.getchannel("A")):
                raise ValueError("Animation silhouette changed")
    return dict(levels=summary, paint_approved=paint["approved"])


if __name__ == "__main__":
    records = {}
    for row in ordered(json.loads(MANIFEST.read_text())["cases"])[:31]:
        records[row["id"]] = trial(HOME / "jobs" / row["id"])
    (ROOT / "docs/experimentos/trailing.json").write_text(
        json.dumps(records, indent=2) + "\n"
    )
