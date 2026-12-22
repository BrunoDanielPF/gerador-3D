"""Optional postprocess for a single textured Y-up GLB."""
import argparse
import json
from pathlib import Path
from app.rigid_parts import detect, prepare


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source',type=Path)
    parser.add_argument('output',type=Path)
    args = parser.parse_args()
    if not args.source.is_file() or args.source.suffix.lower()!='.glb':
        parser.error('Expected a GLB file')
    args.output.mkdir(parents=True, exist_ok=False)
    detect([(args.source,args.output)])
    try:
        report = prepare(args.source,args.output)
    except ValueError as exc:
        report = dict(accepted=False,reason=str(exc))
    (args.output/'result.json').write_text(json.dumps(report,indent=2),encoding='utf8')
    if not report['accepted']:
        print('Revisão necessária. Consulte result.json.')
        return 2
    print(args.output/'parts.glb')
    return 0


if __name__=='__main__':
    raise SystemExit(main())
