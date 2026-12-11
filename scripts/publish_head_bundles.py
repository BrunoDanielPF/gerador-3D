"""Publish actual bundle masks and rendered comparisons, with provenance."""
import argparse, hashlib, json, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT))
from PIL import Image,ImageDraw,ImageFont
from scripts.benchmark_stage_quality import CASES


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--audit',type=Path,required=True)
    parser.add_argument('--bundles',type=Path,required=True)
    args=parser.parse_args()
    report=json.loads((args.audit/'report.json').read_text(encoding='utf-8'))
    if set(report['cases'])!=set(CASES):raise ValueError('All four controls required.')
    for path,digest in {**report['sources'],**report['code_sha256']}.items():
        if sha(ROOT/path)!=digest:raise ValueError('Audited source drift: '+path)
    out=ROOT/'docs/images/head-bundles';out.mkdir(parents=True,exist_ok=True)
    sources={}
    for source in sorted(args.audit.glob('*.webp')):
        Image.open(source).save(out/source.name,quality=92)
        sources[source.name]=dict(source=str(source),sha256=sha(source),published_sha256=sha(out/source.name),description='Actual input-mask diagnostic or rendered 3D experiment; no generated illustration.')
    font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',18)
    # Reorganize the first actually rendered oblique into a phone-sized 2x2.
    for case in ('fisher','capy'):
        source=args.audit/f'{case}-3d.webp';image=Image.open(source)
        mobile=Image.new('RGB',(600,650),'#151923');draw=ImageDraw.Draw(mobile)
        labels=['Referencia (entrada)','Mestre atual cinza','Regional anterior','Nova candidata (recusada)']
        for i,label in enumerate(labels):
            x=i%2*300;y=i//2*325
            draw.text((x+5,y+5),label,font=font,fill='white')
            mobile.paste(image.crop((i*300+5,74,i*300+295,364)),(x+5,y+30))
        name=f'{case}-mobile.webp';mobile.save(out/name,quality=94)
        sources[name]=dict(source=str(source),sha256=sha(source),published_sha256=sha(out/name),description='First rendered oblique, same crop and scale, rearranged into 2x2 for mobile.')
    reviews={
        'fisher':'Hat present, but contour regresses and facial details do not match reliably; refused.',
        'cat':'Compact front head selected, but a component observation is missed and contours regress; refused.',
        'capy':'Ears and fruit visible again compared with face-only regional candidate; snout deformation and view regressions persist; refused.',
        'chest':'No head bundle accepted; no facial geometry invented.'}
    report['visual_review']={case:dict(approved=False,reason=reason,method='Human-readable inspection of actual renders during development, not a validated semantic critic.') for case,reason in reviews.items()}
    report['bundle_manifest']=json.loads((args.bundles/'manifest.json').read_text(encoding='utf-8'))
    report['bundle_reports']={case:json.loads((args.bundles/case/'report.json').read_text(encoding='utf-8')) for case in CASES}
    report['publication']=dict(audit_report=str(args.audit/'report.json'),audit_sha256=sha(args.audit/'report.json'),publication_code_sha256=sha(__file__),masks_display_note='Detector/SAM run preceded a display-only aspect-ratio correction; published square overlays rebuilt from frozen masks and inputs, without rerunning detection.')
    (out/'sources.json').write_text(json.dumps(sources,indent=2),encoding='utf-8')
    target=ROOT/'docs/experimentos/head-bundles-2026-12-11.json'
    target.write_text(json.dumps(report,indent=2,allow_nan=False),encoding='utf-8')
    print(json.dumps(dict(cases=list(report['cases']),images=len(sources),hashes_verified=True)))


if __name__=='__main__':main()
