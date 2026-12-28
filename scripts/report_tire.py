"""Side-on closeups of exported wheels, driven by Godot bone samples."""

from check_tire import ROOT, OUT, CASES
from app.texturing import SurfaceRenderer
from PIL import Image, ImageDraw, ImageFont
import numpy as np
import json
import trimesh


def main():
    data = json.loads((ROOT / "docs/experimentos/tire-v1.json").read_text())
    frames = [Image.new("RGB", (600, 748), "#192432") for i in range(32)]
    font = ImageFont.truetype("arialbd.ttf",20)
    small = ImageFont.truetype("arial.ttf",16)
    for row, (key, label, wheel) in enumerate(
        [
            ("cat", "Gato · traseira esquerda", "WheelRearLeft"),
            ("car", "Viatura · dianteira esquerda", "WheelFrontLeft"),
        ]
    ):
        points = json.loads((OUT / key / "poses-0.json").read_text())
        metrics = data[key][0]["wheels"][wheel]
        pivot = np.asarray(points[0]["Bone" + wheel][3])
        radius = metrics["before"]["radius"]
        for col, (path, side, title) in enumerate(
            [(CASES[key], "before", "Antes"), (OUT / key, "after", "Depois")]
        ):
            scene = trimesh.load(path / "motion-0.glb", force="scene", process=False)
            mesh = scene.geometry[scene.graph[wheel][1]].copy()
            mesh.vertices -= pivot
            renderer = SurfaceRenderer(mesh)
            scale = 0.91 / radius
            projection = np.array(
                [
                    [0, 0, -scale, 0],
                    [0, scale, 0, 0],
                    [-0.5 * scale, 0, 0, 0],
                    [0, 0, 0, 1.0],
                ]
            )
            try:
                for i, frame in enumerate(frames):
                    pose = np.array(points[i]["Bone" + wheel])
                    matrix = np.eye(4)
                    matrix[:3, :3] = pose[:3].T
                    matrix[:3, 3] = pose[3] - pivot
                    rgba = renderer.render(projection @ matrix, 560)
                    tile = Image.fromarray(np.uint8(255 * rgba.clip(0, 1))).resize(
                        (280, 280), Image.Resampling.LANCZOS
                    )
                    x = col * 300 + 10
                    y = row * 374
                    frame.paste(tile, (x, y + 72), tile)
                    draw = ImageDraw.Draw(frame)
                    draw.text(
                        (300, y + 20), label, fill="white", anchor="mm", font=font
                    )
                    amount = f"{metrics[side]['runout'] * 1000:.2f}".replace(".", ",")
                    draw.text(
                        (x + 140, y + 53),
                        f"{title}   {amount} mm",
                        anchor="mm",
                        fill="#b4f0de" if col else "#facba8",
                        font=font,
                    )
                    draw.line((x, y + 340, x + 280, y + 340), fill="#87cbe5")
                    draw.text(
                        (300, y + 360),
                        "Variação do raio de apoio em uma volta",
                        fill="#c7d6df",
                        anchor="mm",
                        font=small,
                    )
            finally:
                renderer.close()
    palette = Image.fromarray(np.vstack([np.asarray(f) for f in frames[::8]])).quantize(
        256
    )
    rendered = [f.quantize(palette=palette, dither=Image.Dither.NONE) for f in frames]
    rendered[0].save(
        ROOT / "docs/images/pneus-giro.gif",
        save_all=True,
        append_images=rendered[1:],
        duration=70,
        loop=0,
    )
    rendered[0].save(OUT / "frame.png")


if __name__ == "__main__":
    main()
