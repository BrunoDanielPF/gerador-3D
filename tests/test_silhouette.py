import numpy as np
import trimesh
from private_studio.silhouette import ANGLES, geometry, suspect, propose


def projected(unsupported):
    views = {}
    for k in ANGLES:
        ref = np.zeros((128, 128, 4), dtype=np.uint8)
        ref[:, :, :] = 255
        if k in unsupported:
            ref[:58, :, 3] = 0
        views[k] = (np.eye(4), ref)
    return views


def test_opposite_and_oblique_evidence_required():
    mesh = trimesh.creation.box().subdivide().subdivide()
    for roles in [[], ["front", "back"], ["front", "left", "front_left"]]:
        assert suspect(mesh, projected(roles)) is None
    region = suspect(mesh, projected(["left", "right", "front_right"]))
    assert region["low"][1] > 0.1
    assert region["area"] > 0.05
    assert propose(mesh, region, 0) is None


def test_cut_external_panel_preserves_volume_and_remaining_support():
    base = trimesh.creation.box(bounds=[[-1, 0, -1], [1, 0.7, 1]])
    panel = trimesh.creation.box(bounds=[[-1, 0.65, 0.75], [1, 2, 1]])
    other = trimesh.creation.box(bounds=[[-1, 0.65, -1], [1, 2, -0.75]])
    wrong = trimesh.boolean.union([base, panel, other], engine="manifold")
    region = dict(low=[-1, 0.7, 0.75], high=[1, 2, 1])
    fixed = propose(wrong, region, 0)
    assert fixed.is_volume and fixed.body_count == 1
    assert np.isclose(fixed.volume, base.volume + 1.3 * 0.25 * 2)
    assert np.allclose(fixed.bounds, wrong.bounds)
    assert geometry(fixed).is_volume
    assert propose(wrong, dict(low=[-1, 0.7, -0.1], high=[1, 2, 0.1]), 0) is None
