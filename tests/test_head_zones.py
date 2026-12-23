import numpy as np
import pytest
import trimesh
from PIL import Image
from app.head_zones import evidence, stitch, apply_zones
from app.models3d import Reconstruction


def test_controls():
    beard = dict(label="beard", score=0.9, box=[170, 60, 210, 90])
    assert (
        evidence(None, {"front": [beard, dict(beard, box=[302, 60, 342, 90])]}) is None
    )
    ears = [
        dict(beard, label="animal ear"),
        dict(beard, label="ear", box=[302, 60, 342, 90]),
    ]
    assert evidence(None, {"front": ears, "left": ears}) is None
    assert not apply_zones(trimesh.creation.box(), None)["applied"]


def test_modes():
    opts = dict(
        asset_id="a", engine="hunyuan-mv", export_mode="game", head_details=True
    )
    assert Reconstruction(**opts).head_details
    for patch in (
        dict(engine="triposr"),
        dict(flat=True),
        dict(normal_maps=True),
        dict(export_mode="faithful"),
    ):
        with pytest.raises(ValueError):
            Reconstruction(**(opts | patch))


def test_seam_changes_only_local_color():
    vertices = [
        [0.4, 0.9, 0],
        [0.5, 0.9, 0],
        [0, 1, 0],
        [0.5, 0.9, 0],
        [0.4, 0.9, 0],
        [-0.5, 0, 0],
    ]
    pixels = np.zeros((32, 32, 3), np.uint8)
    pixels[:, 16:] = 200
    mat = trimesh.visual.material.PBRMaterial(baseColorTexture=Image.fromarray(pixels))
    uv = [[0.2, 0.25], [0.2, 0.75], [0, 1], [0.8, 0.75], [0.8, 0.25], [1, 0]]
    m = trimesh.Trimesh(
        vertices,
        [[0, 1, 2], [3, 4, 5]],
        process=False,
        visual=trimesh.visual.TextureVisuals(uv=uv, material=mat),
    )
    result = stitch(m, dict(cx=0, span=0.7, bands=dict(ears=(0.05, 0.15))))
    assert result["applied"] and result["mean"][1] < result["mean"][0]
    delta = np.abs(np.asarray(mat.baseColorTexture, dtype=int) - pixels)
    assert delta.max() <= 12 and not delta[:5].any()


def test_confirmed_ears_and_hat_require_rear_support_for_hair(tmp_path):
    from app.head_zones import ANGLES

    front = [
        dict(label="ear", score=0.8, box=[180, 90, 210, 120]),
        dict(label="ear", score=0.8, box=[302, 90, 332, 120]),
        dict(label="hat", score=0.8, box=[140, 21, 372, 88]),
    ]
    views = {k: front for k in ANGLES}
    im = Image.new("RGBA", (512, 512))
    im.paste("white", (100, 20, 412, 490))
    for k in ANGLES:
        im.save(tmp_path / f"{k}.png")
    assert set(evidence(tmp_path, views)["bands"]) == {"ears", "hat"}
    im.paste("black", (200, 90, 312, 145))
    im.save(tmp_path / "back.png")
    assert set(evidence(tmp_path, views)["bands"]) == {"ears", "hat", "hair"}
