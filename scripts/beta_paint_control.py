"""Blind local fill test on four earlier development assets. No changes to the benchmark."""

import json
import sys
from pathlib import Path
import numpy as np
from PIL import Image
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.geodesic_paint import complete
from app.local_paint import recorded_paint_masks
from app.texturing import rasterize_uv

ROOT = Path(__file__).resolve().parents[1]
CONTROLS = {
    "pescador": "51d28181-fedc-44fd-acf3-50302f14d0d6",
    "capivara": "f0a12274-029f-4cc8-8b3f-0e25d7ed16ae",
    "gato": "9cd48c55-1817-46f9-abac-ee677f314603",
    "bau": "3c947d5c-284b-480a-91a9-e7af4616712a",
}
FALLBACK = np.array([165, 107, 56])


def assess(folder):
    mesh = trimesh.load(folder / "model.glb", force="mesh", process=False)
    texture = np.asarray(mesh.visual.material.baseColorTexture.convert("RGB"))[::-1]
    seen, missing, protected = recorded_paint_masks(
        np.array(Image.open(folder / "diagnostics/model-conflicts.png").convert("RGB"))[
            ::-1
        ]
    )
    pos, norm = rasterize_uv(
        mesh,
        mesh.faces,
        mesh.visual.uv,
        np.arange(len(mesh.vertices)),
        len(texture),
        record_faces=True,
    )
    occupied = pos[:, :, 3] > 0.5
    ids = np.rint(norm[occupied, 3] - 1).astype(int)
    rgb = texture[occupied].astype(float)
    observed = (seen & ~protected)[occupied]
    target = (missing & ~protected)[occupied] & np.all(rgb == FALLBACK, axis=1)
    # Hold out entire observed faces. Use the identical evaluation subset for both colors.
    hide = (ids % 5 == 0) & observed
    hidden = rgb.copy()
    hidden[hide] = FALLBACK
    trial, ok = complete(mesh, ids, observed & ~hide, hidden)
    test = hide & ok

    def error(a):
        return float(np.abs(a - rgb[test]).mean())

    filled, reachable = complete(mesh, ids, observed, rgb)
    result = rgb.copy()
    result[target & reachable] = filled[target & reachable]
    np.testing.assert_array_equal(rgb[~target], result[~target])
    return dict(
        surface=int(len(ids)),
        fallback=int(target.sum()),
        reachable=int((target & reachable).sum()),
        held=int(test.sum()),
        fixed_mae=round(error(FALLBACK), 2),
        local_mae=round(error(trial[test]), 2),
    )


if __name__ == "__main__":
    print(
        json.dumps(
            {
                key: assess(ROOT / "data/models" / value)
                for key, value in CONTROLS.items()
            },
            indent=2,
        )
    )
