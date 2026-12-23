import numpy as np
import trimesh
from app.material_regions import fit_ring, restore_rim, palette


def ring(n=48):
    angle = (np.arange(n) + 0.5) * 2 * np.pi / n
    return np.column_stack([np.sin(angle), np.zeros(n), np.cos(angle)])


def test_partial_support():
    pts = ring(320) * 0.12
    assert fit_ring(pts[:150]) is None
    np.testing.assert_allclose(fit_ring(pts[:300])[5], 0.12, atol=0.001)
    assert palette({"bands": {"ears": (0.1, 0.2)}}) is None


def test_dent_recovery():
    edge = ring(24) * 0.15
    edge[:, 1] = 0.78
    inner = edge.copy()
    inner[:, [0, 2]] *= 0.7
    original = np.vstack([edge, inner, [[0, 0, 0], [0, 1, 0]]])
    faces = [[48, 49, 24]]
    for i in range(24):
        j = (i + 1) % 24
        faces.extend([[i, j, i + 24], [i + 24, j, j + 24]])
    m = trimesh.Trimesh(original.copy(), faces, process=False)
    params = np.array([0, 0.8, 0, 0, 0, 0.1])
    assert not restore_rim(m, params)["applied"]
    m.vertices[5, [0, 2]] *= 0.92
    before = np.linalg.norm(m.vertices - original)
    assert restore_rim(m, params)["applied"]
    assert np.linalg.norm(m.vertices - original) < before * 0.6
    np.testing.assert_array_equal(
        np.delete(m.vertices, 5, axis=0), np.delete(original, 5, axis=0)
    )


def test_palette_depends_on_views_not_named_colors():
    image = np.full((512, 512, 4), 255, np.uint8)
    image[:80, :, :3] = [55, 130, 105]
    image[20:30, :, :3] = [200, 60, 80]
    alpha = image[:, :, 3] > 0
    refs = {k: (image, alpha, 0, 480) for k in range(8)}
    plan = dict(bands={"hat": (0.01, 0.18)}, refs=refs)
    base, accent = palette(plan)
    assert base[1] > base[0] and accent[0] > accent[1]
    for k in range(3):
        del refs[k]
    assert palette(plan) is None


def test_tilted_band_with_missing_arc_and_outliers():
    pts = ring(360) * 0.11
    rotation = trimesh.transformations.rotation_matrix(0.35, [1, 0, 0])[:3, :3]
    center = np.array([-0.07, 0.8, 0.15])
    samples = np.vstack([pts[30:], pts[100:120] * 1.5]) @ rotation.T + center
    fitted = fit_ring(samples)
    np.testing.assert_allclose(fitted[:3], center, atol=0.004)
    np.testing.assert_allclose(fitted[5], 0.11, atol=0.003)
