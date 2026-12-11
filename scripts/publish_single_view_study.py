"""Publish existing real renders and auditable reports; never run inference."""
import hashlib
import json
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    destination = ROOT / 'docs/images/single-view-study'
    destination.mkdir(parents=True, exist_ok=True)
    records = {}
    for study, folder in [('engines', 'single-view-engines-v3'), ('depth', 'projective-depth-v1')]:
        source = ROOT / 'data/experiments' / folder
        manifest = json.loads((source / 'manifest.json').read_text(encoding='utf-8'))
        if manifest['status'] != 'completed' or not manifest['source_unchanged']:
            raise ValueError('Incomplete or changed controls')
        for name, expected in {**manifest['input_sha256'], **manifest['code_sha256']}.items():
            if digest(ROOT / name) != expected:
                raise ValueError('Source drift: ' + name)
        summary = json.loads((source / 'summary.json').read_text(encoding='utf-8'))
        for case in summary:
            original = source / case / 'comparison.jpg'
            target = destination / f'{case}-{study}.webp'
            with Image.open(original) as image:
                image.save(target, quality=90)
            records[str(target.relative_to(ROOT))] = dict(source=str(original.relative_to(ROOT)), source_sha256=digest(original), published_sha256=digest(target))
        report = ROOT / 'docs/experimentos' / f'single-view-{study}-2026-12-11.json'
        report.parent.mkdir(parents=True, exist_ok=True)
        report.write_text(json.dumps(dict(manifest=manifest, results=summary), indent=2, ensure_ascii=False, allow_nan=False), encoding='utf-8')
    (destination / 'sources.json').write_text(json.dumps(records, indent=2), encoding='utf-8')


if __name__ == '__main__':
    main()
