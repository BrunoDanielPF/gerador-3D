import cv2
import numpy as np
import pytest

from private_studio.drawn_eyes import ROLES, detect, marks, score

INK = (30, 20, 20, 255)


def frames(kind="arc"):
    refs = {}
    for role in ROLES:
        im = refs[role] = np.full((512, 512, 4), 255, "uint8")
        for x in [225, 285] if role == "front" else [230]:
            if kind == "arc":
                cv2.ellipse(im, (x, 155), (9, 5), 0, 180, 360, INK, 2)
            else:
                cv2.rectangle(im, (x - 2, 150), (x + 2, 159), INK, -1)
                if kind == "brow":
                    cv2.rectangle(im, (x - 6, 140), (x + 6, 143), INK, -1)
    return refs


@pytest.mark.parametrize("kind,expected", [("arc", "arc"), ("brow", "dot")])
def test_required_views(kind, expected):
    refs = frames(kind)
    group = detect(refs)
    assert [m["kind"] for m in group["front"]] == [expected] * 2
    refs["left"][:, :, 3] = 0
    assert detect(refs) is None


def test_reject_ambiguity_and_unconfirmed_dots():
    assert detect(frames("dot")) is None
    refs = frames()
    refs["left"] = refs["front"]
    assert detect(refs) is None


def test_ignore_mouth():
    im = np.full((512, 512, 4), 255, "uint8")
    for x in (225, 241):
        cv2.ellipse(im, (x, 155), (8, 5), 0, 0, 180, INK, 2)
    assert not any(item["kind"] == "arc" for item in marks(im))
    with pytest.raises(ValueError):
        marks(im[:256])


def test_overlay_missing_and_transparency():
    im = frames()["front"]
    boxes = [m["box"] for m in marks(im)]
    empty = im.copy()
    empty[:, :, 3] = 0
    assert score(im, im, boxes)["overlap"] == 1
    assert score(im, empty, boxes)["overlap"] == 0
    assert score(empty, im, boxes) is None
