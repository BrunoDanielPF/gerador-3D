"""Local-only closeups of actual Godot playback. Crops do not affect evaluation."""

from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

BASE = Path(__file__).resolve().parents[1] / "data/experiments"


def boards(kind):
    head = kind == "head"
    output = BASE / ("trailing" if head else "axles")
    labels = ["Original", "Preenchimento"] if head else ["Antes", "Eixos ajustados"]
    frames = []
    for t in range(24):
        board = Image.new("RGB", (640, 680), "#eef3f6")
        draw = ImageDraw.Draw(board)
        draw.rectangle((0, 0, 640, 40), fill="#15304a")
        for j, label in enumerate(labels):
            draw.text(
                (160 + 320 * j, 20),
                label,
                font=ImageFont.load_default(20),
                fill="white",
                anchor="mm",
            )
            for i in range(2):
                if head:
                    folder = (
                        output / "animatedwomen__Female_Dress" / ("paint" if j else "")
                    )
                    path = folder / "detail/renders" / f"head-{t:02d}.png"
                    x = 384 * (i + 1)
                    box = (x, 0, x + 384, 384)
                else:
                    folder = output / ["publictransport__Ambulance", "cars__Taxi"][i]
                    path = (
                        folder / "renders" / (["original", "new"][j] + f"-{t:02d}.png")
                    )
                    x, y = [(176, 270), (177, 236)][i]
                    box = (384 + x - 52, y - 52, 384 + x + 52, y + 52)
                with Image.open(path) as img:
                    pic = img.crop(box).resize((318, 318), Image.Resampling.LANCZOS)
                board.paste(pic, (320 * j + 1, 41 + 320 * i), pic)
        frames.append(board)
    pal = Image.fromarray(np.vstack([np.asarray(f) for f in frames[::6]])).quantize(256)
    final = [f.quantize(palette=pal, dither=Image.Dither.NONE) for f in frames]
    final[0].save(
        output / "celular.gif",
        save_all=True,
        append_images=final[1:],
        duration=100,
        loop=0,
    )
    frames[6].save(output / "celular.png")
    with Image.open(output / "celular.gif") as gif:
        if gif.n_frames != 24:
            raise ValueError("Missing frames")


if __name__ == "__main__":
    boards("head")
    boards("axles")
