import numpy as np
import cv2
import pytest
from private_studio.eye_integrity import evaluate, crop
from private_studio.eye_owner import rear_weight


def fixture():
    frame = np.full((180, 180, 4), 18, np.uint8)
    frame[:, :, 3] = 255
    cv2.circle(frame, (64, 74), 10, (192, 192, 192, 255), -1)
    cv2.circle(frame, (76, 89), 3, (186, 186, 186, 255), -1)
    return frame


def test_preserve_small_natural_sparkle_and_detect_repeated_main_light():
    ref = fixture()
    baseline = evaluate(ref, ref)
    assert baseline["passed"] and baseline["expected"] == 1
    extra = ref.copy()
    cv2.circle(extra, (115, 72), 10, (180, 180, 180, 255), -1)
    assert evaluate(ref, extra)["extra"]
    assert evaluate(extra, ref)["missing"]


def test_seam_inside_eye_not_present_in_reference():
    ref = fixture()
    seam = ref.copy()
    seam[60:116, 100:107, :3] = 66
    assert evaluate(ref, seam)["seam"]
    assert evaluate(seam, seam)["passed"]
    seam[94, 88, 3] = 0
    assert not evaluate(ref, seam)["passed"]
    with pytest.raises(ValueError):
        crop(ref, (90, 90), [0, 70])


def test_rear_exposure_is_based_on_depth():
    xyz = np.array([[0.0, 0, 0.0], [0, 0, 40], [-20.0, 0, 20], [20, 0, 20]])
    # Project occluders directly along all three viewing rays.
    from private_studio.eye_owner import project

    blockers = np.array([project(xyz, v)[1] * 50 for v in (3, 4, 5)])
    weights = rear_weight(np.vstack([xyz, blockers]))
    assert weights[0] == 1
    assert not weights[-3:].any()
