import numpy as np
import pytest
import trimesh
from private_studio.paint import diffuse, FALLBACK
from private_studio import paint_package


def test_print_with_fallback_color_is_distinct_from_gap():
    from private_studio.paint import sharp_edges

    tex = np.array(
        [[FALLBACK, [255] * 3, FALLBACK, [255] * 3, FALLBACK, [255] * 3]], dtype="uint8"
    )
    faces = np.array([[1, 1, 1, 2, 2, -1]])
    seen = np.array([[True, True, False, True, False, True]])
    gaps = np.array([[False, False, True, False, False, False]])
    assert sharp_edges(tex, faces, seen, gaps) == dict(observed_edges=1, gap_edges=1)


def surface():
    return trimesh.Trimesh(
        vertices=[[0, 0, 0], [1, 0, 0], [0, 1, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0]],
        faces=[[0, 1, 2], [3, 4, 5]],
        process=False,
    )


def test_recover_at_uv_seam_but_never_across_parts():
    mesh = surface()
    ids = np.array([0, 0, 1])
    rgb = np.array([[20.0, 80.0, 120.0], [40.0, 100.0, 140.0], FALLBACK])
    seen = np.array([True, True, False])
    result, fill = diffuse(mesh, ids, rgb, seen)
    assert fill.tolist() == [False, False, True]
    np.testing.assert_array_equal(result[seen], rgb[seen])
    np.testing.assert_allclose(result[2], [30, 90, 130])
    mesh.vertex_attributes["_PART_ID"] = np.array([1, 1, 1, 2, 2, 2])
    result, fill = diffuse(mesh, ids, rgb, seen)
    assert not fill.any()
    np.testing.assert_array_equal(result, rgb)
    mesh.vertex_attributes["_PART_ID"][0] = 2
    with pytest.raises(ValueError):
        diffuse(mesh, ids, rgb, seen)


def test_observed_brown_and_high_contrast_are_retained():
    mesh = surface()
    rgb = np.array([FALLBACK, [0.0, 0.0, 0.0], [255.0, 255.0, 255.0]])
    result, filled = diffuse(mesh, np.array([0, 1, 1]), rgb, np.ones(3, bool))
    assert not filled.any()
    np.testing.assert_array_equal(result, rgb)


def test_never_replace_existing_variant(tmp_path):
    (tmp_path / "paint").mkdir()
    assert not paint_package.build_variant(tmp_path)


def test_failure_keeps_original(tmp_path, monkeypatch):
    job = tmp_path / "test"
    diag = job / "diagnostics"
    diag.mkdir(parents=True)
    for name in ("model", "model-lod1", "model-lod2"):
        (diag / (name + "-conflicts.png")).touch()
    base = job / "godot-asset.zip"
    base.write_bytes(b"original")
    monkeypatch.setattr(
        paint_package,
        "read_verified_export",
        lambda _: dict(
            settings=dict(engine="hunyuan-mv"), export_mode="game", lods=[{}] * 3
        ),
    )

    def fail(*_):
        raise ValueError("rejected")

    monkeypatch.setattr(paint_package, "proposals", fail)
    with pytest.raises(ValueError):
        paint_package.build_variant(job)
    assert not (job / "paint").exists()
    assert base.read_bytes() == b"original"
