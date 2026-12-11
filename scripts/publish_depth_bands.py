"""Curate actual depth-band renders and completed experiment reports."""
import json
from pathlib import Path
from PIL import Image
from experiment_projective_bands import sha

ROOT=Path(__file__).resolve().parent.parent


def main():
    destination=ROOT/'docs/images/depth-bands';destination.mkdir(parents=True,exist_ok=True)
    sources={}
    for key,folder,images in [('bands','projective-bands-v1',True),('stress','projective-bands-stress-v1',False),
            ('guard','projective-bands-guard-v1',True),('dense','dense-bands-v1',True)]:
        source=ROOT/'data/experiments'/folder
        manifest=json.loads((source/'manifest.json').read_text(encoding='utf-8'))
        if manifest['status']!='completed' or not manifest['source_unchanged']:raise ValueError('Incomplete experiment.')
        for name,digest in {**manifest['input_sha256'],**manifest['code_sha256']}.items():
            if sha(ROOT/name)!=digest:raise ValueError('Source drift: '+name)
        summary=json.loads((source/'summary.json').read_text(encoding='utf-8'))
        for case in summary if images else []:
            original=source/case/'comparison.jpg';target=destination/f'{case}-{key}.webp'
            with Image.open(original) as im:im.save(target,quality=90)
            sources[str(target.relative_to(ROOT))]=dict(source=str(original.relative_to(ROOT)),source_sha256=sha(original),published_sha256=sha(target))
        (ROOT/'docs/experimentos'/f'depth-bands-{key}-2026-12-11.json').write_text(
            json.dumps(dict(manifest=manifest,results=summary),ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')
    (destination/'sources.json').write_text(json.dumps(sources,indent=2),encoding='utf-8')


if __name__=='__main__':main()
