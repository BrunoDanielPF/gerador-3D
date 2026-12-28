from replay_paint import models, CASES, audit, meta, ROOT, json
import zipfile, shutil, sys

if "--adaptive" in sys.argv:
    audit = audit.parent / "projection-v2"
elif "--regional" in sys.argv:
    audit = audit.parent / "projection-v1"

project = audit / "game"
project.mkdir(exist_ok=True)
expected = {}
for name in CASES:
    folder = models / (audit / (name + ".txt")).read_text()
    result = meta(folder)["motion"]
    assert result["accepted"] and len(result["levels"]) == 3
    with zipfile.ZipFile(folder / "godot-asset.zip") as archive:
        assert archive.testzip() is None
        for level, row in enumerate(result["levels"]):
            key = name + str(level)
            scene = (
                archive.read(row["scene"]).decode().replace(row["file"], key + ".glb")
            )
            (project / (key + ".tscn")).write_text(scene)
            (project / (key + ".glb")).write_bytes(archive.read(row["file"]))
            (project / "motion_body.gd").write_bytes(archive.read("motion_body.gd"))
            expected[key] = dict(
                shapes={
                    k: [0] * (5 if k == "Body" and name == "chest" else 1)
                    for k in row["colliders"]
                }
            )
(project / "expected.json").write_text(json.dumps(expected))
shutil.copyfile(
    ROOT / "data/experiments/proxies-v1/project.godot", project / "project.godot"
)
