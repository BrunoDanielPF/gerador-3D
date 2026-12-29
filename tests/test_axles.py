import numpy as np
import trimesh
from private_studio.axles import sections, candidate

PARAMS = [0.4, 0.62, -0.54, 0.12, 0.12, 0.16]


def vehicle(shift=0, missing=False):
    wheels = []
    for side in (-1, 1):
        for axle in (0.59, -0.56):
            wheel = trimesh.creation.cylinder(radius=0.11, height=0.14, sections=96)
            wheel.apply_transform(
                trimesh.transformations.rotation_matrix(np.pi / 2, [0, 1, 0])
            )
            wheel.apply_translation([side * 0.4, 0.11, axle + shift * (side > 0)])
            wheels.append(wheel)
    return trimesh.util.concatenate(wheels[:-1] if missing else wheels)


def test_cross_sections_recover_grounded_axles():
    params = PARAMS.copy()
    fit = sections(vehicle(), params)
    np.testing.assert_allclose(fit, [0.4, 0.59, -0.56, 0.11], atol=0.0005)
    assert params == PARAMS


def test_ambiguous_or_incomplete_wheels_are_not_changed():
    assert sections(vehicle(shift=0.032), PARAMS) is None
    assert sections(vehicle(missing=True), PARAMS) is None
    assert candidate([vehicle()] * 2, dict(kind="wheels")) is None
    assert candidate([vehicle()] * 3, dict(kind="head")) is None
