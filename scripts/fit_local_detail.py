from study_local_detail import (
    load,
    novel,
    cases,
    previous,
    run,
    render,
    references,
    character,
)
from app.local_detail import learn, guarded, protect, contacts
from app.region_shape import TRAIN, CHECK, normal_agreement, cross_products
from PIL import Image
import numpy as np
import cv2
import json
import trimesh
import sys
import shutil
import pygltflib as gl

roles = TRAIN + CHECK


def metrics(frames, refs):
    out = []
    for r in roles:
        f = frames[r]
        mask = f[:, :, 3] > 0.5
        target = refs[r][:, :, 3] > 127
        region = cv2.erode(target.astype("uint8"), np.ones((5, 5), "uint8")) > 0
        delta = np.abs(f[region, :3] * 255 - refs[r][region, :3]).mean()
        out.append([np.count_nonzero(mask ^ target), delta])
    return np.array(out, dtype=float)


def patch(key, parts, vertices, path, source_path=None):
    if key in novel:
        scene = trimesh.Scene()
        start = 0
        for name, p in parts.items():
            p.vertices = vertices[start : start + len(p.vertices)]
            start += len(p.vertices)
            scene.add_geometry(p, node_name=name, geom_name=name)
        scene.export(path)
        return
    src = source_path or previous / (key + "0") / ("static.glb" if key == "chest" else "motion.glb")
    if key == "chest":
        shutil.copyfile(src, path)
        return
    doc = gl.GLTF2.load(str(src))
    data = bytearray(doc.binary_blob())
    start = 0
    for name, part in parts.items():
        node = next(n for n in doc.nodes if n.name == name)
        prim = doc.meshes[node.mesh].primitives[0]
        ac = doc.accessors[prim.attributes.POSITION]
        view = doc.bufferViews[ac.bufferView]
        assert view.byteStride in (None, 12) and ac.count == len(part.vertices)
        pos = np.frombuffer(
            data,
            dtype="<f4",
            count=3 * ac.count,
            offset=(view.byteOffset or 0) + (ac.byteOffset or 0),
        ).reshape(-1, 3)
        np.testing.assert_allclose(pos, part.vertices, atol=1e-6)
        pos[:] = vertices[start : start + ac.count]
        ac.min = pos.min(0).tolist()
        ac.max = pos.max(0).tolist()
        if name == "Body":
            joints = doc.accessors[prim.attributes.JOINTS_0]
            jview = doc.bufferViews[joints.bufferView]
            assert joints.componentType == gl.UNSIGNED_SHORT and jview.byteStride in (
                None,
                8,
            )
            values = np.frombuffer(
                data,
                dtype="<u2",
                count=4 * joints.count,
                offset=(jview.byteOffset or 0) + (joints.byteOffset or 0),
            ).reshape(-1, 4)
            bones = [doc.nodes[i].name for i in doc.skins[0].joints]
            for owner, ids in contacts(parts):
                values[ids, 0] = bones.index("Bone" + owner)
        start += ac.count
    doc.set_binary_blob(bytes(data))
    doc.save_binary(str(path))


def evaluate(key):
    dest = run / key
    obj, parts, cams = load(key)
    frames = render(obj, cams, 512)
    refs = references(key, cams, frames, 512)
    masks = {}
    for r in roles:
        a, b = [np.array(Image.open(dest / (r + s + ".png"))) for s in ("-base", "")]
        masks[r] = [
            (a == i, b == i)
            for i, n in enumerate(parts, 1)
            if n.lower() not in ("body", "head")
        ]
    region = np.concatenate(
        [
            np.full(len(m.vertices), n.lower() not in ("body", "head"))
            for n, m in parts.items()
        ]
    )
    pos = np.array(obj.vertices)
    field = learn(pos, region, cams, frames, refs, masks)
    field = protect(pos, field, obj.faces)
    frames = render(obj, cams, 640)
    refs = references(key, cams, frames, 640)
    before = metrics(frames, refs)
    best = before
    chosen = pos
    normals = cross_products(pos, obj.faces)
    tests = {}
    target = (
        trimesh.util.concatenate(list(character(key, True).values())).vertices
        if key in novel
        else None
    )

    def error(v):
        return (
            float(np.linalg.norm(v[region] - target[region], axis=1).mean())
            if target is not None
            else None
        )

    if field.any():
        proposals = {"all": field}
        if key not in novel:
            from scipy.spatial import cKDTree

            for name, p in parts.items():
                if name == "Body":
                    continue
                distances = cKDTree(p.vertices).query(pos)[0]
                weight = np.clip(1 - distances / (0.05 * np.ptp(pos[:, 1])), 0, 1)
                proposals[name] = field * weight[:, None]
        validation = render(obj, cams, 800)
        validation_refs = references(key, cams, validation, 800)
        control = metrics(validation, validation_refs)
        for label, delta in proposals.items():
            for scale in (1, 0.5, 0.25, 0.125, 0.0625):
                v = (pos + scale * delta).astype("f4").astype(float)
                if normal_agreement(normals, v, obj.faces) < 0.86:
                    continue
                obj.vertices = v
                score = metrics(render(obj, cams, 640), refs)
                tests[label + str(scale)] = dict(
                    metrics=score.tolist(), distance=error(v)
                )
                if guarded(before, score) and score[:, 0].sum() < best[:, 0].sum():
                    if not guarded(
                        control, metrics(render(obj, cams, 800), validation_refs)
                    ):
                        continue
                    if target is not None and error(v) >= error(pos):
                        continue
                    chosen, best = v, score
    patch(key, parts, chosen, dest / "result.glb")
    if key not in novel and key != "chest":
        shutil.copyfile(dest / "result.glb", dest / "geometry.glb")
    report = dict(
        before=before.tolist(),
        after=best.tolist(),
        trials=tests,
        distances=[error(pos), error(chosen)],
        applied=bool(best is not before),
    )
    (dest / "shape.json").write_text(json.dumps(report, indent=2))
    print(
        key, len(tests), before.mean(0), best.mean(0), report["distances"], flush=True
    )


if __name__ == "__main__":
    for k in sys.argv[1:] or (*cases, *novel):
        evaluate(k)
