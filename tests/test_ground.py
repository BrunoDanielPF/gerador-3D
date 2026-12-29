import numpy as np
import pytest
import trimesh
from PIL import Image
from private_studio.ground import level, propose, geometry
from scripts.beta_ground import passes


def test_single_profile_excess_blocks_repair():
    rows = np.tile([[0.80, 30, 0.5, 0.04], [0.90, 25, 0.4, 0.03]], (8, 1, 1))
    assert passes(rows)
    assert not passes(rows[:-1])
    rows[2, 1, 3] = 0.05
    assert not passes(rows)


def test_reject_unstable_or_solid_plinth():
    areas = [1] * 8 + [12] * 16
    assert level(areas, [4] * 24) == 8
    assert level(areas, [1] * 24) is None
    assert level([1] * 24, [4] * 24) is None
    assert level(areas, [4] * 9 + [3] * 15) is None
    assert level([np.nan] * 24, [4] * 24) is None


def test_trim_closed_mesh():
    pytest.importorskip("manifold3d")
    supports = []
    for x in [-0.5, 0.5]:
        for z in [-0.5, 0.5]:
            base = trimesh.creation.box([0.04, 0.105, 0.04]).apply_translation(
                [x, 0.0525, z]
            )
            column = trimesh.creation.box([0.25, 1.901, 0.25]).apply_translation(
                [x, 1.0495, z]
            )
            supports.append(trimesh.boolean.union([base, column], engine="manifold"))
    mesh = trimesh.util.concatenate(supports)
    image = Image.new("RGB", (8, 8), "blue")
    mesh.visual = trimesh.visual.TextureVisuals(
        uv=np.full((len(mesh.vertices), 2), 0.5), image=image
    )
    vertices = mesh.vertices.copy()
    revised, stats = propose(mesh)
    assert np.array_equal(mesh.vertices, vertices)
    assert stats["supports"] == 4 and stats["volume_retained"] > 0.99
    assert geometry(revised).is_volume
    assert geometry(revised).body_count == 4
    assert revised.bounds[0, 1] == pytest.approx(0, abs=1e-6)
    assert np.allclose(revised.visual.uv, 0.5)
