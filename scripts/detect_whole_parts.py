"""Local open vocabulary detection, then instance masks on the aligned controls."""

from study_volumes_v2 import run as prior, keys
from app.parts import PART_MODEL, PART_REVISION
from app.region_masks import MASK_MODEL, MASK_REVISION
from app.coherent_control import ANGLES
import numpy as np
from PIL import Image
import json
import sys

run = prior.parent / "whole-parts-v1"
prompts = (
    "wheel. tire. headlight. antenna. radio knob. handlebar. backpack. lock.",
    "head. ear. eye. nose. hat. boot. hand. arm. wing. foot. scarf. fishing rod.",
)


def images(k):
    with np.load(prior / k / "frames.npz") as a:
        for role in ANGLES:
            ref = a["ref_" + role]
            rgb = ref[:, :, :3].copy()
            rgb[ref[:, :, 3] < 128] = 255
            yield role, Image.fromarray(rgb), ref[:, :, 3] > 127


def detect(cases, supplement=False):
    import torch
    from transformers import AutoProcessor, AutoModelForZeroShotObjectDetection

    proc = AutoProcessor.from_pretrained(
        PART_MODEL, revision=PART_REVISION, local_files_only=True
    )
    model = (
        AutoModelForZeroShotObjectDetection.from_pretrained(
            PART_MODEL,
            revision=PART_REVISION,
            local_files_only=True,
            use_safetensors=True,
        )
        .cuda()
        .eval()
    )
    for k in cases:
        dest = run / k
        dest.mkdir(exist_ok=True, parents=True)
        records = json.loads((dest / "boxes.json").read_text()) if supplement else {}
        for r, image, mask in images(k):
            found = records.get(r, [])
            for prompt in (
                ("a car wheel. a bicycle wheel. a tire. animal ear.",)
                if supplement
                else prompts
            ):
                x = proc(images=image, text=prompt, return_tensors="pt").to("cuda")
                with torch.inference_mode():
                    pred = model(**x)
                out = proc.post_process_grounded_object_detection(
                    pred,
                    x.input_ids,
                    threshold=0.26,
                    text_threshold=0.20,
                    target_sizes=[image.size],
                )[0]
                for label, score, box in zip(
                    out["text_labels"], out["scores"], out["boxes"]
                ):
                    a, b, c, d = box.clamp(0, 639).tolist()
                    if min(c - a, d - b) < 7 or (c - a) * (d - b) > mask.sum() * 0.8:
                        continue
                    if "wheel" in label or "tire" in label:
                        label = "wheel"
                    if "ear" in label:
                        label = "ear"
                    if supplement and label not in ("ear", "wheel"):
                        continue
                    if label and any(label in p for p in prompts):
                        found.append([label, float(score), [a, b, c, d]])
            records[r] = sorted(found, key=lambda x: -x[1])[:16]
        (dest / "boxes.json").write_text(json.dumps(records))
        print(k, "boxes", sum(map(len, records.values())), flush=True)


def segment(cases):
    import torch
    from transformers import SamProcessor, SamModel

    proc = SamProcessor.from_pretrained(
        MASK_MODEL, revision=MASK_REVISION, local_files_only=True
    )
    model = (
        SamModel.from_pretrained(
            MASK_MODEL, revision=MASK_REVISION, local_files_only=True
        )
        .cuda()
        .eval()
    )
    for k in cases:
        dest = run / k
        records = json.loads((dest / "boxes.json").read_text())
        masks = {}
        for r, image, fg in images(k):
            if not records[r]:
                continue
            x = proc(
                images=image,
                input_boxes=[[rec[2] for rec in records[r]]],
                return_tensors="pt",
            ).to("cuda")
            with torch.inference_mode():
                pred = model(**x, multimask_output=True)
            out = proc.image_processor.post_process_masks(
                pred.pred_masks.cpu(),
                x["original_sizes"].cpu(),
                x["reshaped_input_sizes"].cpu(),
            )[0].numpy()
            for i, (regions, scores) in enumerate(
                zip(out, pred.iou_scores[0].cpu().numpy())
            ):
                j = int(scores.argmax())
                m = regions[j] & fg
                if scores[j] > 0.73 and 60 < m.sum() < 0.65 * fg.sum():
                    masks[r + "_" + str(i)] = m
        np.savez_compressed(dest / "masks.npz", **masks)
        print(k, "masks", len(masks), flush=True)


if __name__ == "__main__":
    cases = sys.argv[1:] or keys
    detect(cases)
    detect(cases, True)
    segment(cases)
