"""Run the platform's combined guard on twelve existing painted control meshes."""

from study_part_geometry import cases, source, meta, mesh, evidence, features, digest
from app.paint_guard import guarded_fit
from app.regional_projection import prepare
import json
import numpy as np


def check(key):
    folder = source(key)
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
        if not report["applied"]:
            np.testing.assert_array_equal(before, obj.vertices)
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
