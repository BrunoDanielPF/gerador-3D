import numpy as np
import pytest
from private_studio.diagonal_fill import admissible, project, FALLBACK


def test_only_confirmed_unobserved_prior_can_change():
    rgb = np.tile(FALLBACK, (1, 6, 1)).astype("uint8")
    rgb[0, 4, 1] += 1
    seen, missing, protected, diagonal = np.zeros((4, 1, 6), bool)
    seen[0, 1] = True
    missing[:] = True
    missing[0, 2] = False
    protected[0, 3] = True
    diagonal[0, :5] = True
    assert admissible(rgb, seen, missing, protected, diagonal).tolist() == [
        [True, False, False, False, False, False]
    ]
    with pytest.raises(ValueError):
        admissible(rgb, seen, missing, protected, diagonal.astype("uint8"))
    with pytest.raises(ValueError):
        admissible(rgb, seen, missing, protected, diagonal[:, :2])


def test_require_named_cardinal_and_oblique_views():
    for keys in [
        [],
        ["front", "left", "right", "back"],
        [
            "front",
            "left",
            "right",
            "back",
            "front_left",
            "front_right",
            "back_left",
            "top",
        ],
    ]:
        with pytest.raises(ValueError, match="camera"):
            project(None, dict.fromkeys(keys), None)


def test_transfer_trial_uses_shared_observations_and_identifies_real_brown(monkeypatch):
    import trimesh
    from PIL import Image
    from app.turnaround import CANONICAL_AZIMUTHS
    from private_studio import diagonal_fill as fill

    mesh = trimesh.Trimesh(
        vertices=[[0.0, 0, 0], [1, 0, 0], [0, 1, 0]], faces=[[0, 1, 2]], process=False
    )
    mesh.visual = trimesh.visual.TextureVisuals(
        uv=mesh.vertices[:, :2],
        material=trimesh.visual.material.PBRMaterial(
            baseColorTexture=Image.new("RGB", (2, 2), tuple(FALLBACK))
        ),
    )
    cameras = {
        name: (Image.new("RGBA", (2, 2), "white"), {}, None)
        for name in CANONICAL_AZIMUTHS
    }
    conflicts = np.full((2, 2, 3), [56, 63, 76], dtype=np.uint8)
    conflicts[0, 0] = [38, 165, 89]
    pos = np.zeros((2, 2, 4), dtype="f")
    pos[:, :, 3] = 1
    pos[0, 0, 0] = 1
    norm = np.zeros_like(pos)
    norm[:, :, 2:] = 1
    monkeypatch.setattr(fill, "rasterize_uv", lambda *args, **kw: (pos, norm))

    class Sampler:
        def __init__(self, *args):
            self.last_labels = np.array([0, 0, -1, -1])
            self.last_observed = self.last_labels >= 0

        def sample_surface(self, *args):
            return np.array(
                [[1, 0, 0], [0, 0, 1], [0.65, 0.42, 0.22], [0.65, 0.42, 0.22]]
            )

    monkeypatch.setattr(fill, "ReferenceSetSampler", Sampler)
    with pytest.raises(ValueError, match="diffusion"):
        project(mesh, cameras, conflicts, compare_transport=True)
    variants, stats = project(
        mesh, cameras, conflicts, spread=True, compare_transport=True
    )
    assert stats["original_prior"] == 4 and stats["original_missing_prior"] == 3
    assert stats["transport_prior"] == stats["spread_prior"] == 0
    a, b = (np.asarray(variants[k]) for k in ("spread", "transport"))
    assert np.array_equal(a[1], b[1])
    assert a[0, 0].tolist() == [128, 0, 128] and b[0, 0].tolist() == [0, 0, 255]


def test_benchmark_brightness_preserves_silhouette_and_source():
    from scripts.beta_eight_projection import input_brightness

    pixels = np.array([[[150, 176, 202, 255], [255, 255, 255, 93]]], dtype=np.uint8)
    result = input_brightness(pixels)
    assert result.tolist() == [[[127, 149, 171, 255], [216, 216, 216, 93]]]
    assert pixels[0, 0, 0] == 150
