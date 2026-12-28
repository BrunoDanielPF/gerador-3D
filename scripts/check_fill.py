"""Audit exported private variants without editing the originals or their reviews."""

from pathlib import Path
import json
import sys
import zipfile
import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from private_studio.paint_package import image_and_buffer, read_verified_export
from private_studio.paint import (
    recorded_paint_masks,
    sharp_edges,
    FALLBACK,
    load_paint_mesh,
    rasterize_uv,
)


def audit(folder):
    out = folder / "paint"
    report = read_verified_export(out)["paint_variant"]
    levels = []
    with zipfile.ZipFile(out / "godot-asset.zip") as package:
        for i, stem in enumerate(("model", "model-lod1", "model-lod2")):
            name = stem + ".glb"
            before, binary, layout = image_and_buffer(folder / name)
            after, blob, new_layout = image_and_buffer(out / name)
            if (
                not blob.startswith(binary)
                or new_layout != layout
                or package.read(name) != (out / name).read_bytes()
            ):
                raise ValueError(name)
            clip = f"motion-{i}.glb"
            if (folder / clip).exists():
                _, binary, layout = image_and_buffer(folder / clip)
                pixels, blob, new_layout = image_and_buffer(out / clip)
                if (
                    not blob.startswith(binary)
                    or new_layout != layout
                    or package.read(clip) != (out / clip).read_bytes()
                    or not np.array_equal(after, pixels)
                ):
                    raise ValueError(clip)
            mesh = load_paint_mesh(folder / name)
            pos, norm = rasterize_uv(
                mesh,
                mesh.faces,
                mesh.visual.uv,
                np.arange(len(mesh.vertices)),
                len(before),
                record_faces=True,
            )
            surface = pos[:, :, 3] > 0.5
            faces = np.where(surface, np.rint(norm[:, :, 3] - 1), -1).astype(np.int32)
            with Image.open(folder / "diagnostics" / (stem + "-conflicts.png")) as im:
                seen, missing, protected = recorded_paint_masks(
                    np.asarray(im.convert("RGB"))[::-1]
                )
            before, after = before[::-1], after[::-1]
            target = surface & missing & ~protected & np.all(before == FALLBACK, axis=2)
            if np.any(surface & ~target & (before != after).any(axis=2)):
                raise ValueError("Observed or unknown pixel changed")
            stats = report["levels"][i]
            scores = stats["scores"]
            row = dict(
                level=i,
                variant=stats["exported"],
                approved=stats["approved"],
                gaps=int(target.sum()),
                remaining=int((target & np.all(after == FALLBACK, axis=2)).sum()),
            )
            for label, tex, method in [
                ("original", before, "original"),
                ("alternative", after, stats["exported"]),
            ]:
                row[label] = dict(
                    **sharp_edges(tex, faces, seen, target),
                    mean=np.mean(scores[method], axis=0).round(5).tolist(),
                )
            levels.append(row)
    return dict(
        approved=report["approved"],
        motion=(out / "motion-0.glb").exists(),
        levels=levels,
    )


if __name__ == "__main__":
    results = {}
    for folder in sorted(Path("data/experiments/paint-packs").glob("*/paint")):
        results[folder.parent.name] = audit(folder.parent)
    if not results:
        raise ValueError("No variants")
    Path("docs/experimentos/paint-fill.json").write_text(
        json.dumps(results, indent=2) + "\n", encoding="utf8"
    )
