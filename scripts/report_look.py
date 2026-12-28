"""Render the actual Godot bone transforms against the source GLB."""

from study_look import source, run, names, read, gl, np
from study_cargo import joined, baseline, buffers, combine
from PIL import Image
from pathlib import Path
import json
import trimesh

docs = Path(__file__).resolve().parents[1] / "docs/images/cargo"


def poses(k, original):
    path = source / k / "result.glb" if original else run / (k + ".glb")
    frames = json.loads(
        (run / (k + ("-original" if original else "") + ".json")).read_text()
    )
    yield from skin_poses(path, frames)


def skin_poses(path, frames):
    doc = gl.GLTF2.load(str(path))
    scene = trimesh.load(path, force="scene", process=False)
    (skin,) = doc.skins
    labels = [doc.nodes[i].name for i in skin.joints]
    inv = read(doc, skin.inverseBindMatrices).reshape(-1, 4, 4)
    entries = []
    for i, n in enumerate(doc.nodes):
        if n.mesh is None:
            continue
        mesh = scene.geometry[scene.graph[n.name][1]]
        a = doc.meshes[n.mesh].primitives[0].attributes
        xyz = read(doc, a.POSITION)
        if n.skin is None:
            owner = next(parent.name for parent in doc.nodes if i in parent.children)
            ids, weights = None, None
        else:
            owner = None
            ids, weights = read(doc, a.JOINTS_0), read(doc, a.WEIGHTS_0)
            np.testing.assert_allclose(weights.sum(1), 1, atol=1e-6)
        entries.append(
            (n.name, mesh, np.c_[xyz, np.ones(len(xyz))], owner, ids, weights)
        )
    for frame in frames:
        mats = inv @ np.array([frame[label] for label in labels])
        tex, extra = {}, []
        for name, m, xyz, owner, ids, weights in entries:
            if owner:
                m.vertices = xyz @ frame[owner]
                extra.append(m)
            else:
                m.vertices = np.einsum(
                    "ni,nij->nj", xyz, np.einsum("nk,nkij->nij", weights, mats[ids])
                )
                tex[name] = m
        yield joined(tex), trimesh.util.concatenate(extra) if extra else None


def render(pair, cams, size):
    a, b = pair
    base = buffers(a, cams, size)
    return (combine(base, buffers(b, cams, size)) if b is not None else base)[0]


def report(k):
    cams = baseline(k)[2]
    cam = {"front": cams["front"]}
    old = poses(k, True)
    new = poses(k, False)
    images = []
    stretch = []
    for i, (a, b) in enumerate(zip(old, new, strict=True)):
        if i == 0:
            rest = a[0].vertices.copy()
            edges = a[0].edges_unique
            lengths = a[0].edges_unique_length
            assert len(cams) == 8
            x, y = render(a, cams, 384), render(b, cams, 384)
            changed = [int((np.abs(x[r] - y[r]).max(2) > 1 / 255).sum()) for r in cams]
            print(k, "rest changed pixels", changed, flush=True)
            assert max(changed) < 15
        if i in (0, 32):
            for left, right in zip(a, b):
                if left is None:
                    assert right is None
                    continue
                np.testing.assert_allclose(left.vertices, right.vertices, atol=1e-6)
                np.testing.assert_array_equal(left.faces, right.faces)
            np.testing.assert_array_equal(a[0].visual.uv, b[0].visual.uv)
        delta = np.linalg.norm(b[0].vertices - rest, axis=1)
        assert delta[rest[:, 1] < 1.05].max() < 1e-6
        if k == "fisher":
            rod = (rest[:, 0] < -0.32) & (rest[:, 2] > 0.16) & (rest[:, 1] > 1.3)
            assert rod.sum() > 100 and delta[rod].max() < 1e-6
        if i == 8:
            assert delta.max() > 0.01
        diff = (
            np.linalg.norm(np.diff(b[0].vertices[edges], axis=1)[:, 0], axis=1)
            - lengths
        )
        stretch.append(np.abs(diff).max())
        im = Image.fromarray(np.uint8(render(b, cam, 1024)["front"].clip(0, 1) * 255))
        if i == 0:
            left, t, r, bt = im.getchannel("A").getbbox()
            h = bt - t
            cx = (left + r) // 2
            box = (
                cx - int(h * 0.45),
                t - int(h * 0.04),
                cx + int(h * 0.45),
                t + int(h * 0.62),
            )
        frame = Image.new("RGB", (720, 528), "#142435")
        crop = im.crop(box).resize(frame.size, Image.Resampling.LANCZOS)
        frame.paste(crop, mask=crop)
        images.append(frame)
    print(k, "max edge change mm", max(stretch) * 1000, flush=True)
    assert len(images) == 33
    # Use one palette throughout so stationary paint does not flicker.
    palette = Image.fromarray(
        np.vstack([np.asarray(images[i]) for i in (0, 8, 24)])
    ).quantize(256)
    images = [im.quantize(palette=palette, dither=Image.Dither.NONE) for im in images]
    images[0].save(
        docs / (names[k] + ".gif"),
        save_all=True,
        append_images=images[1:],
        duration=[60, 60, 70, 60] * 8 + [60],
        loop=0,
        disposal=1,
    )


if __name__ == "__main__":
    for k in names:
        report(k)
