import numpy as np
import pytest
import trimesh
import pygltflib as gl
from private_studio.soft_neck import blend, write, packed

PLAN = dict(start=-0.2, length=0.4, pivot=[0, 0, 0])


def test_transition():
    xyz = np.zeros((5, 3))
    xyz[:, 1] = [-0.4, -0.2, 0, 0.2, 0.3]
    np.testing.assert_allclose(blend(xyz, PLAN), [0, 0, 0.5, 1, 1])


def test_static_preserved(tmp_path):
    src = tmp_path / "src.glb"
    dst = tmp_path / "dst.glb"
    trimesh.creation.icosphere(radius=0.5).export(src)
    assert write(src, dst, PLAN, 3) < 0.12
    doc = gl.GLTF2.load(str(dst))
    assert doc.binary_blob().startswith(gl.GLTF2.load(str(src)).binary_blob())
    attr = doc.meshes[0].primitives[0].attributes
    w = packed(doc, attr.WEIGHTS_0, gl.FLOAT, 4)
    xyz = packed(doc, attr.POSITION, gl.FLOAT, 3)
    np.testing.assert_allclose(w.sum(1), 1)
    np.testing.assert_allclose(w[:, 1], blend(xyz, PLAN), atol=1e-6)
    assert doc.animations[0].name == "Motion"
    with pytest.raises(ValueError, match="static"):
        write(dst, tmp_path / "again.glb", PLAN, 3)
    with pytest.raises(ValueError, match="stretch"):
        write(src, dst, dict(PLAN, pivot=[10, 0, 0]), 6)
    with pytest.raises(ValueError, match="rotation"):
        write(src, dst, PLAN, 30)
