from study_region_shape import RUN, ROOT, CASES, json, trimesh
import sys, shutil
import numpy as np
from app.head_zones import apply_zones, evidence, stitch, PROMPTS
from app.rigid_parts import digest

base = RUN.parent / "face-parts-v1"
dest = RUN.parent / "head-zones-v1"


def source(k):
    return {
        "fisher": RUN.parent / "visibility-v1/stable",
        "cat": base / "cat/product",
        "capy": base / "capy/balanced",
        "chest": RUN.parent / "paint-detail-v1/production/chest/single-v2",
    }[k]


def mesh(d, file="model.glb"):
    return trimesh.load(d / file, force="mesh", process=False)


def main():
    dest.mkdir(exist_ok=True)
    if "--observe" in sys.argv:
        from app.semantic_generation import observe

        observe(
            [
                (ROOT / "data/models" / v / "references", dest / (k + ".json"))
                for k, v in CASES.items()
            ],
            extra_prompts=PROMPTS,
        )
    report = {}
    for k in CASES:
        ref = ROOT / "data/models" / CASES[k] / "references"
        aux = json.loads((dest / (k + ".json")).read_text())
        obs = json.loads((source(k) / "observations.json").read_text())
        assert aux["sha256"] == obs["sha256"]
        obs.update(head_zones=aux.get("head_zones", aux["views"]), zone_prompts=PROMPTS)
        p = evidence(ref, obs["head_zones"])
        out = dest / k / "product"
        out.mkdir(parents=True, exist_ok=True)
        (out / "observations.json").write_text(json.dumps(obs))
        shutil.copyfile(source(k) / "model-high.glb", out / "model-high.glb")
        meta = json.loads((source(k) / "metadata.json").read_text())
        meta["settings"]["head_details"] = True
        report[k] = []
        for row in meta["lods"]:
            file = row["file"]
            m = mesh(source(k), file)
            result = apply_zones(m, p, materials_enabled=False)
            if result["applied"]:
                m.export(out / file)
            else:
                shutil.copyfile(source(k) / file, out / file)
                assert digest(source(k) / file) == digest(out / file)
            new = mesh(out, file)
            old = mesh(source(k), file)
            assert np.array_equal(old.faces, new.faces)
            np.testing.assert_allclose(old.visual.uv, new.visual.uv, atol=1e-7)
            low = old.vertices[:, 1] < old.bounds[1, 1] - 0.35 * old.extents[1]
            np.testing.assert_array_equal(old.vertices[low], new.vertices[low])
            tex = new.visual.material.baseColorTexture
            tex.save(out / file.replace(".glb", "-texture.png"))
            assert (
                np.max(
                    abs(
                        np.array(tex, dtype=int)
                        - np.array(old.visual.material.baseColorTexture)
                    )
                )
                <= 12
            )
            row["head_details"] = result
            test = dict(result=result)
            if p:
                probe = (0.05, 0.15, 0.35, 0.55, 0.65, 0.85, 0.95)
                old.vertices = new.vertices.copy()
                test.update(before=stitch(old, p, probe), after=stitch(new, p, probe))
                stitch(old, p, midpoint=True)
                test["mid"] = stitch(old, p, probe)
                print(
                    k,
                    file,
                    [n for n, v in result["geometry"].items() if v["applied"]],
                    [
                        (round(test[x]["mean"], 3), round(test[x]["p95"], 2))
                        for x in ("before", "mid", "after")
                    ],
                    flush=True,
                )
                assert all(
                    test["after"][v] <= test["before"][v] for v in ("mean", "p95")
                )
            else:
                print(k, "unchanged", flush=True)
            report[k].append(test)
        (out / "metadata.json").write_text(json.dumps(meta))
    (dest / "report.json").write_text(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
