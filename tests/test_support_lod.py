import numpy as np
import pytest
import trimesh
from private_studio.support_lod import transfer_vertices, guarded_transfer, features
from scripts.beta_support_lod import choose


def test_transfer_identity_and_immutable_source():
    src = trimesh.creation.box()
    target = src.subdivide()
    old = target.vertices.copy()
    global_mesh = src.copy()
    global_mesh.vertices = src.vertices * [0.9, 1, 1.05] + [0.1, 0, 0.01]
    out, strength = guarded_transfer(src, global_mesh, global_mesh, target)
    assert strength == 1
    assert np.allclose(out.vertices, old * [0.9, 1, 1.05] + [0.1, 0, 0.01])
    assert np.array_equal(target.vertices, old)
    with pytest.raises(ValueError, match="Changed topology"):
        guarded_transfer(src, target, global_mesh, target)
    with pytest.raises(ValueError, match="Distant surface"):
        moved = src.copy()
        moved.apply_translation([0, 0.02, 0])
        guarded_transfer(src, src, moved, target.copy().apply_translation([1, 0, 0]))


def test_reduced_step_after_fold_risk():
    src = trimesh.creation.box()
    adjusted = src.copy()
    adjusted.vertices = src.vertices * [0.15, 1, 1]
    with pytest.raises(ValueError, match="Fold risk"):
        transfer_vertices(src, src, adjusted, src)
    out, strength = guarded_transfer(src, src, adjusted, src)
    assert strength == 0.5
    assert out.is_volume
    assert np.allclose(out.extents, [0.575, 1, 1])


def test_normal_penalty_prefers_same_side():
    xyz = np.array([[0.0, 0, 0], [0, 0, 0.001], [0.005, 0, 0]])
    n = np.array([[0, 0, 1], [0, 0, -1], [0, 0, 1]])
    f = features(xyz, n, 1.0)
    assert np.linalg.norm(f[0] - f[2]) < np.linalg.norm(f[0] - f[1])


def test_selection_prefers_approved():
    def result(valid, iou):
        return dict(
            passes=valid, views=[[[0.8, 20, 0.2, 0.1], [iou, 15, 0.1, 0.02]]] * 8
        )

    assert (
        choose(dict(local=result(False, 0.99), **{"global": result(True, 0.82)}))
        == "global"
    )
