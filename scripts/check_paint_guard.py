"""Run the platform's combined guard on twelve existing painted control meshes."""

from study_part_geometry import cases, source, meta, mesh, evidence, features, digest
from app.paint_guard import guarded_fit
from app.regional_projection import prepare
from pathlib import Path
import json
import numpy as np


def check(key):
    folder = source(key)
    dest = Path(__file__).resolve().parents[1] / "data/experiments/paint-guard" / key
    dest.mkdir(parents=True, exist_ok=True)
    obs = json.loads((folder / "observations.json").read_text(encoding="utf8"))
    assert len(obs["sha256"]) == 8 and all(
        digest(folder / "references" / (r + ".png")) == h
        for r, h in obs["sha256"].items()
    )
    plan = evidence(folder / "references", obs["head_zones"])
    inputs = prepare(folder / "references", dict(obs, adaptive_paint=True), plan)
    if plan:
        plan["features"] = features(plan, obs)
    for level in meta(folder)["lods"]:
        obj = mesh(folder, level["file"])
        before = obj.vertices.copy()
        uv = obj.visual.uv.copy()
        pixels = np.array(obj.visual.material.baseColorTexture)
        report = guarded_fit(obj, plan, inputs)
        (dest / (level["file"] + ".json")).write_text(
            json.dumps(report, indent=2, allow_nan=False)
        )
        if not report["applied"]:
            np.testing.assert_array_equal(before, obj.vertices)
        else:
            assert report["paint_guard"]["accepted"]
            verify = report["validation"]
            gains = np.subtract(verify["before"], verify["after"])
            assert gains[:4].sum() > 0 and gains[4:].sum() > 0
            print(
                key,
                level["file"],
                "retries",
                len(report.get("retries", [])),
                "gains",
                gains[:4].sum(),
                gains[4:].sum(),
                flush=True,
            )
        obj.export(dest / level["file"], include_normals=True)
        exported = mesh(dest, level["file"])
        np.testing.assert_array_equal(exported.faces, obj.faces)
        np.testing.assert_allclose(exported.vertices, obj.vertices, rtol=0, atol=1e-6)
        np.testing.assert_allclose(exported.visual.uv, uv, rtol=0, atol=1e-6)
        np.testing.assert_array_equal(
            np.asarray(exported.visual.material.baseColorTexture), pixels
        )
        np.testing.assert_array_equal(uv, obj.visual.uv)
        np.testing.assert_array_equal(
            pixels, np.asarray(obj.visual.material.baseColorTexture)
        )
        print(
            key,
            level["file"],
            report["applied"],
            report.get("paint_guard", report.get("reason")),
            flush=True,
        )


if __name__ == "__main__":
    for k in cases:
        check(k)
