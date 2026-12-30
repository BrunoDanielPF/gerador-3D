import numpy as np
import pytest
import trimesh
from PIL import Image
from app.coherent_control import ANGLES
from private_studio.chroma import limits, project, local_bounds, smooth_faces, masks


def test_palette_keeps_real_hues_and_brightness():
    refs = {k: np.full((16, 16, 4), 255, np.uint8) for k in ANGLES}
    refs["back"][0, 0] = [0, 60, 120, 255]
    refs["front"][0, 0] = [255, 0, 0, 100]
    bounds = limits(refs)
    rgb = np.array([[0, 60, 120], [255, 255, 255], [165, 107, 56]], np.uint8)
    out = project(rgb, bounds)
    assert np.array_equal(out[:2], rgb[:2])
    assert not np.array_equal(out[2], rgb[2])
    assert np.array_equal(rgb.sum(1), out.sum(1))
    with pytest.raises(ValueError):
        limits({"front": refs["front"]})


def test_count_unique_cameras_not_pixels():
    uv = np.full((24, 24, 4), 0.5, dtype="f")
    ref = np.full((24, 24, 4), 255, np.uint8)
    pairs = {k: (uv.copy(), ref.copy()) for k in ANGLES}
    pairs["front"][0][:, :, 3] = 1
    pairs["front"][1][:, :, :3] = 75
    _, _, count = local_bounds(pairs, (2, 2))
    assert (count == 1).all()
    pairs["back"][0][:, :, 3] = 1
    low, high, count = local_bounds(pairs, (2, 2))
    assert (count == 2).all() and (low == 75).all() and (high == 255).all()


def test_material_boundaries():
    m = trimesh.Trimesh(
        [[0, 0, 0], [1, 0, 0], [0, 1, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0]],
        [[0, 1, 2], [3, 4, 5]],
        process=False,
    )

    def sample(other):
        return smooth_faces(
            m,
            np.array([0, 1]),
            np.array([[100] * 3, [other] * 3]),
            np.array([[25] * 3, [0] * 3]),
            np.ones(2, bool),
            np.array([True, False]),
        )[1]

    assert (sample(100) > 0).all()
    assert (sample(200) == 0).all()
    m.vertex_attributes["_PART_ID"] = np.array([1, 1, 1, 2, 2, 2])
    assert (sample(100) == 0).all()


def test_uses_per_level_head_and_wheel_maps(tmp_path):
    d = tmp_path / "diagnostics"
    d.mkdir()

    def write(label, values):
        Image.fromarray(np.uint8(np.array([values]) * 255)).save(
            d / f"model-lod2-{label}.png"
        )

    write("conflicts", [[0.22, 0.25, 0.3]] * 3)
    h = [0.12, 0.4, 0.75]
    w = [0.2, 0.25, 0.35]
    write("head-sources", [[1, 0.45, 0.05], h, h])
    write("wheel-paint-sources", [w, [0.1, 0.8, 0.35], w])
    _, missing, protected = masks(tmp_path, "model-lod2")
    assert missing.all() and protected.tolist() == [[True, True, False]]
    write("wheel-paint-sources", [w])
    with pytest.raises(ValueError):
        masks(tmp_path, "model-lod2")


def test_guard_compares_two_cameras_and_only_restores_protected(tmp_path, monkeypatch):
    from private_studio import chroma, footprint
    from app import regional_projection

    d = tmp_path / "diagnostics"
    d.mkdir()
    (d / "model-head-sources.png").touch()
    mask = np.array([[True, False]])
    monkeypatch.setattr(chroma, "masks", lambda *args: (~mask, mask, mask))
    images = {
        "original": Image.new("RGB", (2, 1), "black"),
        "anchored": Image.new("RGB", (2, 1), "white"),
    }

    def metric(rgb):
        return np.tile([rgb, 0.3, 1.0], (8, 1))

    scores = {"original": metric(20), "anchored": metric(15)}
    monkeypatch.setattr(
        regional_projection, "assess", lambda *args: {"filtered": metric(12)}
    )
    parallel = dict(scores, filtered=metric(13))
    monkeypatch.setattr(footprint, "orthographic", lambda *args: parallel)
    parallel["filtered"][2, 1] = 0.31

    def trial():
        return chroma.compare_sources(tmp_path, "model", None, {}, images, scores)

    assert not trial()["eligible"]
    assert "source_guard" not in images
    parallel["filtered"][2, 1] = 0.30
    assert trial()["eligible"]
    assert np.asarray(images["source_guard"]).tolist() == [[[0, 0, 0], [255, 255, 255]]]
