import numpy as np
from private_studio.face_match import front_landmarks, links, remap, candidates
from scripts.beta_faces import guard, local_scores
from scripts.beta_eye_depth import final_gate
from private_studio.face_match import eye_depth, reframed


def landmark(x, y=220, w=50, kind="eye"):
    return kind, np.array([x, y], float), np.array([w, w], float)


def test_pair_and_overlap_require_unique_solution():
    eyes = [landmark(200), landmark(312)]
    assert not front_landmarks(eyes[:1])
    assert not front_landmarks([*eyes, landmark(322)])
    assert not front_landmarks([eyes[0], landmark(312, 270)])
    marks = front_landmarks(
        [*eyes, landmark(256, 300, 60, "mouth"), landmark(256, 300, 40, "nose")]
    )
    assert [m[0] for m in marks] == ["eye", "eye", "mouth"]


def test_reject_giant_and_nested_detections():
    records = [
        dict(label="an eye", box=b, score=0.45)
        for b in [
            [10, 10, 200, 200],
            [50, 50, 80, 80],
            [51, 51, 80, 80],
            [10, 10, 11, 11],
        ]
    ]
    assert len(candidates(records, (1, np.zeros(2)))) == 1


def test_link_requires_depth_and_target_of_same_size():
    front = [landmark(200), landmark(312)]
    depth = np.zeros((512, 512, 4))

    def paired(target):
        return links(front, depth, np.eye(4), [target], 1)

    assert not paired(landmark(275, 255))
    depth[220, 312, 3] = 1
    assert not paired(landmark(330, 255))
    assert not paired(landmark(275, 255, 10))
    assert not paired(landmark(275, 255, 50, "nose"))
    assert paired(landmark(275, 255))


def test_movement_preserves_unrelated_regions_and_silhouette():
    ref = np.zeros((128, 128, 4), dtype="uint8")
    ref[30:90, 30:90, 3] = 255
    ref[45:50, 60:65, 1] = 250
    ref[35, 85, :3] = 150
    warped = remap(
        ref, [("eye", np.array([50, 47]), np.array([62, 47]), np.array([18, 18]))]
    )
    assert warped[47, 50, 1] == 250
    assert warped[47, 62, 1] == 0
    np.testing.assert_array_equal(warped[:, :, 3], ref[:, :, 3])
    np.testing.assert_array_equal(warped[35, 85], ref[35, 85])


def test_regression_cannot_hide_in_average():
    labels = ["front-eye0", "front-eye1", "front_left-eye0", "front_right-eye0"]
    scores = {k: [[8, 0.32], [7, 0.30], [4, 0.22]] for k in labels}
    assert guard(scores)
    scores[labels[0]][2][1] = 0.31
    assert not guard(scores)
    del scores[labels[0]]
    assert not guard(scores)
    assert local_scores([np.zeros((10, 10, 4), "uint8")] * 4) is None


def test_final_camera_cannot_hide_a_damaged_view():
    regions = {
        k: [[9, 0.5], [7, 0.32], [6, 0.3]]
        for k in ["front-eye0", "front-eye1", "front_left-eye0", "front_right-eye0"]
    }
    scores = np.tile([[0.80, 21, 0.45], [0.84, 17, 0.4]], (8, 1, 1))
    assert final_gate(scores, regions)
    assert not final_gate(scores[:-1], regions)
    scores[0, 1, 0] = 0.79
    assert not final_gate(scores, regions)
    scores[0, 1, 0] = 0.81
    scores[0, 1, 2] = 0.5
    assert not final_gate(scores, regions)


def test_depth_needs_two_consistent_disparities():
    views = {"front": (np.eye(4), None)}
    anchors = {}
    for role, sign in [("front_left", 1), ("front_right", -1)]:
        mat = np.eye(4)
        mat[0, 2] = sign
        views[role] = (mat, None)
        anchors[role] = [
            ("eye", np.zeros(2), np.array([sign * 32, 0.0]), np.ones(2) * 55)
        ]
    assert np.isclose(eye_depth(views, anchors)[0], -0.125)
    anchors["front_left"][0][2][0] = -32
    assert eye_depth(views, anchors) is None
    del anchors["front_right"]
    assert eye_depth(views, anchors) is None


def test_reframing_matches_centered_godot_bounds_without_moving_reference():
    import trimesh

    source = trimesh.creation.box(extents=[2, 1, 1])
    target = trimesh.creation.box(extents=[2, 1, 0.8])
    target.apply_translation([0.1, 3.0, -0.1])
    matrix = np.eye(4)
    matrix[:3, :3] *= 2 / np.linalg.norm(source.extents)
    ref = np.zeros((4, 4, 4))
    adjusted, image = reframed(source, target, {"front": (matrix, ref)})["front"]
    assert image is ref
    projected = target.vertices @ adjusted[:3, :3].T + adjusted[:3, 3]
    expected = (
        (target.vertices - target.bounds.mean(0)) * 2 / np.linalg.norm(target.extents)
    )
    np.testing.assert_allclose(projected, expected)
    np.testing.assert_array_equal(matrix[:3, 3], np.zeros(3))
