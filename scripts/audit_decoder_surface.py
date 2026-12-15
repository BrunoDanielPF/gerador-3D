"""Compare decoder and GLB silhouettes without fitting either output."""
import json
import sys
from pathlib import Path

import numpy as np
import trimesh
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.coherent_control import known_cameras
from app.sparse_appearance import native_to_gltf
from app.stage_quality import silhouette_metrics
from app.texturing import SurfaceRenderer
from scripts.experiment_projective_bands import sha


def decoded(path):
    with path.open("rb") as stream:
        n, m = map(int, np.fromfile(stream, "<i4", 2))
        if min(n, m) <= 0 or path.stat().st_size != 8 + 12 * (n + m):
            raise ValueError("Invalid decoder dimensions")
        xyz = np.fromfile(stream, "<f4", n*3).reshape(-1, 3)
        faces = np.fromfile(stream, "<i4", m*3).reshape(-1, 3)
    if not np.isfinite(xyz).all() or faces.min() < 0 or faces.max() >= n:
        raise ValueError("Invalid decoder mesh")
    return trimesh.Trimesh(native_to_gltf(xyz), faces, process=False)


def masks(mesh, cameras):
    renderer = SurfaceRenderer(mesh, clay=True)
    try:
        return {k: renderer.render(matrix, 512)[:, :, 3] > .5
                for k, (_, matrix) in cameras.items()}
    finally:
        renderer.close()


def main():
    folder = ROOT / "data/experiments/trellis-native-cases-v1"
    runs = json.loads((folder / "summary.json").read_text())
    output = ROOT / "docs/images/native-appearance"
    board = Image.new("RGB", (768, 1120), "#161b25")
    draw = ImageDraw.Draw(board)
    results = {}
    for row, (case, run) in enumerate(runs.items()):
        source = ROOT / run["folder"]
        report = source / "report.json"
        if sha(report) != run["report_sha256"]:
            raise ValueError("Report drift")
        hashes = json.loads(report.read_text())["output_sha256"]
        paths = [source / name for name in ("decoded-mesh.bin", "model.glb")]
        if any(sha(p) != hashes[p.name] for p in paths):
            raise ValueError("Mesh drift")
        raw = decoded(paths[0])
        final = trimesh.load(paths[1], force="mesh", process=False)
        cameras = known_cameras(final)
        a, b = masks(raw, cameras), masks(final, cameras)
        metrics = {role: silhouette_metrics(a[role], b[role]) for role in cameras}
        results[case] = dict(inputs={p.name: hashes[p.name] for p in paths},
                             decoded_bounds=raw.bounds.tolist(), final_bounds=final.bounds.tolist(),
                             decoded_faces=len(raw.faces), final_faces=len(final.faces), views=metrics)
        print(case, min(v["iou"] for v in metrics.values()), flush=True)
        for col, role in enumerate(("front", "front_left", "right")):
            pixels = np.full((512, 512, 3), 32, dtype=np.uint8)
            pixels[a[role]] = [255, 105, 60]
            pixels[b[role]] = [65, 190, 255]
            pixels[a[role] & b[role]] = 235
            x, y = col*256, row*280
            board.paste(Image.fromarray(pixels).resize((256, 256)), (x, y+24))
            draw.text((x+5, y+4), f"{case} / {role}   IoU {metrics[role]['iou']:.4f}")
        del raw, final
    board.save(output / "decoder.png")
    (output / "decoder.json").write_text(json.dumps(results, indent=2)+"\n")


if __name__ == "__main__":
    main()
