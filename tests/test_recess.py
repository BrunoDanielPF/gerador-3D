import numpy as np
import pytest
from private_studio.recess import paired, depth, connected


def test_pair_requires_one_aligned_pair_away_from_feet():
    ref = np.full((512, 512, 4), 180, np.uint8)
    ref[:, :, 3] = 255
    ref[120:175, 155:205, :3] = 35
    assert paired(ref) is None
    ref[120:175, 307:357, :3] = 35
    pair, labels, _ = paired(ref)
    assert len(pair) == 2 and labels[125, 162] != labels[125, 320]
    assert paired(ref[::-1]) is None
    ref[120:175, 307:357, 3] = 0
    assert paired(ref) is None


def test_depth_is_scale_and_translation_invariant_when_normalized():
    vertices = np.indices((2, 2, 2)).reshape(3, -1).T
    pts = np.array([[0.5, 0.5, 0.5], [0, 0.1, 0.9], [0.1, 0.6, 0.7]])
    for scale in (0.1, 1, 5):
        gap = depth(vertices * scale + 3, pts * scale + 3) / scale
        assert gap == pytest.approx([0.5, 0, 0.1], abs=1e-5)


def test_isolate_disconnected_recess_and_keep_nearby_rim():
    points = np.array(
        [
            [0.0, 0.0, 0.2],
            [0.006, 0.0, 0.2],
            [0.012, 0.0, 0.2],
            [0.024, 0.0, 0.2],
            [0.2, 0.2, 0.2],
        ]
    )
    gap = np.array([0.05, 0.05, 0.05, 0.0, 0.07])
    central = np.array([True, True, False, False, False])
    assert connected(points, gap, central, 0.05, 1.0).tolist() == [
        True,
        True,
        True,
        True,
        False,
    ]


def test_repair_respects_both_regions_and_abstains_on_missing_support(monkeypatch):
    from types import SimpleNamespace
    from PIL import Image
    from private_studio import recess

    ref = np.full((512, 512, 4), 160, np.uint8)
    ref[:, :, 3] = 255
    centers = [180, 332]
    for c in centers:
        ref[186:256, c - 30 : c + 30, :3] = 32
    y, x = np.indices((512, 512))
    pos = np.stack(
        [
            (x - 255.5) / 256,
            (255.5 - y) / 256,
            np.full_like(x, 0.6, dtype=float),
            np.ones_like(y),
        ],
        axis=-1,
    )
    mesh = SimpleNamespace(
        vertices=np.zeros((1, 3)),
        faces=[],
        visual=SimpleNamespace(uv=[]),
        extents=np.array([2.0, 2.0, 2.0]),
        bounds=np.array([[-1.0, -1.0, -1.0], [1.0, 1.0, 1.0]]),
    )
    monkeypatch.setattr(recess, "align", lambda *args: {"front": (np.eye(4), ref)})
    monkeypatch.setattr(recess, "rasterize_uv", lambda *args: (pos, None))

    def relief(vertices, points):
        u, v = points[:, 0] * 256 + 255.5, 255.5 - points[:, 1] * 256
        return np.where(
            (np.minimum(abs(u - 180), abs(u - 332)) < 27) & (abs(v - 221) < 30),
            0.14,
            0.0,
        )

    monkeypatch.setattr(recess, "depth", relief)
    image = ref[:, :, :3].copy()
    ref[186:188, 150:210, :3] = 60
    ref[186:188, 302:362, :3] = 60
    image[200:245, 130:145] = 33
    source = Image.fromarray(image[::-1])
    result, info = recess.repair(mesh, None, source)
    assert info["reason"] == "no satellite"
    assert result is source
    image[200:245, 367:382] = 33
    source = Image.fromarray(image[::-1])
    for feather in (False, True):
        result, info = recess.repair(mesh, None, source, feather=feather)
        fixed = np.asarray(result)[::-1]
        assert info["reason"] == "applied"
        assert (fixed[221, [135, 370]] == 160).all()
        assert (fixed[221, centers] == round(ref[186:256, 150:210, :3].mean())).all()
        assert np.array_equal(fixed[:140], image[:140])
        assert np.array_equal(np.asarray(source), image[::-1])
