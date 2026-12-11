"""Publish measured landmark studies and actual renders, without promotion."""
import argparse,hashlib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT))
import numpy as np
from PIL import Image,ImageDraw,ImageFont
from scripts.benchmark_stage_quality import CASES


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--experiment',type=Path,required=True);args=parser.parse_args()
    manifest=json.loads((args.experiment/'manifest.json').read_text(encoding='utf-8'));summary=json.loads((args.experiment/'summary.json').read_text(encoding='utf-8'))
    if manifest['status']!='completed' or not manifest['source_unchanged'] or set(summary)!=set(CASES):raise ValueError('Completed four-case experiment required.')
    for path,digest in {**manifest['input_sha256'],**manifest['code_sha256'],manifest['annotations']:manifest['annotations_sha256']}.items():
        if sha(ROOT/path)!=digest:raise ValueError('Experiment evidence drift: '+path)
    out=ROOT/'docs/images/semantic-correspondences';out.mkdir(parents=True,exist_ok=True);sources={};measures={}
    for case,record in summary.items():
        if record['source']!=CASES[case] or not record['source_unchanged']:raise ValueError('Wrong case or changed original.')
        for kind in ('comparison','correspondences','shape-comparison'):
            source=args.experiment/case/(kind+('.webp' if kind=='correspondences' else '.jpg'))
            if not source.exists():continue
            filename=f'{case}-{kind}.webp';Image.open(source).save(out/filename,quality=94)
            sources[filename]=dict(source=str(source),source_sha256=sha(source),published_sha256=sha(out/filename),description='Actual reference annotations or renders; projection variants use the same geometry; shape trials are explicitly separate.')
        measures[case]={}
        for version,tracks in record['tracks'].items():
            errors=[e['pixels'] for track in tracks.values() for e in track.get('reserved_free',[])]
            measures[case][version]=dict(reserved_observations=len(errors),median_free_prediction_pixels=float(np.median(errors)) if errors else None,
                validated_free_tracks=sum(t.get('free_consistent',False) for t in tracks.values()),validated_visible_surface_tracks=sum(t['geometry_eligible'] for t in tracks.values()))
    # A single measured oblique, stacked for phone reading; all columns remain
    # available in the full comparison, including the refused deformation trial.
    source=args.experiment/'fisher/shape-comparison.jpg';image=Image.open(source)
    mobile=Image.new('RGB',(600,650),'#151923');draw=ImageDraw.Draw(mobile);font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',17)
    status={t['strength']:('em avaliacao' if t['accepted'] else 'recusada') for t in summary['fisher']['shape_trials']}
    labels=['Referencia (entrada)','Mestre: projecao registrada','Deformacao 25%: '+status[.25],'Deformacao 50%: '+status[.5]]
    for i,label in enumerate(labels):
        x=i%2*300;y=i//2*325;draw.text((x+5,y+5),label,font=font,fill='white');mobile.paste(image.crop((i*300+5,74,i*300+295,364)),(x+5,y+30))
    name='fisher-shape-mobile.webp';mobile.save(out/name,quality=94)
    sources[name]=dict(source=str(source),source_sha256=sha(source),published_sha256=sha(out/name),description='First rendered reserved view, same crop and scale, rearranged for mobile.')
    source=args.experiment/'fisher/correspondences.webp';image=Image.open(source)
    mobile=Image.new('RGB',(600,390),'#151923');draw=ImageDraw.Draw(mobile)
    draw.text((8,5),'Pescador | previsao nas obliquas reservadas',font=font,fill='white')
    draw.text((8,28),'Verde: ponto observado na referencia',font=font,fill='#27d674')
    draw.text((8,51),'Vermelho: fixa | Azul: registrada por silhueta',font=font,fill='white')
    for i,label in enumerate(('Frente 3/4 esquerda','Frente 3/4 direita')):
        draw.text((i*300+5,77),label,font=font,fill='white')
        mobile.paste(image.crop(((i+3)*300+5,60,(i+3)*300+295,350)),(i*300+5,100))
    name='fisher-tracks-mobile.webp';mobile.save(out/name,quality=94)
    sources[name]=dict(source=str(source),source_sha256=sha(source),published_sha256=sha(out/name),description='Reserved reference images with observed and predicted points, without geometric synthesis; rearranged for mobile.')
    result=dict(manifest=manifest,cases=summary,measurements=measures,report_sha256={str(args.experiment/c/'report.json'):sha(args.experiment/c/'report.json') for c in CASES},
        generated_artifact_sha256={str(p):sha(p) for p in args.experiment.glob('*/shape-*.glb')},
        publication_code_sha256=sha(__file__),applied_to_final_model=False,visual_review='Actual renders inspected during development. Projection gains do not validate shape fidelity. No candidate promoted.')
    (ROOT/'docs/experimentos/semantic-correspondences-2026-12-11.json').write_text(json.dumps(result,indent=2,allow_nan=False),encoding='utf-8')
    (out/'sources.json').write_text(json.dumps(sources,indent=2),encoding='utf-8');print(json.dumps(dict(measurements=measures,images=len(sources))))


if __name__=='__main__':main()
