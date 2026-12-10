"""Deterministic pixel-art preparation, motion guides and atlas export."""
import json
import math
import zipfile
from collections import deque

import numpy as np
from PIL import Image

MOTIONS = {"idle": "Respirar", "sway": "Balançar", "jump": "Pular", "pulse": "Pulsar"}


def remove_background(image: Image.Image, tolerance: int) -> Image.Image:
    """Remove only border-connected pixels close to the corner background color."""
    image = image.convert("RGBA")
    pixels = np.array(image)
    if pixels[:, :, 3].min() < 255:
        return image  # Respect authored alpha.
    rgb = pixels[:, :, :3].astype(np.int16)
    corners = rgb[[0, 0, -1, -1], [0, -1, 0, -1]]
    background = np.median(corners, axis=0)
    eligible = np.max(np.abs(rgb - background), axis=2) <= tolerance
    h, w = eligible.shape
    visited = np.zeros((h, w), dtype=bool)
    queue = deque()
    for x in range(w):
        for y in (0, h - 1):
            if eligible[y, x] and not visited[y, x]:
                visited[y, x] = True
                queue.append((x, y))
    for y in range(h):
        for x in (0, w - 1):
            if eligible[y, x] and not visited[y, x]:
                visited[y, x] = True
                queue.append((x, y))
    while queue:
        x, y = queue.popleft()
        for nx, ny in ((x-1, y), (x+1, y), (x, y-1), (x, y+1)):
            if 0 <= nx < w and 0 <= ny < h and eligible[ny, nx] and not visited[ny, nx]:
                visited[ny, nx] = True
                queue.append((nx, ny))
    pixels[visited, 3] = 0
    return Image.fromarray(pixels)


def detect_elements(image: Image.Image, tolerance: int) -> list[list[int]]:
    # Analyze a reduced mask; coordinates returned in original image space.
    scale = min(1.0, 384 / max(image.size))
    small = image.resize((max(1, round(image.width*scale)), max(1, round(image.height*scale))))
    mask = np.array(remove_background(small, tolerance))[:, :, 3] > 127
    h, w = mask.shape
    boxes = []
    for y, x in zip(*np.where(mask)):
        if not mask[y, x]:
            continue
        queue = [(int(x), int(y))]
        mask[y, x] = False
        points = []
        while queue:
            px, py = queue.pop()
            points.append((px, py))
            for nx, ny in ((px-1, py), (px+1, py), (px, py-1), (px, py+1)):
                if 0 <= nx < w and 0 <= ny < h and mask[ny, nx]:
                    mask[ny, nx] = False
                    queue.append((nx, ny))
        if len(points) >= max(12, w*h*0.001):
            xs, ys = zip(*points)
            boxes.append([max(0, int(min(xs)/scale)-2), max(0, int(min(ys)/scale)-2),
                          min(image.width, math.ceil((max(xs)+1)/scale)+2),
                          min(image.height, math.ceil((max(ys)+1)/scale)+2)])
    return sorted(boxes, key=lambda b: (b[1], b[0]))[:24]


def prepare(image: Image.Image, size: int, colors: int) -> Image.Image:
    image = image.convert("RGBA")
    bbox = image.getbbox()
    if not bbox:
        raise ValueError("O recorte ficou totalmente transparente. Reduza a tolerância do fundo.")
    image = image.crop(bbox)
    available = max(1, round(size * 0.72))
    ratio = min(available / image.width, available / image.height)
    image = image.resize((max(1, round(image.width*ratio)), max(1, round(image.height*ratio))), Image.Resampling.NEAREST)
    alpha = image.getchannel("A").point(lambda a: 255 if a >= 128 else 0)
    image = image.convert("RGB").quantize(colors=colors, method=Image.Quantize.MEDIANCUT).convert("RGBA")
    image.putalpha(alpha)
    canvas = Image.new("RGBA", (size, size))
    canvas.alpha_composite(image, ((size-image.width)//2, round(size*0.86)-image.height))
    return canvas


def animate(base: Image.Image, motion: str, index: int, count: int) -> Image.Image:
    phase = index/count * 2*math.pi
    size = base.width
    if motion == "idle":
        sy, dx, dy, angle = 1 + math.sin(phase)*0.025, 0, 0, 0
    elif motion == "sway":
        sy, dx, dy, angle = 1, round(math.sin(phase)*size*0.035), 0, math.sin(phase)*5
    elif motion == "jump":
        sy, dx, dy, angle = 1, 0, -round(math.sin(index/(count-1)*math.pi)*size*0.17), 0
    else:
        sy, dx, dy, angle = 1 + math.sin(phase)*0.07, 0, 0, 0
    bbox = base.getbbox()
    sprite = base.crop(bbox)
    sprite = sprite.resize((sprite.width, max(1, round(sprite.height*sy))), Image.Resampling.NEAREST)
    sprite = sprite.rotate(angle, resample=Image.Resampling.NEAREST, expand=True)
    result = Image.new("RGBA", base.size)
    result.alpha_composite(sprite, ((size-sprite.width)//2 + dx, bbox[3]-sprite.height + dy))
    return result


def save_collection(folder, animations: dict, fps: int, settings: dict):
    folder.mkdir(parents=True, exist_ok=True)
    size = next(iter(animations.values()))[0].width
    count = len(next(iter(animations.values())))
    sheet = Image.new("RGBA", (size*count, size*len(animations)))
    meta = {"image": "spritesheet.png", "frameWidth": size, "frameHeight": size,
            "fps": fps, "animations": {}, "settings": settings}
    all_frames = []
    for row, (name, frames) in enumerate(animations.items()):
        meta["animations"][name] = {"row": row, "frames": [], "loop": name != "jump"}
        for col, frame in enumerate(frames):
            sheet.alpha_composite(frame, (col*size, row*size))
            filename = f"{name}/{col:03}.png"
            (folder/name).mkdir(exist_ok=True)
            frame.save(folder/filename)
            meta["animations"][name]["frames"].append({"file": filename, "x": col*size, "y": row*size, "w": size, "h": size, "duration": round(1000/fps)})
            all_frames.append(frame)
    sheet.save(folder/"spritesheet.png")
    (folder/"metadata.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    # GIF is a preview only; PNGs are the lossless RGBA deliverable.
    preview = []
    for frame in all_frames:
        bg = Image.new("RGB", frame.size, "#23283b")
        bg.paste(frame, mask=frame.getchannel("A"))
        preview.append(bg.resize((size*3, size*3), Image.Resampling.NEAREST))
    preview[0].save(folder/"preview.gif", save_all=True, append_images=preview[1:], duration=round(1000/fps), loop=0)
    with zipfile.ZipFile(folder/"collection.zip", "w", zipfile.ZIP_DEFLATED) as archive:
        for path in folder.rglob("*"):
            if path.is_file() and path.suffix != ".zip":
                archive.write(path, path.relative_to(folder).as_posix())
    return meta
