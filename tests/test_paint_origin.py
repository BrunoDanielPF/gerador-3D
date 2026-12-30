from types import SimpleNamespace
import numpy as np
from PIL import Image
import pytest
import trimesh
from app.paint_origin import capture, before_projection, record
from private_studio.reserve import recorded, improved


def test_only_unobserved_unprotected_prior_tracks_projection(tmp_path):
    sampler = SimpleNamespace(
        last_observed=np.array([True, False, False, False, False, False]),
        last_protected=np.array([False, True, False, False, False, False]),
        last_diagnostics={"conflicts": None},
    )
    a = capture(
        sampler,
        np.tile([0.65, 0.42, 0.22], (6, 1)),
        np.array([0.0, 0.0, 0.1, 0.0, 0.0, 0.0]),
        np.ones((2, 3), bool),
    )
    assert a.tolist() == [[True] * 3, [False] * 3]
    rgb = np.tile(np.array([165, 107, 56], np.uint8), (2, 3, 1))
    a = before_projection(a, rgb)
    projected = rgb.copy()
    projected[0, 0] += 18
    projected[0, 1] += 19
    projected[0, 2] += 5
    final = projected.copy()
    final[0, 2] += 1
    info = record(tmp_path, "model", a, projected, final)
    assert info["shifted"] == 1 and info["excluded"] == 2
    path = tmp_path / info["file"]
    absent = np.zeros(a.shape, bool)
    assert recorded(path, final[::-1], absent, ~absent, absent).tolist() == [
        [False] * 3,
        [True, False, False],
    ]
    assert not recorded(path, final[::-1], absent, ~absent, ~absent).any()
    Image.new("L", (3, 2), 124).save(path)
    with pytest.raises(ValueError):
        recorded(path, final[::-1], absent, ~absent, absent)


def test_tracked_rejects_one_bad_diagonal():
    scores = dict(
        original=[[15, 0.4, 1.0]] * 8,
        anchored=[[12, 0.38, 1.0]] * 8,
        tracked=[[11, 0.37, 1.0]] * 8,
    )
    assert improved(scores)
    scores["tracked"][6] = [11, 0.39, 1.0]
    assert not improved(scores)


def test_export_records_pre_projection_origin(tmp_path, monkeypatch):
    from app.mesh import export_asset
    from app.texturing import TextureBaker, camera_matrices
    from app.model_job_state import read_verified_export

    source = trimesh.creation.icosphere(subdivisions=2)
    source.visual.vertex_colors = [80, 120, 180, 255]
    matrix, eye, target = camera_matrices([0, 0, 4, 0, 0], [0, 0, 0])

    class Sampler:
        def sample_surface(self, points, normals):
            self.last_observed = points[:, 0] > 0
            self.last_diagnostics = {
                "conflicts": np.where(
                    self.last_observed[:, None], [0.15, 0.65, 0.35], [0.22, 0.25, 0.3]
                )
            }
            return np.tile([0.65, 0.42, 0.22], (len(points), 1))

    def shift(mesh, *args):
        material = mesh.visual.material
        a = np.array(material.baseColorTexture)
        a[a[:, :, 0] > 0] += 4
        material.baseColorTexture = Image.fromarray(a)
        return dict(applied=True)

    monkeypatch.setattr("app.regional_projection.select_projection", shift)
    camera = dict(
        position=eye.tolist(), target=target.tolist(), fov=40, projection_enabled=True
    )
    baker = TextureBaker(
        source,
        Image.new("RGBA", (512, 512), "white"),
        Sampler(),
        256,
        0,
        calibration=(camera, matrix),
    )
    baker.projection_inputs = ({}, {})
    export_asset(source, tmp_path, 100, 2, False, appearance=baker)
    info = read_verified_export(tmp_path)["lods"][0]["paint_origin"]
    assert info["shifted"] > 100 and info["unchanged"] == 0
    mask = np.asarray(Image.open(tmp_path / info["file"]))
    conflicts = np.asarray(Image.open(tmp_path / "diagnostics/model-conflicts.png"))
    assert (conflicts[mask == 128, 1] < 100).all()
