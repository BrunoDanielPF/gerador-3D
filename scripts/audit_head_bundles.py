"""Render component-support evidence; never infer semantic approval from coverage."""
import argparse, hashlib, json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import numpy as np
import trimesh
from PIL import Image, ImageDraw, ImageFont
from app.region_bundle import load_bundle_case, component_presence, screen_component_support
from app.region_masks import load_region_masks
from app.texturing import SurfaceRenderer
from app.generation_lock import run_exclusive
from scripts.benchmark_stage_quality import CASES, board, rgba_image


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bundles', type=Path, required=True)
    parser.add_argument('--candidates', type=Path, required=True)
    parser.add_argument('--legacy', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    result = dict(cases={}, sources={}, applied_to_final_model=False,
                  limitation='Component-center support is necessary, not sufficient: it does not prove component identity, shape, facial correctness or texture alignment. Known development cases, not a held-out dataset.')
    font = ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf', 19)
    for case, ident in CASES.items():
        masks, bundle = load_bundle_case(args.bundles, case, ident, ROOT)
        folder = ROOT/'data/models'/ident
        source = args.candidates/case/'report.json'
        candidate = json.loads(source.read_text(encoding='utf-8'))
        if not candidate['source_unchanged'] or candidate['source'] != ident:
            raise ValueError('Candidate sources changed.')
        if candidate['bundle_report_sha256'] != sha(args.bundles/case/'report.json') or candidate['bundle_manifest_sha256'] != sha(args.bundles/'manifest.json'):
            raise ValueError('Candidate used different bundle evidence.')
        for role, digest in candidate.get('conditioning_sha256', {}).items():
            path = args.candidates/case/'conditioning'/f'{role}.png'
            if sha(path) != digest:
                raise ValueError('Conditioning input drift.')
            result['sources'][str(path)] = digest
        baseline = json.loads((ROOT/'data/experiments/stage-quality-v4'/case/'report.json').read_text(encoding='utf-8'))
        for path, digest in baseline['input_sha256'].items():
            if sha(ROOT/path) != digest:
                raise ValueError('Frozen input drift.')
            result['sources'][path] = digest
        baseline_path = ROOT/'data/experiments/stage-quality-v4'/case/'report.json'
        result['sources'][str(baseline_path.relative_to(ROOT))] = sha(baseline_path)
        result['sources'].update({str(source): sha(source), str(args.bundles/case/'report.json'): sha(args.bundles/case/'report.json')})
        refs = {r: Image.open(folder/'references'/f'{r}.png').convert('RGBA') for r in masks}
        old_folder = folder/'diagnostics/regions'
        old = load_region_masks(old_folder) if (old_folder/'regions.json').exists() else {}
        # Square source crops: do not distort the references for display.
        roles = list(masks)
        if roles:
            sheet = Image.new('RGB', (1024, 550*len(roles)), '#151923')
            draw = ImageDraw.Draw(sheet)
            for row, role in enumerate(roles):
                for col, (label, mask) in enumerate([('Mascara anterior', old.get(role)), ('Cabeca + componentes candidata', masks[role])]):
                    rgb = np.array(refs[role].convert('RGB'))
                    if mask is not None:
                        visible = mask > 128
                        rgb[visible] = np.uint8(rgb[visible]*.5 + np.array([30,210,110])*.5)
                    sheet.paste(Image.fromarray(rgb), (col*512,row*550+35))
                    draw.text((col*512+8,row*550+5),role+' | '+label,font=font,fill='white')
            sheet.save(args.output/f'{case}-masks.webp',quality=90)
            # Front is the compact mobile-readable example for every character.
            sheet.crop((0,0,1024,550)).save(args.output/f'{case}-mask-front.webp',quality=92)
        case_report = dict(accepted_roles=roles, candidate=candidate, support={}, visual_approved=False)
        result['cases'][case] = case_report
        if not candidate.get('decision'):
            case_report['reason'] = 'No accepted head reconstruction; non-face control remains absent.'
            sheet = Image.new('RGB',(512,560),'#151923')
            sheet.paste(Image.open(folder/'references/front.png').convert('RGB'),(0,48))
            ImageDraw.Draw(sheet).text((8,10),'Bau: nenhuma regiao facial aceita',font=font,fill='white')
            sheet.save(args.output/f'{case}-negative-control.webp',quality=90)
            continue
        heldout = candidate['heldout_roles']
        images = {}
        display_masks = {r:masks[r].copy() for r in heldout}
        paths = dict(old=args.candidates/case/'old-head.glb', regional=args.candidates/case/'regional-head.glb')
        legacy = args.legacy/case/'regional-head.glb'
        if legacy.exists():
            paths['legacy'] = legacy
        for key, path in paths.items():
            result['sources'][str(path)] = sha(path)
            renderer = SurfaceRenderer(trimesh.load(path,force='mesh',process=False),clay=True)
            images[key] = {}
            records = {}
            try:
                for role in heldout:
                    rgba = renderer.render(np.asarray(baseline['fixed_matrices'][role]),512)
                    records[role] = component_presence(rgba[:,:,3]>.5,bundle['views'][role]['component_segmentation'])
                    images[key][role] = rgba_image(rgba)
                    display_masks[role][rgba[:,:,3]>.5] = 255
            finally:
                renderer.close()
            total = sum(v['total'] for v in records.values())
            covered = sum(v['covered'] for v in records.values())
            case_report['support'][key] = dict(views=records,total=total,covered=covered,coverage=covered/total if total else None)
        support = case_report['support']['regional']
        case_report['necessary_support_passed'] = screen_component_support(list(support['views'].values()))['accepted']
        case_report['automatic_candidate_passed'] = bool(candidate['decision']['accepted'] and case_report['necessary_support_passed'])
        columns = [('reference','Referencia (entrada)'),('old','Controle mestre cinza')]
        if 'legacy' in images:
            columns.append(('legacy','Regional anterior: face'))
        columns.append(('regional','Regional: componentes'))
        # One square crop per row includes the union of reference and all renders.
        board(args.output/f'{case}-3d.jpg',columns,heldout,images,refs,display_masks)
        Image.open(args.output/f'{case}-3d.jpg').save(args.output/f'{case}-3d.webp',quality=92)
        print(case, {k: (v['covered'],v['total']) for k,v in case_report['support'].items()}, flush=True)
    result['code_sha256'] = {f:sha(ROOT/f) for f in ('app/region_bundle.py','scripts/experiment_head_bundles.py','scripts/experiment_regional_head.py','scripts/audit_head_bundles.py')}
    (args.output/'report.json').write_text(json.dumps(result,indent=2,allow_nan=False),encoding='utf-8')


if __name__ == '__main__':
    run_exclusive(main)
