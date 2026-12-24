from study_head_zones import (
    ROOT,
    CASES,
    dest,
    mesh,
    evidence,
    stitch,
    json,
    np,
    shutil,
    digest,
)

prior = dest.parent / "materials-v1"
run = dest.parent / "surface-v1"


def sample(k):
    d = prior / k / "product"
    obs = json.loads((d / "observations.json").read_text())
    return (
        d,
        obs,
        evidence(ROOT / "data/models" / CASES[k] / "references", obs["head_zones"]),
    )


from app.surface_materials import paint, features
from PIL import Image


def study():
    run.mkdir(exist_ok=True)
    report = {}
    for k in CASES:
        d, o, p = sample(k)
        marks = features(p, o)
        out = run / k / "product"
        out.mkdir(parents=True, exist_ok=True)
        for file in ["observations.json", "model-high.glb"]:
            shutil.copyfile(d / file, out / file)
        meta = json.loads((d / "metadata.json").read_text())
        report[k] = []
        for row in meta["lods"]:
            file = row["file"]
            m = mesh(d, file)
            result = paint(m, p, marks)
            if result["applied"]:
                m.export(out / file)
            else:
                shutil.copyfile(d / file, out / file)
                assert digest(d / file) == digest(out / file)
            new, old = mesh(out, file), mesh(d, file)
            np.testing.assert_array_equal(new.vertices, old.vertices)
            np.testing.assert_array_equal(new.faces, old.faces)
            np.testing.assert_allclose(new.visual.uv, old.visual.uv, atol=1e-7)
            tex = new.visual.material.baseColorTexture
            tex.save(out / row["texture"])
            delta = abs(
                np.asarray(tex, dtype=int)
                - np.asarray(old.visual.material.baseColorTexture)
            )
            assert delta.max() <= 10
            if p:
                assert result["applied"]
                probe = (0.05, 0.15, 0.35, 0.55, 0.65, 0.85, 0.95)
                a, b = [stitch(obj, p, probe) for obj in (old, new)]
                assert b["mean"] <= a["mean"] + 1e-6 and b["p95"] <= a["p95"] + 1e-6, (
                    a,
                    b,
                )
                assert all(
                    v["after"] <= v["before"] for v in result["regions"].values()
                )
                print(
                    k,
                    file,
                    result["changed"],
                    [n for n, v in result["regions"].items() if v["method"] == "keep"],
                    flush=True,
                )
            row["head_details"]["surface"] = result
            report[k].append(result)
        (out / "metadata.json").write_text(json.dumps(meta))
    (run / "report.json").write_text(json.dumps(report, indent=2))


if __name__ == "__main__":
    study()
