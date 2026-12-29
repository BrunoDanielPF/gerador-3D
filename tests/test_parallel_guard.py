import numpy as np
from private_studio.parallel_guard import allow, footprint


def test_overlap_rejects_fragment_even_when_global_errors_decrease():
    scores = dict(original=[[25, 0.5, 1]] * 8, detail=[[19, 0.4, 1]] * 8)
    ref = np.full((48, 48, 3), 200, dtype="f")
    ref[14:34, 14:34] = 20
    valid = np.ones((48, 48), bool)
    assert footprint(ref, ref, valid) == 1
    split = ref.copy()
    split[:, 19:29] = 200
    overlap = footprint(ref, split, valid)
    assert overlap == 0.5
    assert not allow(scores, [dict(delta=[-1, -2], overlap=overlap)])
    assert allow(scores, [dict(delta=[-1, -2], overlap=1)])
    assert not allow(scores, [dict(delta=[0, 0.1], overlap=1)])
    scores["detail"][7] = [25, 0.51, 1]
    assert not allow(scores, [])
