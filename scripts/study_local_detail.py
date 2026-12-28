"""Offline mask and shape benchmark with frozen camera poses."""

from study_part_finish import run as previous, source, cases, joined, mesh, output
from report_projection import ROOT
from app.region_masks import MASK_MODEL, MASK_REVISION
from app.coherent_control import known_cameras
from app.regional_projection import grid
from app.part_geometry import SurfaceRenderer
from app.local_detail import dark_core
import cv2
import json
import os
import numpy as np
import trimesh
from PIL import Image

run = previous.parent / "local-detail-v1"
docs = ROOT / "docs/images/local-detail"
novel = ("rabbit", "bear")


def character(key, target):
    def oval(center, radii, color):
        o = trimesh.creation.icosphere(subdivisions=3)
        o.vertices = o.vertices * radii + center
        o.visual.vertex_colors = [*color, 255]
        return o

    bunny = key == "rabbit"
    fur = (204, 176, 145) if bunny else (122, 76, 51)
    parts = {
        "body": oval([0, -0.47, 0], [0.43, 0.49, 0.32], (78, 142, 156)),
        "head": oval([0, 0.21, 0], [0.55, 0.47, 0.44], fur),
    }
    for s in (-1, 1):
        r = 0.16 if bunny else 0.205
        h = (0.42 if bunny else 0.205) * (1 if target else 0.76)
        parts["ear" + str(s)] = oval(
            [s * (0.24 if bunny else 0.42), 0.58 + (h * 0.47 if bunny else 0), -0.04],
            [r, h, 0.115],
            (176, 113, 103),
        )
        parts["eye" + str(s)] = oval(
            [s * 0.185, 0.28, 0.415], [0.044, 0.06, 0.033], (28, 18, 20)
        )
    parts["muzzle"] = oval(
        [0, 0.115, 0.424], [0.177, 0.12, 0.16 if target else 0.095], (248, 223, 174)
    )
    parts["nose"] = oval(
        [0, 0.15, 0.57 if target else 0.51], [0.055, 0.036, 0.04], (55, 34, 32)
    )
    return parts


def render(obj, cams, size):
    rr = SurfaceRenderer(obj)
    try:
        return {r: rr.render(m, size) for r, (_, m) in cams.items()}
    finally:
        rr.close()


def labelmesh(parts):
    items = []
    for i, obj in enumerate(parts.values(), 1):
        v = trimesh.Trimesh(obj.vertices, obj.faces, process=False)
        v.visual.vertex_colors = [22 * i, 0, 0, 255]
        items.append(v)
    return trimesh.util.concatenate(items)


def load(key):
    if key in novel:
        parts = character(key, False)
        obj = trimesh.util.concatenate(list(parts.values()))
        return obj, parts, known_cameras(obj)
    if key == "chest":
        obj = mesh(output / key)
        return obj, {"Body": obj}, known_cameras(obj)
    parts = trimesh.load(
        previous / (key + "0") / "motion.glb", force="scene", process=False
    ).geometry
    return joined(parts), parts, known_cameras(mesh(output / key))


def references(key, cams, frames, size):
    if key in novel:
        return {
            r: np.uint8(a.clip(0, 1) * 255)
            for r, a in render(
                trimesh.util.concatenate(list(character(key, True).values())),
                cams,
                size,
            ).items()
        }
    refs = {}
    for r, f in frames.items():
        c, w = grid(f[:, :, 3] > 0.5)
        with Image.open(source(key) / "references" / (r + ".png")) as im:
            src = np.array(im.convert("RGBA"))
        p, s = grid(src[:, :, 3] > 127)
        refs[r] = cv2.warpAffine(
            src, np.column_stack((np.eye(2) * w / s, c - p * w / s)), (size, size)
        )
    return refs


def segment():
    os.environ["HF_HUB_OFFLINE"] = "1"
    import torch
    from transformers import SamProcessor, SamModel

    proc = SamProcessor.from_pretrained(
        MASK_MODEL, revision=MASK_REVISION, local_files_only=True
    )
    model = (
        SamModel.from_pretrained(
            MASK_MODEL,
            revision=MASK_REVISION,
            use_safetensors=True,
            local_files_only=True,
        )
        .eval()
        .cuda()
    )
    for key in (*cases, *novel):
        dest = run / key
        dest.mkdir(parents=True, exist_ok=True)
        obj, parts, cams = load(key)
        frames = render(labelmesh(parts), cams, 512)
        refs = references(key, cams, frames, 512)
        records = []
        for role, frame in frames.items():
            ref = refs[role]
            owners = np.rint(frame[:, :, 0] * 255 / 22).astype("uint8")
            if key not in novel and key != "chest":
                owners = np.array(Image.open(previous / (key + "0") / (role + ".png")))
            result = owners.copy()
            boxes = []
            indices = []
            for i, name in enumerate(parts, 1):
                if name.lower() in ("body", "head") or name.startswith("eye"):
                    continue
                y, x = np.where(owners == i)
                if len(y) < 50:
                    continue
                boxes.append(
                    [
                        int(x.min() - 4),
                        int(y.min() - 4),
                        int(x.max() + 4),
                        int(y.max() + 4),
                    ]
                )
                indices.append(i)
            if boxes:
                rgb = ref[:, :, :3].copy()
                rgb[ref[:, :, 3] < 128] = 255
                inp = proc(
                    images=Image.fromarray(rgb),
                    input_boxes=[boxes],
                    return_tensors="pt",
                ).to("cuda")
                with torch.inference_mode():
                    pred = model(**inp, multimask_output=True)
                out = proc.image_processor.post_process_masks(
                    pred.pred_masks.cpu(),
                    inp["original_sizes"].cpu(),
                    inp["reshaped_input_sizes"].cpu(),
                )[0].numpy()
                for i, masks, scores in zip(
                    indices, out, pred.iou_scores[0].cpu().numpy()
                ):
                    old = owners == i
                    j = int(scores.argmax())
                    mask = masks[j] & (ref[:, :, 3] > 160)
                    overlap = (mask & old).sum() / (mask | old).sum()
                    accepted = bool(scores[j] > 0.76 and overlap > 0.48)
                    if accepted:
                        parent = next(
                            idx
                            for idx, n in enumerate(parts, 1)
                            if n.lower() == ("head" if key in novel else "body")
                        )
                        result[old & ~mask] = parent
                        result[mask & ((owners == parent) | old | (owners == 0))] = i
                    records.append(
                        [
                            role,
                            list(parts)[i - 1],
                            float(scores[j]),
                            float(overlap),
                            accepted,
                        ]
                    )
            if role == "front" and "muzzle" in parts:
                i = list(parts).index("muzzle") + 1
                parent = next(
                    j for j, n in enumerate(parts, 1) if n.lower() in ("head", "body")
                )
                original = result == i
                result[original & ~dark_core(original, ref)] = parent
            Image.fromarray(result).save(dest / (role + ".png"))
            Image.fromarray(owners).save(dest / (role + "-base.png"))
        (dest / "sam.json").write_text(json.dumps(records))
        print(key, len(records), sum(r[-1] for r in records), flush=True)


if __name__ == "__main__":
    segment()
