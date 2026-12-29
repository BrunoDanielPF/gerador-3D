"""Compare motion on the original and experimental single-material textures."""

from beta_soft_neck import OUT, write, godot, json
from beta_wheel_review import ROOT
from PIL import Image, ImageDraw, ImageFont
import numpy as np

base = OUT / "palette"


def prepare():
    (base / "source").mkdir(parents=True, exist_ok=True)
    items = json.loads((OUT / "sources.json").read_text())
    report = json.loads((OUT / "report.json").read_text())
    for item in items:
        k = item["id"]
        result = report[k]
        strain = write(
            OUT.parent / "palette-line" / k / "model.glb",
            base / "source" / (k + ".glb"),
            result["plan"],
            result["degrees"],
        )
        if strain != result["strain"][0]:
            raise ValueError("Shape changed")
    (base / "sources.json").write_text(json.dumps(items))
    godot(base, "render_beta.gd", [], False)


def compare():
    report = json.loads((OUT / "report.json").read_text())
    keys = [item["id"] for item in json.loads((OUT / "sources.json").read_text())]
    frames = []
    first = {}
    for t in range(24):
        board = Image.new("RGB", (560, 48 + 280 * len(keys)), "#e1eaf0")
        draw = ImageDraw.Draw(board)
        draw.rectangle((0, 0, 560, 48), fill="#15304a")
        for i, label in enumerate(["Pintura original", "Paleta experimental"]):
            draw.text(
                (140 + 280 * i, 24),
                label,
                anchor="mm",
                font=ImageFont.truetype("arial.ttf", 20),
                fill="white",
            )
        for j, k in enumerate(keys):
            pair = []
            for i, path in enumerate([OUT, base]):
                with Image.open(path / "renders" / f"{k}-{t:02d}.png") as im:
                    pair.append(np.asarray(im))
                    tile = im.crop((384, 0, 768, 384)).resize(
                        (278, 278), Image.Resampling.LANCZOS
                    )
                    board.paste(tile, (1 + i * 280, 49 + j * 280), tile)
            if not np.array_equal(pair[0][:, :, 3], pair[1][:, :, 3]):
                raise ValueError("Alpha changed")
            if not t:
                first[k] = pair[0]
            if t in (6, 18) and np.array_equal(first[k], pair[0]):
                raise ValueError("Static")
        frames.append(board)
    frames[6].save(OUT / "phone.png")
    pal = Image.fromarray(np.vstack([np.asarray(f) for f in frames[::6]])).quantize(256)
    seq = [f.quantize(palette=pal, dither=Image.Dither.NONE) for f in frames]
    seq[0].save(
        OUT / "phone.gif", save_all=True, append_images=seq[1:], duration=90, loop=0
    )
    (ROOT / "docs/experimentos/soft-neck.json").write_text(
        json.dumps(
            dict(
                checked=len(report),
                animated={k: report[k] for k in keys},
                matched_alpha_frames=len(keys) * 24 * 8,
            ),
            indent=2,
        )
        + "\n"
    )


if __name__ == "__main__":
    prepare()
    compare()
