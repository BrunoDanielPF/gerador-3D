"""Eight-view wheel-preserving proportion study on actual animated GLBs."""

import json
import zipfile
import numpy as np

from beta_clearance import TREAD, ROOT as ROOT, SOURCES, godot
from private_studio.chassis_fit import export, transform, ROLES as ROLES

OUT = TREAD.parent / "chassis-fit"


def stage():
    (OUT / "source").mkdir(parents=True, exist_ok=True)
    report = {}
    items = []
    for k, folder in SOURCES.items():
        rig = k if k in ["cat", "capy"] else "car"
        base = OUT / k / rig
        base.mkdir(parents=True, exist_ok=True)
        plan = None
        with zipfile.ZipFile(base / "godot-asset.zip", "w") as z:
            for i in range(3):
                name = f"motion-{i}.glb"
                plan = export(TREAD / k / "pack" / name, base / name, plan, folder)
                z.write(base / name, name)
        godot(base.parent, "check_package_motion.gd", [rig])
        for i in range(3):
            a, b = [
                json.loads((p / f"poses-{i}.json").read_text())
                for p in [TREAD / k / "after" / rig, base]
            ]
            if len(a) != 33 or len(b) != 33:
                raise ValueError("Pose count")
            for x, y in zip(a, b, strict=True):
                if x.keys() != y.keys():
                    raise ValueError("Bone mismatch")
                for key in x:
                    target = transform(x[key][3], plan["scale"], plan["roof"])
                    if not np.allclose(target, y[key][3], atol=1e-6) or not np.allclose(
                        x[key][:3], y[key][:3], atol=1e-6
                    ):
                        raise ValueError(key)
        report[k] = plan
        (OUT / "source" / (k + ".glb")).write_bytes(
            (base / "motion-0.glb").read_bytes()
        )
        items.append(dict(id=k, motion=True, unlit=True))
        print(k, plan["scale"], flush=True)
    (OUT / "plan.json").write_text(json.dumps(report))
    (OUT / "sources.json").write_text(json.dumps(items))
    godot(OUT, "render_beta.gd", [], False)


if __name__ == "__main__":
    stage()
