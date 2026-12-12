"""Publish real known-source comparisons, atlas experiment and Godot evidence."""
import argparse,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np,trimesh
from PIL import Image,ImageDraw,ImageFont
from app.texturing import SurfaceRenderer
from app.generation_lock import run_exclusive
from scripts.benchmark_stage_quality import board,rgba_image,ROLES
from scripts.experiment_projective_bands import sha,save


def validate(folder):
    manifest=json.loads((folder/'manifest.json').read_text(encoding='utf-8'))
    if manifest['status']!='completed' or not manifest['source_unchanged']:raise ValueError('Completed controls required.')
    for name,digest in {**manifest['input_sha256'],**manifest['code_sha256']}.items():
        if sha(ROOT/name)!=digest:raise ValueError('Source drift: '+name)
    return manifest,json.loads((folder/'summary.json').read_text(encoding='utf-8'))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('coherent','paint','reserved','godot','canonical','identity','package'):parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args();destination=ROOT/'docs/images/coherent-study';destination.mkdir(parents=True,exist_ok=True)
    sources={}
    def publish(original,name):
        target=destination/name
        with Image.open(original) as image:image.save(target,quality=92)
        sources[str(target.relative_to(ROOT))]=dict(source=str(original.resolve().relative_to(ROOT)),source_sha256=sha(original),published_sha256=sha(target))
    canonical_manifest,canonical=validate(args.canonical)
    for case in canonical:
        publish(args.canonical/case/'comparison.jpg',f'{case}-canonical.webp')
    save(ROOT/'docs/experimentos/coherent-study-canonical-2026-12-11.json',dict(manifest=canonical_manifest,results=canonical))
    identity_manifest,identity=validate(args.identity)
    for case in identity:
        publish(args.identity/case/'comparison.jpg',f'{case}-identity-paint.webp')
    save(ROOT/'docs/experimentos/coherent-study-identity-paint-2026-12-11.json',dict(manifest=identity_manifest,results=identity))
    for key,folder in [('geometry',args.coherent),('paint',args.paint)]:
        manifest,summary=validate(folder)
        for case,report in summary.items():
            out=folder/case
            if key=='geometry':
                source=trimesh.load(out/'source.glb',force='mesh',process=False)
                if sha(out/'source.glb')!=report['source_asset_sha256']:raise ValueError('Known target drift.')
                refs={r:Image.open(out/'references'/f'{r}.png').convert('RGBA') for r in ROLES}
                for role,digest in report['reference_sha256'].items():
                    if sha(out/'references'/f'{role}.png')!=digest:raise ValueError('Synthetic reference drift.')
                images={}
                for variant,mesh in [('source_gray',source),*[(k,trimesh.load(out/f'{k}-aligned.glb',force='mesh',process=False)) for k in report['variants']]]:
                    renderer=SurfaceRenderer(mesh,clay=True);images[variant]={}
                    try:
                        for role in ('front','front_left','back_right'):
                            images[variant][role]=rgba_image(renderer.render(np.asarray(report['cameras'][role]['matrix']),512))
                    finally:renderer.close()
                path=out/'geometry-comparison.jpg'
                board(path,[('reference','Origem: cor'),('source_gray','Origem: geometria'),('native','Gerado: recorte'),('preserve_canvas','Gerado: tela fixa')],('front','front_left','back_right'),images,refs)
                publish(path,f'{case}-geometry.webp')
                if case=='fisher':
                    sheet=Image.new('RGB',(1000,560),'#151923');draw=ImageDraw.Draw(sheet);font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',17)
                    for i,role in enumerate(ROLES):
                        tile=Image.new('RGB',(512,512),'#eee9df');tile.paste(refs[role],mask=refs[role].getchannel('A'))
                        sheet.paste(tile.resize((240,240)),(5+i%4*250,5+i//4*280));draw.text((5+i%4*250,247+i//4*280),role,font=font,fill='white')
                    path=out/'reference-sheet.jpg';sheet.save(path,quality=94);publish(path,'fisher-reference-sheet.webp')
            else:publish(out/'comparison.jpg',f'{case}-paint.webp')
        save(ROOT/'docs/experimentos'/f'coherent-study-{key}-2026-12-11.json',dict(manifest=manifest,results=summary))
    robot=json.loads((args.reserved/'report.json').read_text(encoding='utf-8'));protocol=json.loads((args.reserved/'protocol.json').read_text(encoding='utf-8'))
    if robot['status']!='completed' or not robot['source_unchanged'] or sha(args.reserved/'protocol.json')!=robot['protocol_sha256']:raise ValueError('Reserved evidence drift.')
    for path,digest in protocol['code_sha256'].items():
        if sha(ROOT/path)!=digest:raise ValueError('Frozen reserved code drift.')
    publish(args.reserved/'comparison.jpg','reserved-robot.webp')
    save(ROOT/'docs/experimentos/coherent-study-reserved-2026-12-11.json',dict(protocol=protocol,results=robot))
    godot=json.loads((args.godot/'report.json').read_text(encoding='utf-8'))
    if not godot['source_unchanged']:raise ValueError('Godot input drift.')
    for path,digest in {**godot['input_sha256'],**godot['code_sha256']}.items():
        if sha(ROOT/path)!=digest:raise ValueError('Godot source drift: '+path)
    attempts=[]
    for name in ('godot-coherent-study-v1','godot-coherent-study-v2'):
        path=args.godot.parent/name/'report.json'
        if path.exists():
            previous=json.loads(path.read_text(encoding='utf-8'))
            attempts.append(dict(source=str(path),sha256=sha(path),passed=previous['passed'],
                passed_assets=sum(row['passed'] for row in previous['verification']['assets']),asset_count=previous['asset_count']))
    godot['preceding_attempts']=attempts
    save(ROOT/'docs/experimentos/coherent-study-godot-2026-12-11.json',godot)
    package=json.loads((args.package/'report.json').read_text(encoding='utf-8'))
    if not package['passed']:raise ValueError('Production package check did not pass.')
    for path,digest in package['code_sha256'].items():
        if sha(ROOT/path)!=digest:raise ValueError('Production package code drift: '+path)
    if sha(ROOT/package['source'])!=package['source_sha256'] or sha(args.package/'export/godot-asset.zip')!=package['package_sha256']:raise ValueError('Production package artifact drift.')
    save(ROOT/'docs/experimentos/coherent-study-package-2026-12-11.json',package)
    save(destination/'sources.json',sources)


if __name__=='__main__':run_exclusive(main)
