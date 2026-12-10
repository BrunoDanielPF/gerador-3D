"""Experimental selection for ONE compact character above a vehicle.

This explicit scene prior is not a general animal classifier. Kept separate from
production facial alignment until masks and landmark identities are validated.
"""
import numpy as np
from app.parts import np_box_area


def select_upper_character_heads(detections,object_boxes):
    eligible={};evidence={}
    for role,items in detections.items():
        extent=np.asarray(object_boxes.get(role,[]),float)
        if extent.shape!=(4,) or not np.isfinite(extent).all() or min(extent[2:]-extent[:2])<=0:
            eligible[role]=[];continue
        width,height=extent[2:]-extent[:2];pool=[]
        for item in items:
            b=np.asarray(item['box'],float)
            if b.shape!=(4,) or not np.isfinite(b).all():continue
            w,h=b[2:]-b[:2];cx,cy=(b[:2]+b[2:])/2
            if ('head' in item['label'] and item['score']>=.20 and
                .15<h/height<.44 and .17<w/width<.65 and
                extent[1]<=cy<extent[1]+height*.40 and extent[0]<=cx<=extent[2]):
                pool.append(item)
        compact=[]
        for outer in pool:
            a=np.asarray(outer['box']);area=np_box_area(a)
            if any(inner is not outer and np_box_area(inner['box'])<area*.85 and
                   np.prod(np.maximum(0,np.minimum(a[2:],inner['box'][2:])-np.maximum(a[:2],inner['box'][:2])))>np_box_area(inner['box'])*.90
                   for inner in pool):continue
            compact.append(outer)
        eligible[role]=compact
    seeds=[]
    for role,pool in eligible.items():
        strong=[p for p in pool if p['score']>=.25]
        if strong:
            item=max(strong,key=lambda d:d['score']);b=np.asarray(item['box']);extent=np.asarray(object_boxes[role]);seeds.append((b[2:]-b[:2])/(extent[2:]-extent[:2]))
    median=np.median(seeds,axis=0) if len(seeds)>=3 else None
    selected={}
    for role,pool in eligible.items():
        valid=[]
        for item in pool:
            extent=np.asarray(object_boxes[role]);b=np.asarray(item['box']);relative=(b[2:]-b[:2])/(extent[2:]-extent[:2])
            supported=median is not None and np.all((relative/median>.65)&(relative/median<1.5))
            if item['score']>=.25 or supported:valid.append(item)
        chosen=max(valid,key=lambda d:d['score']) if valid else None
        if chosen:selected[role]=chosen
        evidence[role]=dict(selected=chosen,candidates=len(pool),weak_detection_supported=bool(chosen and chosen['score']<.25),
                            reason='compact upper character hypothesis' if chosen else 'abstained: absent or unsupported compact head')
    return selected,dict(profile='one compact character above vehicle',production_applied=False,
                         strong_support_views=len(seeds),views=evidence,
                         limitations=['Scene prior, not semantic proof','No missing back view invented','No nose or eye landmarks reused from old boxes'])
