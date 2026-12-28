"""Verify the delivered skin against the original clip and render Godot poses."""

from check_passenger import out, run, models
from report_look import skin_poses, docs, read, gl, np, json, Image
from app.diagonal_views import matrix, known_cameras
from app.texturing import SurfaceRenderer
from scipy.spatial.transform import Rotation


def tracks(doc):
    (clip,) = doc.animations
    return {
        doc.nodes[c.target.node].name: read(doc, clip.samplers[c.sampler].output)
        for c in clip.channels
    }


def verify(key, level):
    source = models / (run / (key + ".txt")).read_text().strip()
    name = f"motion-{level}.glb"
    path = out / key / name
    original = gl.GLTF2.load(str(source / name))
    current = gl.GLTF2.load(str(path))
    a, b = tracks(original), tracks(current)
    for label, values in a.items():
        np.testing.assert_array_equal(values, b[label])
    assert b.keys() - a.keys() == (
        {"BonePassenger"} if key in ("cat", "capy") else set()
    )
    for x, y in zip(original.meshes, current.meshes, strict=True):
        for attr in ("POSITION", "TEXCOORD_0"):
            i = getattr(x.primitives[0].attributes, attr)
            j = getattr(y.primitives[0].attributes, attr)

            def raw(doc, index):
                view = doc.bufferViews[doc.accessors[index].bufferView]
                return doc.binary_blob()[
                    view.byteOffset : view.byteOffset + view.byteLength
                ]

            assert raw(original, i) == raw(current, j)
    frames = json.loads((out / key / f"poses-{level}.json").read_text())
    assert len(frames) == 33
    for index, frame in enumerate(frames):
        for label in b:
            if label.startswith("BoneWheel") or label == "BonePassenger":
                angle = (
                    360 * index / 32
                    if label.startswith("BoneWheel")
                    else 5
                    * np.interp(
                        index, np.arange(9) * 4, np.sin(np.arange(9) * np.pi / 4)
                    )
                )
                axis = "x" if label.startswith("BoneWheel") else "y"
                actual = Rotation.from_matrix(np.array(frame[label])[:3].T)
                target = Rotation.from_euler(axis, angle, degrees=True)
                # Godot resamples the neck curve at import, including its bends.
                tolerance = 0.1 if axis == "y" else 0.001
                assert np.degrees((actual.inv() * target).magnitude()) < tolerance
    return path, frames


def preview(key, filename):
    path, frames = verify(key, 0)
    images = []
    for i, (obj, _) in enumerate(skin_poses(path, frames)):
        if i == 0:
            rest = obj.vertices.copy()
            view = matrix(known_cameras(obj)["front"][0], 32, 8)
        if i == 32:
            np.testing.assert_allclose(obj.vertices, rest, atol=1e-6)
        if i == 8:
            assert (
                np.linalg.norm(
                    obj.vertices[rest[:, 1] > 1.7] - rest[rest[:, 1] > 1.7], axis=1
                ).max()
                > 0.01
            )
        belt = (rest[:, 1] > 0.6) & (rest[:, 1] < 1.2)
        np.testing.assert_allclose(obj.vertices[belt], rest[belt], atol=1e-6)
        renderer = SurfaceRenderer(obj)
        try:
            image = Image.fromarray(
                np.uint8(renderer.render(view, 960).clip(0, 1) * 255)
            )
        finally:
            renderer.close()
        images.append(image)
    left, top, right, bottom = zip(*(im.getchannel("A").getbbox() for im in images))
    box = min(left) - 16, min(top) - 16, max(right) + 16, max(bottom) + 16
    rendered = []
    for image in images:
        crop = image.crop(box)
        crop.thumbnail((640, 720), Image.Resampling.LANCZOS)
        frame = Image.new("RGB", crop.size, "#142435")
        frame.paste(crop, mask=crop)
        rendered.append(frame)
    palette = Image.fromarray(
        np.vstack([np.asarray(rendered[i]) for i in (0, 8, 16, 24)])
    ).quantize(256)
    result = [im.quantize(palette=palette, dither=Image.Dither.NONE) for im in rendered]
    result[0].save(
        docs / filename,
        save_all=True,
        append_images=result[1:],
        loop=0,
        duration=[60, 60, 70, 60] * 8 + [60],
        disposal=1,
    )
    print(filename, Image.open(docs / filename).n_frames, flush=True)


if __name__ == "__main__":
    for key in ("cat", "capy", "chest", "fisher"):
        for level in range(3):
            verify(key, level)
    preview("cat", "gato-rodas.gif")
    preview("capy", "capivara-rodas.gif")
