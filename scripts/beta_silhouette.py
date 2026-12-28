"""Independent development measurements on copies of reviewed GLBs."""

import sys
import json
from pathlib import Path
import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from private_studio.silhouette import align, bake, geometry, investigate, metrics
from app.coherent_control import ANGLES
from app.asset_attributes import load_paint_mesh
from scripts.beta_manifest import HOME, ROOT, MANIFEST, sha
from scripts.beta_run import ordered


def compare(folder, stem, out):
    source = folder / (stem + ".glb")
    mesh = load_paint_mesh(source)
    shape, report = investigate(mesh, folder)
    report["input_sha256"] = sha(source)
    out.mkdir(exist_ok=True, parents=True)
    result, observed = bake(shape, folder, mesh.visual.material.baseColorTexture.width)
    path = out / source.name
    result.export(path)
    new = trimesh.load(path, force="mesh", process=False)
    if geometry(mesh).is_volume and not geometry(new).is_volume:
        raise ValueError("Non-volume export")
    after = metrics(new, align(new, folder))
    frozen = (
        metrics(new, align(mesh, folder)) if report["offset"] is not None else after
    )
    report.update(
        after=after,
        fixed=frozen,
        observed=observed,
        triangles=len(new.faces),
        sha256=sha(path),
    )
    return report


def summarize(row):
    def values(field):
        return np.array(
            [
                [row[field][role][k] for k in ("iou", "recall", "color")]
                for role in ANGLES
            ]
        )

    base = values("before")
    after = values("after")
    delta = after - base
    return dict(
        cut=row["offset"],
        before=np.round(base.mean(0), 5).tolist(),
        after=np.round(after.mean(0), 5).tolist(),
        worst_color_change=round(float(delta[:, 2].max()), 4),
        worst_fixed_iou_change=round(float((values("fixed") - base)[:, 0].min()), 5),
        observed=round(row["observed"], 4),
    )


if __name__ == "__main__":
    destination = HOME.parent / "silhouette-v1"
    summary = {}
    for case in ordered(json.loads(MANIFEST.read_text())["cases"])[:18]:
        folder = HOME / "jobs" / case["id"]
        original = json.loads((folder / "result.json").read_text())
        if sha(folder / "model.glb") != original["model_sha256"]:
            raise ValueError("Generation changed")
        out = destination / folder.name
        summary[folder.name] = {}
        for stem in ["model", "model-lod1", "model-lod2"]:
            source = folder / (stem + ".glb")
            record = out / (stem + ".json")
            if record.exists():
                row = json.loads(record.read_text())
                if row["input_sha256"] != sha(source) or row["sha256"] != sha(
                    out / source.name
                ):
                    raise ValueError("Changed GLB")
            else:
                row = compare(folder, stem, out)
                record.write_text(json.dumps(row, indent=2))
            summary[folder.name][stem] = summarize(row)
            print(folder.name, stem, summary[folder.name][stem]["cut"], flush=True)
            if stem == "model" and row["offset"] is None:
                break
    (ROOT / "docs/experimentos/silhouette-v1.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf8"
    )
