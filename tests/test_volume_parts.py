import numpy as np
import trimesh
import pytest
from app.volume_parts import masks, separate, solid


def test_no_facial_evidence_is_identity():
    mesh = trimesh.creation.box()
    parts, regions = separate(mesh, None)
    assert not regions and parts == {"body": mesh}


def test_open_mesh_rejected():
    mesh = trimesh.creation.box()
    mesh.update_faces(np.arange(11))
    with pytest.raises(ValueError):
        solid(mesh)


def test_synthetic_solid_ears_are_closed_and_reassemble():
    mesh = trimesh.creation.icosphere(subdivisions=4)
    y, x = np.indices((512, 512))
    alpha = (x - 256) ** 2 + (y - 256) ** 2 <= 200**2
    plan = dict(
        span=0.4,
        cx=0,
        bands={"ears": (0.12, 0.27)},
        refs={"front": (np.zeros((512, 512, 4)), alpha, 56, 400)},
        features=dict(human=True, cx=256),
    )
    regions = masks(plan)
    assert not (regions["ear_plus"] & regions["ear_minus"]).any()
    assert all(not (r & ~alpha).any() for r in regions.values())
    parts, _ = separate(mesh, plan)
    assert set(parts) == {"ear_plus", "ear_minus", "body"}
    assert all(m.is_volume for m in parts.values())
    assert sum(m.volume for m in parts.values()) == pytest.approx(mesh.volume, rel=1e-6)
