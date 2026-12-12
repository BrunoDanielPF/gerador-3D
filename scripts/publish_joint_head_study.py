"""Curate real joint-canvas, camera-family and frontal-head experiments."""
import json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np,trimesh
from PIL import Image
from app.texturing import SurfaceRenderer
from app.region_bundle import load_bundle_case
from scripts.benchmark_stage_quality import CASES,ROLES,board,rgba_image
from scripts.experiment_projective_bands import sha,save

STUDIES=('joint-canvas-coherent-v1','joint-canvas-original-v1','joint-canvas-depth-v1','projection-family-v1','front-head-priors-v1','front-head-axes-v1','head-color-field-v1','head-color-field-v2','head-placement-v1')


def main():
    destination=ROOT/'docs/images/joint-head-study';destination.mkdir(parents=True,exist_ok=True);sources={}
    for name in STUDIES:
        folder=ROOT/'data/experiments'/name;manifest=json.loads((folder/'manifest.json').read_text());results=json.loads((folder/'summary.json').read_text())
        if manifest['status']!='completed':raise ValueError('Incomplete experiment: '+name)
        for path,digest in {**manifest.get('input_sha256',{}),**manifest.get('code_sha256',{})}.items():
            if sha(ROOT/path)!=digest:raise ValueError('Source drift: '+path)
        save(ROOT/'docs/experimentos'/f'{name}-2026-12-12.json',dict(manifest=manifest,results=results,source_summary_sha256=sha(folder/'summary.json')))
    def publish(original,name):
        target=destination/name
        with Image.open(original) as image:image.save(target,quality=91)
        sources[str(target.relative_to(ROOT))]=dict(source=str(original.relative_to(ROOT)),source_sha256=sha(original),published_sha256=sha(target))
    for domain in ('coherent','original'):
        for case in CASES:publish(ROOT/f'data/experiments/joint-canvas-{domain}-v1'/case/'comparison.jpg',f'{case}-{domain}.webp')
    for case,ident in CASES.items():
        if case=='chest':continue
        folder=ROOT/'data/experiments/front-head-axes-v1'/case;paint=ROOT/'data/experiments/head-color-field-v2'/case
        stage=json.loads((ROOT/'data/experiments/stage-quality-v4'/case/'report.json').read_text());masks,_=load_bundle_case(ROOT/'data/experiments/head-bundles-v1',case,ident,ROOT)
        refs={r:Image.open(ROOT/'data/models'/ident/'references'/f'{r}.png').convert('RGBA') for r in ROLES};images={}
        paths=dict(base=folder/'base_front_fit-aligned.glb',triposr=paint/'learned.glb',mini=folder/'hunyuan-mini-single-aligned.glb')
        for key,path in paths.items():
            renderer=SurfaceRenderer(trimesh.load(path,force='mesh',process=False),clay=True);images[key]={}
            try:
                for role in ('front','front_left','front_right'):images[key][role]=rgba_image(renderer.render(np.array(stage['fixed_matrices'][role]),512))
            finally:renderer.close()
        comparison=paint/'shape-oriented-comparison.jpg';board(comparison,[('reference','Referencia'),('base','Mestre atual: cabeca'),('triposr','TripoSR: orientacao conferida'),('mini','Mini: cabeca frontal')],('front','front_left','front_right'),images,refs,masks)
        publish(comparison,f'{case}-shape.webp');publish(paint/'comparison.jpg',f'{case}-appearance.webp');publish(paint/'all-views.jpg',f'{case}-all-views.webp')
        sources[str((destination/f'{case}-shape.webp').relative_to(ROOT))]['rendered_inputs_sha256']={str(path.relative_to(ROOT)):sha(path) for path in paths.values()}
    for case in ('fisher','cat','capy'):
        folder=ROOT/'data/experiments/head-placement-v1'/case
        publish(folder/'comparison.jpg',f'{case}-placement-mini.webp');publish(folder/'triposr.jpg',f'{case}-placement-triposr.webp')
    save(destination/'sources.json',sources)


if __name__=='__main__':main()
