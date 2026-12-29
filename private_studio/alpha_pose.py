"""Bounded orthographic registration from alpha silhouettes only."""

import cv2
import numpy as np


def shift(mask, target, limit=12):
    """Integer displacement of the render, preferring the smallest motion on ties."""
    if mask.shape != target.shape or mask.ndim != 2 or limit < 0:
        raise ValueError("Invalid mask pair")
    if not mask.any() or not target.any():
        return np.zeros(2, dtype=int)
    overlaps = np.rint(
        cv2.matchTemplate(
            np.pad(target.astype("f"), limit), mask.astype("f"), cv2.TM_CCORR
        )
    )
    y, x = np.nonzero(overlaps == overlaps.max())
    offsets = np.column_stack((x, y)) - limit
    return offsets[np.argmin(np.sum(offsets**2, axis=1))]


def adjust(matrix, center, degrees):
    result = matrix.copy()
    angle = np.deg2rad(degrees)
    c, s = np.cos(angle), np.sin(angle)
    result[1:3, :3] = np.array([[c, s], [-s, c]]) @ matrix[1:3, :3]
    result[:3, 3] += (matrix[:3, :3] - result[:3, :3]) @ center
    return result


def iou(mask, target):
    return float((mask & target).sum() / max(1, (mask | target).sum()))


def calibrate(mesh, cameras):
    """Select per-view pose only when both fit and frame margins are safe."""
    from app.texturing import SurfaceRenderer

    center = mesh.bounds.mean(0)
    renderer = SurfaceRenderer(mesh)
    selected = {}
    stats = {}
    try:
        for role, (matrix, ref) in cameras.items():
            if ref.shape != (512, 512, 4):
                raise ValueError("Expected 512px RGBA reference")
            target = ref[:, :, 3] > 127
            best = -1
            for angle in (0, -4, 4, -8):
                trial = adjust(matrix, center, angle)
                mask = renderer.render(trial, 512, positions=True)[:, :, 3] > 0.5
                if not angle:
                    original = best = iou(mask, target)
                    choice = matrix
                    param = [0, 0, 0]
                dx, dy = shift(mask, target)
                if not angle and not dx and not dy:
                    continue
                moved = np.roll(mask, (dy, dx), axis=(0, 1))
                if moved[[0, -1]].any() or moved[:, [0, -1]].any():
                    continue
                quality = iou(moved, target)
                if quality > best + 0.0005:
                    best = quality
                    choice = trial.copy()
                    choice[:2, 3] += np.array([dx, -dy]) / 256
                    param = [angle, int(dx), int(dy)]
            if best > original:
                actual = iou(
                    renderer.render(choice, 512, positions=True)[:, :, 3] > 0.5, target
                )
                if actual <= original + 0.0005:
                    choice = matrix
                    param = [0, 0, 0]
                    best = original
                else:
                    best = actual
            selected[role] = (choice, ref)
            stats[role] = dict(
                before=round(original, 6), after=round(best, 6), pose=param
            )
    finally:
        renderer.close()
    return selected, stats


def overlay(ref, rendered):
    # Distinguish the two disagreement directions even without color labels.
    target = ref[:, :, 3] > 127
    mask = rendered[:, :, 3] > 0.5
    pixels = np.full((*target.shape, 3), [243, 247, 251], dtype="uint8")
    pixels[mask & target] = [41, 58, 82]
    pixels[~mask & target] = [0, 167, 157]
    pixels[mask & ~target] = [235, 113, 36]
    return pixels


def review(folder, output):
    from app.asset_attributes import load_paint_mesh
    from app.texturing import SurfaceRenderer
    from .silhouette import align
    from PIL import Image, ImageFont, ImageDraw

    mesh = load_paint_mesh(folder / "model.glb")
    original = align(mesh, folder, 512)
    fitted, stats = calibrate(mesh, original)
    sheet = Image.new("RGB", (744, 1996), "#ffffff")
    draw = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype("arial.ttf", 24)
    except OSError:
        font = ImageFont.load_default(22)
    draw.rectangle((0, 0, 744, 67), fill="#183447")
    for i, label in enumerate(["Original", "Reenquadrado"]):
        draw.text((315 + 288 * i, 33), label, anchor="mm", font=font, fill="white")
    for i, (label, color) in enumerate(
        [
            ("Em comum", "#293a52"),
            ("Só referência", "#00a79d"),
            ("Só modelo", "#eb7124"),
        ]
    ):
        x = 30 + i * 240
        draw.rectangle((x, 89, x + 24, 113), fill=color)
        draw.text((x + 34, 100), label, anchor="lm", font=font, fill="#183447")
    labels = {
        "front": "Frente",
        "front_left": "Frente ¾ E",
        "left": "Lateral E",
        "back_left": "Traseira ¾ E",
        "back": "Traseira",
        "back_right": "Traseira ¾ D",
        "right": "Lateral D",
        "front_right": "Frente ¾ D",
    }
    renderer = SurfaceRenderer(mesh)
    try:
        for i, (role, label) in enumerate(labels.items()):
            top = 132 + i * 232
            draw.text((15, top + 94), label, font=font, anchor="lm", fill="#183447")
            for j, (cameras, key) in enumerate(
                [(original, "before"), (fitted, "after")]
            ):
                matrix, ref = cameras[role]
                frame = renderer.render(matrix, 512, positions=True)
                pic = Image.fromarray(overlay(ref, frame)).resize(
                    (188, 188), Image.Resampling.LANCZOS
                )
                x = 315 + 288 * j
                sheet.paste(pic, (x - 94, top))
                draw.text(
                    (x, top + 208),
                    f"{stats[role][key]:.1%}".replace(".", ","),
                    anchor="mm",
                    font=font,
                    fill="#183447",
                )
    finally:
        renderer.close()
    temp = output.with_suffix(".tmp")
    sheet.save(temp, format="PNG")
    temp.replace(output)
    return stats
