"""Eight real input views using interpolated camera embeddings, research only."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from PIL import Image
from app.coherent_control import reconstruct_control, ANGLES
from app.generation_lock import run_exclusive
from scripts.experiment_projective_bands import sha, save

BASE = ROOT / "data/experiments/coherent-controls-v1"
OUT = ROOT / "data/experiments/eight-input-v1"


def main():
    OUT.mkdir(exist_ok=False)
    records = json.loads((BASE / "summary.json").read_text())
    protocol = dict(status="running", conditioning=ANGLES, heldout=list(range(0,360,45)),
                    offset_degrees=22.5, placement="cardinals only, yaw zero",
                    code=sha(ROOT / "app/coherent_control.py"), results={})
    save(OUT / "protocol.json", protocol)
    for case in ("fisher", "cat", "capy", "chest"):
        paths = {r: BASE / case / "references" / (r+".png") for r in ANGLES}
        hashes = {r: sha(p) for r,p in paths.items()}
        if hashes != records[case]["reference_sha256"]:
            raise ValueError("Reference drift")
        print(case, flush=True)
        mesh, stats = reconstruct_control({r: Image.open(p).convert("RGBA") for r,p in paths.items()},
                                          "eight_interpolated", notify=lambda _: None)
        path = OUT / (case+".glb")
        mesh.export(path)
        protocol["results"][case] = dict(stats=stats, mesh=sha(path), inputs=hashes)
        save(OUT / "protocol.json", protocol)
    protocol["status"] = "completed"
    save(OUT / "protocol.json", protocol)


if __name__ == "__main__":
    run_exclusive(main)
