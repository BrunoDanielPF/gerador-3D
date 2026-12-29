import numpy as np
import cv2
from private_studio.mark_owner import marks, owners, sample


def test_small_mark_and_large_surface():
    frame = np.full((512, 512, 4), 255, np.uint8)
    frame[:, :, :3] = [112, 192, 90]
    cv2.circle(frame, (270, 222), 17, (192, 22, 20, 255), -1)
    frame[10:100, 20:200, :3] = 0
    detections = marks(frame)
    assert len(detections) == 1
    assert np.allclose(detections[0][0], [270, 222])
    assert np.array_equal(
        sample(frame, np.tile([270, 222], (40000, 1))),
        np.tile([192, 22, 20], (40000, 1)),
    )


def test_only_compatible_neighbor_owns_mark():
    mark = dict(
        role="front",
        xyz=np.array([0.0, 0.0, 1.0]),
        ray=np.array([0, 0, 1]),
        scale=0.1,
        area=220,
        color=np.array([15.0, 12.0, 14.0]),
    )
    other = dict(mark, role="front_left", area=180, ray=np.array([0.7, 0, 0.7]))
    assert owners([other, mark]) == [mark]
    for change in [
        dict(role="front"),
        dict(color=np.full(3, 220)),
        dict(xyz=np.zeros(3)),
        dict(ray=np.array([0, 0, -1])),
        dict(scale=0.5),
    ]:
        assert not owners([mark, dict(other, **change)])


def test_tiny_pair_requires_two_diagonals():
    from private_studio.mark_owner import tiny_match

    def frame(spacing):
        rgb = np.full((512, 512, 4), 255, np.uint8)
        if spacing:
            for x in [246, 246 + spacing]:
                rgb[86:90, x : x + 4, :3] = 20
        return (rgb, None, None)

    cameras = dict(front=frame(18), front_left=frame(13), front_right=frame(12))
    assert len(tiny_match(cameras)) == 2
    cameras["front_right"] = frame(0)
    assert tiny_match(cameras) == []
    cameras["front_right"] = frame(24)
    assert tiny_match(cameras) == []


def test_existing_pair_tolerates_vertical_drift_but_not_unrelated_marks():
    from private_studio.mark_owner import existing_pair

    frame = np.full((512, 512, 4), 255, np.uint8)
    for x in [245, 263]:
        frame[91:95, x : x + 4, :3] = 15
    assert existing_pair(frame, [256, 101], 18)
    assert not existing_pair(frame, [256, 150], 18)
    assert not existing_pair(frame, [300, 94], 18)
    frame[91:95, 245:249, :3] = 255
    assert not existing_pair(frame, [256, 94], 18)
