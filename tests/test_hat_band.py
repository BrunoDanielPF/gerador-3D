import numpy as np,pytest
from PIL import Image,ImageDraw
from app.hat_band import extract_band,cross_validate_strip,fit_strip,strip_score,cross_validate_curved_strip


@pytest.mark.parametrize('band_color',[(45,65,105),(170,35,45),(30,100,60)])
def test_band_is_detected_by_geometry_and_contrast_without_prescribing_blue(band_color):
    images={};masks={}
    for index,role in enumerate(('front','left','back','right')):
        im=Image.new('RGB',(512,512),'white');d=ImageDraw.Draw(im);d.rectangle((130,120,350,220),fill=(200,150,80));d.rectangle((150,125,170,135),fill=(240,190,120));d.rectangle((130,203,350,220),fill=(105,70,35))
        if index%2:d.polygon([(165,140),(305,180),(305,190),(165,150)],fill=band_color)
        else:d.rectangle((165,155,305,167),fill=band_color)
        mask=np.zeros((512,512),bool);mask[120:221,130:351]=True;images[role]=im;masks[role]=mask
    bands,report=extract_band(images,masks)
    assert report['accepted'] and set(bands)==set(images)
    for role,m in bands.items():assert not m[210,200] and m.sum()>300


def test_plain_hat_has_no_supported_contrast_band():
    mask=np.zeros((512,512),bool);mask[120:220,130:350]=True
    images={r:Image.new('RGB',(512,512),(200,150,80)) for r in ('front','left','back','right')}
    bands,report=extract_band(images,{r:mask for r in images})
    assert bands is None and not report['accepted']


def test_strip_validation_rejects_inconsistent_held_out_band():
    rng=np.random.default_rng(4);p=rng.uniform(-.4,.4,(1600,3));p[:,1]+=1.7
    observations={r:{'points':p.copy(),'band':abs(p[:,1]-1.7)<.035} for r in ('front','left','back','right')}
    parameters,report=cross_validate_strip(observations)
    assert report['accepted'] and min(x['score']['iou'] for x in report['checks'])>.9
    observations['back']['band']=abs(p[:,1]-1.92)<.035
    parameters,report=cross_validate_strip(observations)
    assert parameters is None and not report['accepted']


def test_curved_strip_validation_does_not_train_on_held_out_labels():
    rng=np.random.default_rng(14);p=rng.uniform(-.35,.35,(1200,3));p[:,1]+=1.5
    observations={r:{'points':p.copy(),'band':abs(p[:,1]-(1.5+.15*p[:,0]**2))<.04} for r in ('front','left','back','right')}
    _,a=cross_validate_curved_strip(observations)
    observations['back']['band']=~observations['back']['band']
    _,b=cross_validate_curved_strip(observations)
    assert a['checks'][2]['model']==b['checks'][2]['model'] and a['checks'][2]['score']!=b['checks'][2]['score']


def test_stable_hat_source_ranking_still_requires_visibility_and_preserves_other_parts():
    from app.hat_band import CoherentHatSampler
    class Base:
        coverage=[]
        views=[('front',None,{'position':[0,1,3]},np.eye(4),None),('left',None,{'position':[3,1,0]},np.eye(4),None)]
        left_visible=True
        def sample_surface(self,p,n):
            self.last_labels=np.zeros(len(p));self.last_report={};self.last_diagnostics={}
            return np.tile([.8,.2,.1],(len(p),1))
        def observations(self,p,n):
            yield 'front',np.tile([.8,.2,.1],(len(p),1)),np.ones(len(p)),np.ones(len(p))
            yield 'left',np.tile([.1,.2,.8],(len(p),1)),np.full(len(p),float(self.left_visible)),np.ones(len(p))
    base=Base();sampler=CoherentHatSampler(base,{'front':np.ones((512,512)),'left':np.ones((512,512))},[0,1,0])
    p=np.array([[.2,1,0],[.2,1,0]]);n=np.array([[1,0,0],[1,0,0]])
    result=sampler.sample_surface_parts(p,n,np.array([20,0]))
    assert np.allclose(result[0],[.1,.2,.8]) and np.allclose(result[1],[.8,.2,.1])
    base.left_visible=False
    result=sampler.sample_surface_parts(p,n,np.array([20,0]))
    assert np.allclose(result[0],[.8,.2,.1])
