"""Inventory tracked media. Approval requires separate evidence for each file."""

from pathlib import Path
import argparse
import hashlib
import json
import subprocess

ROOT = Path(__file__).resolve().parents[1]
MEDIA = set(
    ".jpg .jpeg .png .gif .webp .svg .avif .mp4 .webm .ogg .wav .glb .gltf .obj .fbx .blend .tiff .bmp .mov .mp3".split()
)


def inventory(root):
    paths = (
        subprocess.check_output(["git", "ls-files", "-z"], cwd=root)
        .decode("utf8")
        .split("\0")
    )
    readme = (root / "README.md").read_text(encoding="utf-8-sig")
    rows = []
    for path in sorted(set(paths)):
        if Path(path).suffix.lower() not in MEDIA:
            continue
        file = root / path
        if file.is_symlink() or not file.resolve().is_relative_to(root.resolve()):
            raise ValueError(path)
        rows.append(
            dict(
                path=path,
                sha256=hashlib.sha256(file.read_bytes()).hexdigest(),
                readme=path in readme,
            )
        )
    return rows


def pending(rows, records):
    missing = []
    for row in rows:
        evidence = records.get(row["path"], {})
        if evidence.get("sha256") != row["sha256"] or not all(
            isinstance(evidence.get(k), str) and evidence[k].strip()
            for k in ("source", "terms", "approval")
        ):
            missing.append(row["path"])
    return missing


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--require-reviewed", action="store_true")
    args = parser.parse_args()
    rows = inventory(ROOT)
    folder = ROOT / "docs/experimentos"
    report = folder / "media.json"
    records = json.loads(
        (folder / "media-approvals.json").read_text(encoding="utf-8-sig")
    )
    missing = pending(rows, records)
    print(
        dict(
            files=len(rows),
            unique=len(set(r["sha256"] for r in rows)),
            readme=sum(r["readme"] for r in rows),
            pending=len(missing),
        )
    )
    if args.write:
        report.write_text(
            json.dumps(rows, indent=2, ensure_ascii=False) + "\n", encoding="utf8"
        )
    if not report.exists() or rows != json.loads(report.read_text(encoding="utf8")):
        raise SystemExit(
            "Inventário divergente. Confira os arquivos antes de atualizar com --write."
        )
    if args.require_reviewed and (missing or not rows):
        raise SystemExit("Revisão de mídias incompleta.")


if __name__ == "__main__":
    main()
