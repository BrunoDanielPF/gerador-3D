"""Import the actual motion wrappers and check all their collision attachments."""

from check_passenger import out
from zipfile import ZipFile
from pathlib import Path
import subprocess
import json


def check():
    root = out / "godot"
    root.mkdir(exist_ok=True)
    (root / "project.godot").write_text(
        'config_version=5\n[application]\nconfig/name="Passenger fixture"\n'
    )
    expected = {}
    for key in ("cat", "capy", "chest", "fisher"):
        sub = root / key
        sub.mkdir(exist_ok=True)
        with ZipFile(out / key / "godot-asset.zip") as archive:
            (sub / "motion_body.gd").write_bytes(archive.read("motion_body.gd"))
            for i in range(3):
                stem = f"motion-{i}"
                for ext in (".tscn", ".glb"):
                    (sub / (stem + ext)).write_bytes(archive.read(stem + ext))
                config = json.loads(
                    (sub / (stem + ".tscn"))
                    .read_text(encoding="utf8")
                    .split("configuration = ")[1]
                )
                assert ("Passenger" in config["shapes"]) == (key in ("cat", "capy"))
                expected[key + "/" + stem] = config
    (root / "expected.json").write_text(json.dumps(expected))
    args = ["godot_console", "--headless", "--path", str(root)]
    subprocess.run(args + ["--import"], check=True, timeout=100)
    (root / "checked.json").unlink(missing_ok=True)
    subprocess.run(
        args
        + [
            "--script",
            str(Path(__file__).resolve().with_name("check_component_scenes.gd")),
        ],
        check=True,
        timeout=60,
    )
    data = json.loads((root / "checked.json").read_text())
    assert set(data) == set(expected)
    for name in expected:
        assert set(expected[name]["shapes"]) == set(data[name])


if __name__ == "__main__":
    check()
