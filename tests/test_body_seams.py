import numpy as np
import pytest
from PIL import Image
import trimesh
from app.models3d import Reconstruction
from app import body_seams


def pair(contrast=18, height=0.3, fold=0):
    xyz = [
        [0, height, 0],
        [1, height, 0],
        [0, 1, 0],
        [1, height, 0],
        [0, height, 0],
        [0, 0, fold],
    ]
    pixels = np.full((64, 64, 3), 85, np.uint8)
    pixels[:, 32:] += contrast
    mat = trimesh.visual.material.PBRMaterial(baseColorTexture=Image.fromarray(pixels))
    uv = [[0.1, 0.4], [0.4, 0.4], [0.1, 0.8], [0.9, 0.4], [0.6, 0.4], [0.6, 0.1]]
    return trimesh.Trimesh(
        xyz,
        [[0, 1, 2], [3, 4, 5]],
        process=False,
        visual=trimesh.visual.TextureVisuals(uv=uv, material=mat),
    )


@pytest.mark.parametrize(
    "options", [dict(contrast=100), dict(height=0.9), dict(fold=2), dict(contrast=0)]
)
def test_preserves_high_contrast_upper_band_folds_and_matches(options):
    mesh = pair(**options)
    original = mesh.visual.material.baseColorTexture
    assert not body_seams.repair(mesh, {}, {"views": {}})["applied"]
    assert mesh.visual.material.baseColorTexture is original


@pytest.mark.parametrize("mode", ["safe", "face", "missing", "diagonal"])
def test_eight_view_veto_and_locality(mode, monkeypatch):
    mesh = pair()
    original = mesh.visual.material.baseColorTexture

    def assess(obj, refs, variants, obs, face):
        assert obs["adaptive_paint"]
        assert obj.visual.material.baseColorTexture is original
        if mode == "missing":
            raise ValueError("not enough area")
        face.update(base=[[5, 3]], repair=[[5, 4 if mode == "face" else 3]])
        base = np.tile([20.0, 0.2, 0.9], (8, 1))
        new = base.copy()
        if mode == "diagonal":
            new[5, 0] += 0.1
        return dict(base=base, repair=new)

    monkeypatch.setattr(body_seams, "assess", assess)
    report = body_seams.repair(mesh, {}, {"views": {}})
    if mode == "safe":
        assert report["applied"] and report["mean"][1] < report["mean"][0]
        change = np.abs(
            np.asarray(mesh.visual.material.baseColorTexture, dtype=int)
            - np.asarray(original)
        )
        assert 0 < change.max() <= 12 and not change[:30].any()
    else:
        assert not report["applied"]
        assert mesh.visual.material.baseColorTexture is original


def test_opt_in_requires_multiview_projection():
    args = dict(
        asset_id="example", engine="hunyuan-mv", export_mode="game", head_details=True
    )
    assert not Reconstruction(**args).body_seams
    with pytest.raises(ValueError):
        Reconstruction(**args, body_seams=True)
    assert Reconstruction(**args, body_seams=True, regional_projection=True).body_seams
