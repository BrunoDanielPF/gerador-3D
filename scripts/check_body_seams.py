"""Evaluate independent seam samples on serialized painted geometry controls."""

from study_part_geometry import cases, source, meta, mesh, evidence, digest, output
from app.body_seams import repair, stitch
from app.regional_projection import prepare
import numpy as np
import json


def check(key):
    folder = source(key)
    obs = json.loads((folder / "observations.json").read_text(encoding="utf8"))
    refs = folder / "references"
    assert len(obs["sha256"]) == 8 and all(
        digest(refs / (k + ".png")) == h for k, h in obs["sha256"].items()
    )
    plan = evidence(refs, obs["head_zones"])
    inputs = prepare(refs, dict(obs, adaptive_paint=True), plan)
    dest = output.parent / "body-seams" / key
    dest.mkdir(exist_ok=True, parents=True)

    def probe(obj):
        return stitch(obj, None, probe=(0.075, 0.375, 0.625, 0.925), body=True)

    for level in meta(folder)["lods"]:
        file = level["file"]
        obj = mesh(output.parent / "paint-guard" / key, file)
        original = np.array(obj.visual.material.baseColorTexture)
        before = probe(obj)
        report = repair(obj, *inputs)
        obj.export(dest / file, include_normals=True)
        saved = mesh(dest, file)
        np.testing.assert_array_equal(obj.faces, saved.faces)
        np.testing.assert_array_equal(obj.vertices, saved.vertices)
        np.testing.assert_array_equal(obj.visual.uv, saved.visual.uv)
        after = probe(saved)
        change = np.abs(
            original.astype(int) - np.asarray(saved.visual.material.baseColorTexture)
        )
        assert change.max() <= 12
        if report["applied"]:
            assert after["mean"] < before["mean"] and after["p95"] <= before["p95"]
        else:
            assert not change.any()
        print(
            key,
            file,
            report["applied"],
            round(before["mean"], 3),
            round(after["mean"], 3),
            round(before["p95"], 3),
            round(after["p95"], 3),
            report.get("reason"),
            flush=True,
        )
        (dest / (file + ".json")).write_text(
            json.dumps(
                dict(report=report, before=before, after=after),
                indent=2,
                allow_nan=False,
            )
        )


if __name__ == "__main__":
    for key in cases:
        check(key)
