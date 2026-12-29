"""Audit every rendered alternative including the single-source eye correction."""

import json
from pathlib import Path
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.beta_eye_checks import check
from scripts.beta_eye_sheet import ROOT, HOME, OUT, MODES, read, views, locate, measure
from private_studio.eye_integrity import crop, evaluate


def assess(ref, base, frames, eyes, whole):
    marks = []
    regions = []
    for view, center, wh, x, w in eyes:
        for j, p, size in [(view, center, wh), (0, x, w)]:
            area = np.s_[
                max(0, int(p[1] - 0.76 * size[1])) : int(p[1] + 0.76 * size[1]),
                max(0, int(p[0] - 0.76 * size[0])) : int(p[0] + 0.76 * size[0]),
            ]
            regions.append(measure(ref[j][area], base[j][area], frames[j][area]))
            marks.append(evaluate(crop(ref[j], p, size), crop(frames[j], p, size)))
    old = check(whole, regions)
    return dict(
        marks=marks,
        previous=old,
        passed=old and all(r["passed"] for r in marks),
        regions=regions,
    )


def audit():
    folder = ROOT / "docs/experimentos"
    source = json.loads((folder / "eye-sheet.json").read_text())
    keys = [k for k, v in source.items() if any(v)]
    result = {}
    modes = ["base", *MODES, "single", "bounded"]
    board = Image.new("RGB", (720, 50 + 216 * len(keys)), "white")
    d = ImageDraw.Draw(board)
    d.rectangle((0, 0, 720, 49), fill="#173449")
    for j, title in enumerate(["Referência", "Duas fontes", "Fonte única"]):
        d.text(
            (120 + 240 * j, 24),
            title,
            anchor="mm",
            fill="white",
            font=ImageFont.truetype("arial.ttf", 23),
        )
    protected = board.copy()
    for n, k in enumerate(keys):
        ref = views(read(HOME, k))
        eyes = locate(ref)
        trial = {m: [] for m in modes}
        for i, row in enumerate(source[k]):
            if not row:
                continue
            base = views(read(OUT, f"{k}-{i}-base"))
            for m in modes:
                frames = (
                    base
                    if m == "base"
                    else views(
                        read(
                            OUT / m if m in ("single", "bounded") else OUT,
                            f"{k}-{i}-{m}",
                        )
                    )
                )
                if m in ("single", "bounded"):
                    scores = [
                        measure(a, b, c)
                        for a, b, c in zip(ref, base, frames, strict=True)
                    ]
                elif m == "base":
                    scores = [
                        dict(original=s["original"], anchored=s["original"])
                        for s in row["blend"]["views"]
                    ]
                else:
                    scores = row[m]["views"]
                data = assess(ref, base, frames, eyes, scores)
                if m in ("single", "bounded"):
                    data["views"] = scores
                trial[m].append(data)
                if i == 0 and m in ["base", "blend", "single", "bounded"]:
                    col = 2 if m == "bounded" else ["base", "blend", "single"].index(m)
                    view, c, w, *_ = eyes[1]
                    pic = Image.fromarray(
                        crop((ref if m == "base" else frames)[view], c, w)
                    ).resize((212, 212), Image.Resampling.LANCZOS)
                    for surface in (
                        [board, protected]
                        if col < 2
                        else [protected if m == "bounded" else board]
                    ):
                        surface.paste(pic, (14 + 240 * col, 52 + 216 * n), pic)
        result[k] = trial
        for m in modes:
            rows = trial[m]
            signals = [v for r in rows for v in r["marks"]]
            print(
                k,
                m,
                sum(r["previous"] for r in rows),
                sum(r["passed"] for r in rows),
                sum(r["passed"] for r in signals),
                flush=True,
            )
        trial["eligible"] = [
            m
            for m in modes
            if len(trial[m]) == 3 and all(r["passed"] for r in trial[m])
        ]
    protected.save(OUT / "bounded" / "phone.png")
    board.save(OUT / "single" / "phone.png")
    (folder / "eye-integrity.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    audit()
