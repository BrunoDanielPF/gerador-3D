"""Render exported assets and tally independent visual decisions, never auto-pass."""

import json
import subprocess
import shutil
from collections import Counter
from PIL import Image, ImageDraw, ImageFont

if __package__:
    from . import beta_manifest as m
else:
    import beta_manifest as m


def decisions(animated):
    fields = ["orientation_scale", "shape", "paint", "details"]
    if animated:
        fields.append("motion")
    return {role: dict.fromkeys(fields) for role in m.REFERENCE_ROLES}


def first_attempt(row, result, records):
    for record in records:
        if record["id"] == row["id"] and record["source.png"] == row["sheet_sha256"]:
            if record["stage"] != "interrupted" or record["retry"] != "diagnostic_only":
                raise ValueError("Invalid interruption record")
            return dict(id=row["id"], technical=False, stage="interrupted")
    return result


def interruptions():
    return [read(p) for p in (m.ROOT / "docs/experimentos").glob("interrupted-*.json")]


def verdict(row, result, review):
    if result is None:
        return "pending"
    if (
        result.get("id") != row["id"]
        or result.get("technical") is not True
        or result.get("godot") is not True
    ):
        return "failed"
    motion = row["request"]["animated_parts"]
    if motion and result.get("motion") is not True:
        return "failed"
    if (
        not review
        or not review.get("model_sha256")
        or review["model_sha256"] != result.get("model_sha256")
    ):
        return "pending"
    views = review.get("views", {})
    values = [
        views.get(role, {}).get(k)
        for role, fields in decisions(motion).items()
        for k in fields
    ]
    if not all(type(v) is bool for v in values):
        return "pending"
    return "passed" if all(values) else "failed"


def compare(row, job, result):
    key = row["id"]
    out = m.HOME / "review"
    source = out / "source"
    source.mkdir(parents=True, exist_ok=True)
    model = job / "model.glb"
    if m.sha(model) != result["model_sha256"]:
        raise ValueError(key)
    shutil.copyfile(model, source / (key + ".glb"))
    (out / "sources.json").write_text(json.dumps([dict(id=key, unlit=True)]))
    subprocess.run(
        [
            shutil.which("godot_console"),
            "--audio-driver",
            "Dummy",
            "--resolution",
            "48x48",
            "--position",
            "-1000,-1000",
            "--path",
            m.HOME / "godot",
            "--script",
            m.ROOT / "scripts/render_beta.gd",
            "--",
            out,
        ],
        check=True,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    with (
        Image.open(out / "renders" / (key + ".png")) as atlas,
        Image.open(job / "source.png") as ref,
    ):
        board = Image.new("RGB", (1120, 1240), "white")
        draw = ImageDraw.Draw(board)
        for i, role in enumerate(m.REFERENCE_ROLES):
            col, line = i % 4, i // 4
            x, y = col * 768, line * 768
            tile = atlas.crop((x, y, x + 768, y + 768))
            bounds = (
                tile.getchannel("A").point(lambda v: 255 if v > 127 else 0).getbbox()
            )
            if not bounds:
                raise ValueError("No visible mesh")
            tile = tile.crop(bounds)
            tile.thumbnail((246, 246), Image.Resampling.LANCZOS)
            x, y = col * 512, line * 608
            original = ref.crop((x, y, x + 512, y + 512)).resize(
                (280, 280), Image.Resampling.LANCZOS
            )
            for index, label in enumerate(["Entrada", "GLB"]):
                x, y = col * 280, line * 620 + index * 310
                draw.rectangle(
                    (x, y, x + 279, y + 29), fill="#20334b" if index else "#45647a"
                )
                draw.text(
                    (x + 12, y + 15),
                    label + "   /   " + role,
                    anchor="lm",
                    font=ImageFont.load_default(17),
                    fill="white",
                )
                if index:
                    board.paste(
                        tile,
                        (x + 140 - tile.width // 2, y + 170 - tile.height // 2),
                        tile,
                    )
                else:
                    board.paste(original, (x, y + 30))
        board.save(job / "comparison.png")
    path = job / "review.json"
    if not path.exists():
        path.write_text(
            json.dumps(
                dict(
                    model_sha256=result["model_sha256"],
                    views=decisions(row["request"]["animated_parts"]),
                ),
                indent=2,
            )
        )


def read(path):
    return json.loads(path.read_text(encoding="utf8")) if path.exists() else None


def main():
    records = interruptions()
    totals = {group: Counter() for group in m.GROUPS}
    for row in read(m.MANIFEST)["cases"]:
        job = m.HOME / "jobs" / row["id"]
        result = read(job / "result.json")
        if result and result.get("godot") and not (job / "comparison.png").exists():
            compare(row, job, result)
        status = verdict(
            row, first_attempt(row, result, records), read(job / "review.json")
        )
        totals[row["category"]][status] += 1
    print(totals)
    print(sum(totals.values(), Counter()))


if __name__ == "__main__":
    main()
