"""Replay wheel materials on the selected chassis and passenger controls."""

import sys
import json
import zipfile
from beta_chassis_motion import OUT as CHASSIS, SOURCES, TREAD, ROOT as ROOT, godot
from private_studio.tire_surface import separate

FIXED = "--fixed" in sys.argv
BASE = TREAD.parent / ("tire-fixed" if FIXED else "tire-surface")


def stage():
    report = {}
    src = BASE / "source"
    src.mkdir(parents=True, exist_ok=True)
    items = []
    for k in SOURCES:
        control = k in ("cat", "capy")
        rig = k if control else "car"
        pack = BASE / k / rig
        pack.mkdir(parents=True, exist_ok=True)
        colors = json.loads((TREAD / k / "pack/metadata.json").read_text())["motion"][
            "tread_trial"
        ]
        report[k] = []
        with zipfile.ZipFile(pack / "godot-asset.zip", "w") as z:
            for i, row in enumerate(colors):
                name = f"motion-{i}.glb"
                old = (
                    TREAD / k / "pack" / name
                    if control
                    else CHASSIS / "source" / f"{k}-{i}-fit.glb"
                )
                report[k].append(separate(old, pack / name, row["color"], fixed=FIXED))
                z.write(pack / name, name)
                tag = f"{k}-{i}"
                (src / (tag + ".glb")).write_bytes((pack / name).read_bytes())
                items.append(dict(id=tag, unlit=True, motion=True))
                if control and i and not FIXED:
                    tag += "-before"
                    (src / (tag + ".glb")).write_bytes(old.read_bytes())
                    items.append(dict(id=tag, unlit=True, motion=True))
        godot(pack.parent, "check_package_motion.gd", [rig])
        prior = TREAD / k / "after" / rig if control else CHASSIS / k / rig
        for i in range(3):
            a, b = [
                json.loads((p / f"poses-{i}.json").read_text()) for p in (prior, pack)
            ]
            if len(a) != 33 or a != b:
                raise ValueError("Pose drift")
        print(k, report[k][0], flush=True)
    (BASE / "plan.json").write_text(json.dumps(report))
    (BASE / "sources.json").write_text(json.dumps(items))
    godot(BASE, "render_beta.gd", [], False)


if __name__ == "__main__":
    stage()
