import numpy as np
import pytest
from private_studio.orbit_fit import match, fit, warp, validate
from private_studio.eye_owner import project, locate


def test_refuse_ambiguous_match():
    c = np.array([130.0, 150.0])
    w = np.array([30.0, 30.0])
    assert match([(c, w), (c + 1, w)], c, w) is None
    assert match([(c + 100, w)], c, w) is None
    assert np.array_equal(match([(c, w)], c, w)[0], c)


def test_vertical_fit_and_static_distant_vertices():
    def row(view, x, y):
        return dict(
            view=view, current=[x, y], span=[70, 70], size=[70, 70], target=[x, 350]
        )

    rows = [[row(0, 284, 360), row(7, 384, 360)], [row(0, 484, 360), row(1, 384, 360)]]
    params = fit(rows)
    assert params == (10, 1)
    bounds = np.array([[-1.0, -1.0, -1.0], [1.0, 1.0, 1.0]])
    vertices = np.array([[0.5, 0.18, 0.5], [0.5, 0.18, 0.5], [0, 0, -1.0]])
    out = warp(vertices, bounds, rows, params)
    assert out[0, 1] > vertices[0, 1]
    assert np.array_equal(out[0], out[1])
    assert np.array_equal(out[2], vertices[2])
    rows[0][0]["current"][1] += 15
    assert fit(rows) is None


def test_reject_flips():
    v = np.eye(3)
    with pytest.raises(ValueError):
        validate(v, v[::-1], np.array([[0, 1, 2]]))


def test_diagonal_projection_and_abstention():
    xyz = np.array([[2, 0, 2], [-2, 0, 2]])
    for view, idx in [(1, 0), (7, 1)]:
        uv, ray = project(xyz, view)
        assert uv[idx, 0] == pytest.approx(383.5)
        assert np.linalg.norm(ray) == pytest.approx(1)
    frames = [np.zeros((768, 768, 4), np.uint8) for _ in range(8)]
    assert locate(frames) is None
    frames[0][:] = [150, 150, 150, 255]
    frames[0][310:380, 240:310, :3] = 0
    frames[0][310:380, 458:528, :3] = 0
    assert locate(frames) is None
    for view in [1, 7]:
        frames[view][:] = [150, 150, 150, 255]
        frames[view][310:380, 349:419, :3] = 0
    assert len(locate(frames)) == 2


def test_registration_uses_crops_and_refuses_transparent_reference(tmp_path):
    from private_studio.eye_owner import registered
    from PIL import Image
    from types import SimpleNamespace

    mesh = SimpleNamespace(
        vertices=np.indices((2, 2, 2)).reshape(3, -1).T,
        bounds=np.array([[0.0, 0.0, 0.0], [1.0, 1.0, 1.0]]),
        extents=np.ones(3),
    )
    folder = tmp_path / "references"
    folder.mkdir()
    ref = np.zeros((100, 100, 4), np.uint8)
    ref[30:80, 10:90] = [72, 30, 60, 255]
    for name in ["front", "front_left", "front_right"]:
        Image.fromarray(ref).save(folder / (name + ".png"))
    result = registered(mesh, tmp_path)
    assert set(result) == {0, 1, 7}
    for frame in result.values():
        assert frame.shape == (768, 768, 4)
        assert frame[384, 384].tolist() == [72, 30, 60, 255]
    Image.new("RGBA", (40, 40)).save(folder / "front_left.png")
    with pytest.raises(ValueError):
        registered(mesh, tmp_path)


def test_eye_checks_reject_local_regression_and_incomplete_views():
    from scripts.beta_eye_checks import check

    good = dict(original=[12, 0.25], anchored=[11, 0.22])
    worse = dict(original=[12, 0.25], anchored=[10, 0.26])
    assert check([good] * 8, [good] * 4)
    assert not check([good] * 8, [good] * 3 + [worse])
    assert not check([good] * 7, [good] * 4)
    assert not check([good] * 7 + [worse], [good] * 4)
    assert not check(
        [good] * 8, [good] * 3 + [dict(original=[12, 0.25], anchored=[np.nan, 0.2])]
    )
