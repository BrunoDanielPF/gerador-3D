"""Run the private review on isolated model copies and reimport its actual downloads."""

from pathlib import Path
import sys
import json
import shutil
import tempfile
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_surface_consensus import OUT, ROOT, CASES, godot
from scripts.beta_arc_compare import evaluate, ANGLES
from private_studio.arc_cleanup import review
from private_studio.drawn_eyes import detect, references


def run():
    stage = OUT / "panel"
    src = stage / "source"
    src.mkdir(parents=True, exist_ok=True)
    report = {}
    items = []
    for k, name in CASES.items():
        folder = ROOT / "data/models" / name
        with tempfile.TemporaryDirectory(dir=stage) as tmp:
            f = Path(tmp)
            shutil.copyfile(folder / "model.glb", f / "model.glb")
            shutil.copytree(folder / "references", f / "references")
            group = detect(references(f))
            info = review(f, group, f / "panel.png")
            proposed = (f / "forehead-alternative.glb").exists()
            row = report[k] = dict(eyes=bool(info), forehead=proposed)
            print(k, row, flush=True)
            if not proposed:
                continue
            for mode in ["eye", "forehead"]:
                key = k + "-" + mode
                shutil.copyfile(f / (mode + "-alternative.glb"), src / (key + ".glb"))
                items.append(dict(id=key, unlit=True))
    (stage / "sources.json").write_text(json.dumps(items))
    if items:
        godot(stage, "render_beta.gd", [], False)
    for k, row in report.items():
        if not row["forehead"]:
            continue
        folder = ROOT / "data/models" / CASES[k]
        group = detect(references(folder))
        frames = [
            np.asarray(Image.open(stage / f"renders/{k}-{mode}.png").convert("RGBA"))
            for mode in ["eye", "forehead"]
        ]
        sheet = Image.new("RGB", (900, 740), "#eff2f5")
        draw = ImageDraw.Draw(sheet)
        for col, label in enumerate(
            ["Referência", "Olhos reposicionados", "Testa ajustada"]
        ):
            draw.text(
                (150 + 300 * col, 23),
                label,
                font=ImageFont.truetype("arial.ttf", 21),
                anchor="mm",
                fill="#15364f",
            )
        for j, role in enumerate(ANGLES):
            x, y = j % 4 * 768, j // 4 * 768
            pics = [frame[y : y + 768, x : x + 768] for frame in frames]
            with Image.open(folder / "references" / (role + ".png")) as file:
                ref, scale, offset, scores = evaluate(
                    np.array(file.convert("RGBA")), pics
                )
            row[role] = dict(zip(["eye", "forehead"], scores))
            if j not in (0, 1, 7):
                continue
            u, v = np.rint(
                np.mean([f["center"] for f in group[role]], axis=0) * scale + offset
            ).astype(int)
            for idx, pic in enumerate([ref, *pics]):
                tile = (
                    Image.fromarray(pic)
                    .crop((u - 120, v - 90, u + 120, v + 90))
                    .resize((298, 224))
                )
                sheet.paste(tile, (idx * 300, 50 + [0, 1, 7].index(j) * 230), tile)
        sheet.save(stage / (k + ".png"))
    (ROOT / "docs/experimentos/forehead-panel.json").write_text(
        json.dumps(report, indent=2) + "\n"
    )


if __name__ == "__main__":
    run()
