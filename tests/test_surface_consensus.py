import numpy as np
from private_studio.surface_consensus import vote


def test_three_visible_votes_and_protection():
    old = np.full((5, 3), 140, np.int16)
    obs = np.full((8, 5, 3), 180, np.int16)
    visible = np.ones((8, 5), bool)
    visible[2:, 1] = False
    protected = np.array([False, False, True, False, False])
    obs[:, 3, :] = np.arange(8)[:, None] * 34
    obs[:, 4, :] = 220
    tone, repair = vote(old, obs, visible, np.zeros_like(visible), protected)
    np.testing.assert_array_equal(tone[0], 161)
    np.testing.assert_array_equal(tone[1:], old[1:])
    np.testing.assert_array_equal(repair, tone)


def test_one_ink_observation_vetoes_removal():
    old = np.full((3, 3), 30, np.int16)
    colors = np.full((8, 3, 3), 184, np.int16)
    dark = np.zeros((8, 3), bool)
    dark[6, 1] = True
    tone, repair = vote(
        old, colors, np.ones_like(dark), dark, np.array([False, False, True])
    )
    np.testing.assert_array_equal(tone, old)
    np.testing.assert_array_equal(repair[0], 184)
    np.testing.assert_array_equal(repair[1:], old[1:])


def test_forehead_respects_texture_and_pattern(monkeypatch):
    import private_studio.surface_consensus as sc
    from types import SimpleNamespace
    from PIL import Image

    mesh = SimpleNamespace(
        vertices=np.zeros((1, 3)), faces=[], visual=SimpleNamespace(uv=None)
    )
    pic = Image.fromarray(np.zeros((8, 8, 3), np.uint8))
    pos = np.zeros((8, 8, 4))
    pos[:, :, 3] = 1
    monkeypatch.setattr(sc, "rasterize_uv", lambda *args: (pos, None))
    monkeypatch.setattr(sc, "depths_for", lambda *args: {"front": None})

    def visible(points, *args):
        xy = np.tile([255.5, 240.0], (len(points), 1))
        xy[0, 1] = 276
        return xy, np.ones(len(points), bool)

    monkeypatch.setattr(sc, "exposure", visible)
    protected = np.zeros((8, 8), bool)
    protected[4, 4] = True
    ref = np.full((512, 512, 4), 255, np.uint8)
    ref[:, :, :3] = 180

    def run():
        return sc.forehead(
            mesh,
            np.eye(4),
            ref,
            [[-0.2, 0, 0], [0.2, 0, 0]],
            np.array([[200, 255], [310, 255]]),
            protected,
            pic,
        )

    after = np.asarray(run())[::-1]
    assert after[4, 4].max() == 0 and after[0, 0].max() == 0
    assert after[1, 1].min() == 180
    ref[215:250, 250:260, :3] = 30
    assert run() is None
    ref[215:250, 250:260, :3] = 180
    ref[215:250, 250:260, 3] = 0
    assert run() is None
