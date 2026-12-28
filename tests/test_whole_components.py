import numpy as np
import pytest
import trimesh
from app.whole_components import fuse_atlas, instances, reconstruct
from app.part_fitting import observations, matches
from app.coherent_control import known_cameras
from app.component_depth import project


def test_one_camera_has_one_vote_and_disagreement_is_rejected():
    uv = np.array([[0.1, 0.3], [0.3, 0.7]])
    rgb = np.array([[50, 60, 70], [10, 10, 10]])
    ids, _ = fuse_atlas(
        [np.repeat(uv, 4, axis=0)], [np.repeat(rgb, 4, axis=0)], (10, 10)
    )
    assert len(ids) == 0
    ids, colors = fuse_atlas(
        [np.repeat(uv, 4, axis=0), uv],
        [np.repeat(rgb, 4, axis=0), np.array([[70, 80, 90], [200, 200, 200]])],
        (10, 10),
    )
    assert len(ids) == 1
    np.testing.assert_array_equal(colors, [[60, 70, 80]])


def test_multiple_detections_in_same_view_cannot_confirm_a_part():
    mask = np.zeros((100, 100), bool)
    mask[10:25, 5:20] = True
    views = {r: np.ones((100, 100, 4), np.uint8) * 255 for r in "abc"}
    records = {r: [["ear", 0.8, []], ["wing", 0.4, []]] for r in views}
    masks = {f"{r}_{i}": mask for r in views for i in range(2)}
    assert list(instances(records, masks, views)) == ["ear"]
    del records["c"]
    assert instances(records, masks, views) == {}


def test_triangulate_centers_with_unlabelled_mesh():
    obj = trimesh.creation.box()
    cams = known_cameras(obj)
    point = np.array([0.15, -0.17, 0.1])
    views = {}
    for r, (_, matrix) in cams.items():
        x, y = np.rint(project(point[None], matrix, 256)[0]).astype(int)
        m = np.zeros((256, 256), bool)
        m[y - 8 : y + 8, x - 8 : x + 8] = True
        views[r] = [m]
    found = list(matches(observations(views, cams), cams, obj.bounds))
    assert any(
        len(track) == 8 and np.linalg.norm(p - point) < 0.02 for p, track in found
    )
    with pytest.raises(ValueError):
        list(reconstruct(obj, cams, {}, {}))
