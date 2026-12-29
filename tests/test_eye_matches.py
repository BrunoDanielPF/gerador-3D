import numpy as np
import cv2
import pytest
from private_studio.eye_placement import stencil
from private_studio.eye_matches import match, preserves
from private_studio.drawn_eyes import marks


def test_duplicate_loss_and_transparent_stroke():
    ref = np.full((512, 512, 4), 255, "uint8")
    cv2.ellipse(ref, (225, 155), (9, 5), 0, 180, 360, (20, 20, 20, 255), 2)
    features = marks(ref)
    boxes = np.array([m["box"] for m in features], float)
    baseline = match(ref, ref, boxes)
    assert baseline == dict(expected=1, detected=1, missing=0, extra=0)
    duplicate = ref.copy()
    duplicate[:, 245:275] = ref[:, 210:240]
    doubled = match(ref, duplicate, boxes)
    assert doubled["extra"] == 1
    assert not preserves(baseline, baseline, doubled)
    assert preserves(baseline, doubled, baseline)
    duplicate[:, :, 3] = 0
    missing = match(ref, duplicate, boxes)
    assert missing["missing"] == 1
    assert not preserves(baseline, baseline, missing)
    assert preserves(None, baseline, missing)
    assert preserves(doubled, baseline, missing)


def test_stencil_does_not_capture_neighbour():
    ref = np.full((512, 512, 4), 255, "uint8")
    for x in [210, 240]:
        cv2.rectangle(ref, (x, 120), (x + 5, 131), (20, 20, 20, 255), -1)
    mask = stencil(ref, marks(ref)[0])
    assert mask[124, 212, 0] == 1
    assert not mask[:, 235:].any()
    with pytest.raises(ValueError):
        stencil(ref, dict(box=[1, 2, 3, 4]))
