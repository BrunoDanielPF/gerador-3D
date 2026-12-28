"""Test head-only motion on previously rejected T poses, outside frozen jobs."""

import json
from pathlib import Path
import sys
import shutil


sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from private_studio.neck import detect
from app.semantic_generation import deliver


def test_case(folder, output):
    plan = detect(folder)
    if plan is None:
        return dict(accepted=False, reason="No T pose")
    meta = json.loads((folder / "metadata.json").read_text(encoding="utf8"))
    output.mkdir(parents=True, exist_ok=True)
    for level in meta["lods"]:
        shutil.copyfile(folder / level["file"], output / level["file"])
    result = deliver(output, meta, plan)
    (output / "neck.json").write_text(json.dumps(result, indent=2))
    return result


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1] / "data/experiments"
    for folder in (root / "beta-v1/jobs").iterdir():
        if not (folder / "result.json").is_file():
            continue
        result = test_case(folder, root / "neck-trial" / folder.name)
        print(folder.name, result["accepted"], result.get("reason"), flush=True)
