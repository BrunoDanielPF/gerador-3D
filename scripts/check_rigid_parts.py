"""Reconstruct the fixtures from the cached eight-view detections."""
import json
from study_rigid_parts import CASES, OUT
from app.rigid_parts import prepare


def main():
    for name, path in CASES.items():
        folder = OUT/name
        result = prepare(path,folder)
        (folder/'result.json').write_text(json.dumps(result,indent=2))
        print(name,result['accepted'],result['proposal']['kind'])


if __name__ == '__main__':
    main()
