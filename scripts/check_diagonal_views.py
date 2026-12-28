"""Measure camera hypotheses and guarded paint on the four frozen game packages."""

from audit_package_quality import models, run, load_mesh, ZipFile, np, json
from app.diagonal_views import diagnose, refine
from app.surface_materials import protect_edges
import trimesh
from app.regional_projection import prepare
from app.head_zones import evidence


def check(key):
    folder = models / (run / (key + ".txt")).read_text().strip()
    obs = json.loads((folder / "observations.json").read_text(encoding="utf8"))
    refs = folder / "references"
    plan = evidence(refs, obs["head_zones"])
    images, obs = prepare(refs, obs, plan)
    dest = run.parent / "diagonal-views"
    dest.mkdir(exist_ok=True)
    with ZipFile(folder / "godot-asset.zip") as archive:
        obj = load_mesh(archive, "model.glb")
        report = diagnose(obj, images)
        for pair, entry in report.items():
            print(key, pair, "review", entry["review_order"], flush=True)
        for i, level in enumerate(("model.glb", "model-lod1.glb", "model-lod2.glb")):
            if i:
                obj = load_mesh(archive, level)
            vertices = obj.vertices.copy()
            uv = obj.visual.uv.copy()
            pixels = np.asarray(obj.visual.material.baseColorTexture).copy()
            result = refine(obj, images, obs, report)
            np.testing.assert_array_equal(obj.vertices, vertices)
            np.testing.assert_array_equal(obj.visual.uv, uv)
            if not result["applied"]:
                np.testing.assert_array_equal(
                    obj.visual.material.baseColorTexture, pixels
                )
            out = dest / key
            out.mkdir(exist_ok=True)
            obj.export(out / level, include_normals=True)
            saved = trimesh.load(out / level, force="mesh", process=False)
            np.testing.assert_array_equal(saved.vertices, vertices)
            np.testing.assert_array_equal(saved.visual.uv, uv)
            actual = np.asarray(saved.visual.material.baseColorTexture)
            np.testing.assert_array_equal(
                actual, np.asarray(obj.visual.material.baseColorTexture)
            )
            border = protect_edges(obj, len(pixels))[::-1]
            np.testing.assert_array_equal(actual[border], pixels[border])
            print(key, i, result.get("candidate", "original"), flush=True)
            (dest / f"{key}-{i}.json").write_text(
                json.dumps(
                    dict(diagnosis=report, paint=result), indent=2, allow_nan=False
                )
            )


if __name__ == "__main__":
    for key in ("chest", "cat", "capy", "fisher"):
        check(key)
