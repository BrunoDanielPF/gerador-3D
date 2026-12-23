from study_region_shape import ROOT, RUN, OUT, CASES, json, trimesh, refine
from app.frontal_field import frontal_field
from app.semantic_generation import observe
from PIL import Image

if __name__=='__main__':
    directory=RUN.parent/'face-parts-v1'
    robot=ROOT/'data/models/e3a7decb-2526-479e-93f1-937e3db4870e'
    output=directory/'robot.json'
    if not output.exists():
        observe([(robot/'references',output)])
    for case in ['robot','fisher','chest']:
        src=robot if case=='robot' else ROOT/'data/models'/CASES[case]
        evidence=output if case=='robot' else OUT/case/'observations.json'
        views=json.loads(evidence.read_text())['views']
        mesh=trimesh.load(src/'model-high.glb',force='mesh',process=False)
        ref=src/'references'
        result,stats=refine(mesh,ref,views)
        images={role:Image.open(ref/(role+'.png')).convert('RGBA') for role in ('front','left','right')}
        paint=frontal_field(mesh,images['front'],views,images)
        print(case,stats.get('reason'),paint is None)
        if case=='fisher':
            assert stats.get('portrait') and paint is not None
        else:
            assert mesh is result and paint is None
