"""Compare geometry against unchanged, already textured local exports."""

from report_projection import models, mesh, meta, audit
from app.head_zones import evidence
from app.surface_materials import features
from app.part_geometry import fit
from app.rigid_parts import digest
import json
import numpy as np
import shutil

output = audit.parent / "parts-geometry-v1"
cases = ("cat", "capy", "fisher", "chest")


def source(key):
    return (
        models / (audit.parent / "projection-v2" / (key + ".txt")).read_text().strip()
    )


def export(key):
    folder = source(key)
    obs = json.loads((folder / "observations.json").read_text(encoding="utf8"))
    assert len(obs["sha256"]) == 8
    assert all(
        digest(folder / "references" / (r + ".png")) == value
        for r, value in obs["sha256"].items()
    )
    plan = evidence(folder / "references", obs["head_zones"])
    if plan:
        plan["features"] = features(plan, obs)
    dest = output / key
    dest.mkdir(parents=True, exist_ok=True)
    rows = []
    for level in meta(folder)["lods"]:
        file = level["file"]
        obj = mesh(folder, file)
        original = np.array(obj.vertices)
        report = fit(obj, plan)
        if report["applied"]:
            obj.export(dest / file, include_normals=True)
        else:
            shutil.copyfile(folder / file, dest / file)
        result = mesh(dest, file)
        assert np.array_equal(result.faces, obj.faces)
        np.testing.assert_allclose(result.vertices, obj.vertices, atol=1e-6, rtol=0)
        np.testing.assert_allclose(result.visual.uv, obj.visual.uv, atol=1e-6, rtol=0)
        np.testing.assert_array_equal(
            np.asarray(result.visual.material.baseColorTexture),
            np.asarray(obj.visual.material.baseColorTexture),
        )
        _, idx, rev = np.unique(
            original, axis=0, return_index=True, return_inverse=True
        )
        np.testing.assert_array_equal(
            result.vertices[idx][rev.ravel()], result.vertices
        )
        report["moved"] = int(
            np.count_nonzero(np.linalg.norm(result.vertices - original, axis=1) > 1e-6)
        )
        report["file"] = file
        rows.append(report)
        print(
            key,
            file,
            report["moved"],
            report.get("reason"),
            [k for k, v in report.get("parts", {}).items() if v["applied"]],
            flush=True,
        )
    (dest / "report.json").write_text(json.dumps(rows, indent=2))


if __name__ == "__main__":
    for key in cases:
        export(key)
