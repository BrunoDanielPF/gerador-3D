import json
from pathlib import Path
import numpy as np
import pytest
import trimesh
from private_studio.tire import adjust, volume, profile, repair
from private_studio.multiview import refine_tires


def tire():
    mesh = trimesh.creation.cylinder(radius=0.2, height=0.13, sections=96)
    mesh.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [0, 1, 0]))
    pivot = np.array([0.44, 0.2, 0.54])
    return mesh.vertices.copy() + pivot, pivot, mesh.faces


def test_known_round_and_deformed():
    xyz, pivot, faces = tire()
    unmodified, report = adjust(xyz, pivot, faces)
    assert not report["amount"]
    np.testing.assert_array_equal(xyz, unmodified)
    xyz[:, 1] = pivot[1] + (xyz[:, 1] - pivot[1]) * 0.96
    result, report = adjust(xyz, pivot, faces)
    assert report["amount"] > 0
    assert report["after"]["runout"] < 0.5 * report["before"]["runout"]
    np.testing.assert_array_equal(xyz[:, 0], result[:, 0])
    assert volume(result[faces]) == pytest.approx(volume(xyz[faces]), rel=1e-6)


def test_refuse_unconfirmed_axis_and_in_place_writes(tmp_path):
    xyz, pivot, faces = tire()
    with pytest.raises(ValueError):
        profile(xyz, pivot + np.array([0, 1, 0]))
    with pytest.raises(ValueError):
        repair(tmp_path / "clip", tmp_path / "clip")
    xyz[:, 1] = pivot[1] + (xyz[:, 1] - pivot[1]) * 0.45
    assert adjust(xyz, pivot, faces)[1]["amount"] == 0


def test_rollback_if_any_lod_fails(tmp_path, monkeypatch):
    from private_studio import tire as module

    folder = tmp_path / "job"
    folder.mkdir()
    for level in range(3):
        (folder / f"motion-{level}.glb").write_bytes(b"original")

    def fake_repair(source, dest):
        dest.write_bytes(b"candidate")
        return {}

    def fake_audit(source, *_):
        return dict(
            accepted=source.name != "motion-1.glb", views={}, relative_volume_error=0
        )

    monkeypatch.setattr(module, "repair", fake_repair)
    monkeypatch.setattr(module, "audit", fake_audit)
    meta = dict(
        motion=dict(
            levels=[dict(proposal=dict(kind="wheels"), parts={}) for _ in range(3)]
        ),
        lods=[dict(file="test.glb")] * 3,
    )
    assert not refine_tires(folder, meta)
    for level in range(3):
        assert (folder / f"motion-{level}.glb").read_bytes() == b"original"


def test_saved_control_measurements():
    data = json.loads(
        (
            Path(__file__).resolve().parents[1] / "docs/experimentos/tire-v1.json"
        ).read_text()
    )
    assert set(data) == {"car", "cat", "capy"}
    for levels in data.values():
        assert len(levels) == 3
        for row in levels:
            assert row["relative_volume_error"] < 1e-5
            assert (
                row["min_iou"] >= 0.999
                and row["max_mae"] <= 0.005
                and row["max_overlap"] <= 0.001
            )
            assert len(row["wheels"]) == 4
            for wheel in row["wheels"].values():
                for metric in ("runout", "tilt", "gap", "radius"):
                    assert wheel["after"][metric] <= wheel["before"][metric] + 1e-7
