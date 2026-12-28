import numpy as np
import trimesh
from app.local_detail import guarded, learn, contacts, dark_core


def test_muzzle_excludes_small_eye_components():
    ref = np.full((40, 40, 4), 205, "uint8")
    ref[10:36, 7:33, :3] = 60
    ref[3:5, 3:5, :3] = 0
    mask = dark_core(np.ones((40, 40), bool), ref)
    assert mask[20, 20] and not mask[3, 3]


def test_no_aggregate_gain_can_hide_a_bad_pose():
    base = np.tile([150, 30.0], (8, 1))
    best = base - [10, 1]
    assert guarded(base, best)
    for value in (31, np.nan):
        other = best.copy()
        other[6, 1] = value
        assert not guarded(base, other)
    assert not guarded(base, best[:7])


def test_inactive_geometry_does_not_need_training():
    xyz = trimesh.creation.box().vertices
    assert not learn(xyz, np.zeros(len(xyz), bool), {}, {}, {}, {}).any()


def test_small_island_requires_unique_contact():
    main = trimesh.creation.icosphere(subdivisions=3)
    little = trimesh.creation.box().apply_translation([4, 0, 0])
    parts = {"Body": trimesh.util.concatenate([main, little]), "hat": little}
    assert not contacts(parts)  # exceeds the one-percent limit
    parts["Body"] = trimesh.util.concatenate(
        [trimesh.creation.icosphere(subdivisions=4), little]
    )
    assert contacts(parts)[0][0] == "hat"
    parts["other"] = little
    assert not contacts(parts)
