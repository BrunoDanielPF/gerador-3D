"""Cycle-consistent local appearance tracks from three original image crops.

These are correspondence hypotheses, not semantic part identities. They do
not use an existing texture bake to manufacture agreement with the model.
"""
import cv2
import numpy as np


def mutual_matches(first,second,ratio=.78):
    if first is None or second is None or len(first)<2 or len(second)<2:return {}
    matcher=cv2.BFMatcher()
    def one_way(a,b):
        return {m.queryIdx:(m.trainIdx,float(m.distance/max(n.distance,1e-8)))
                for pair in matcher.knnMatch(a,b,k=2) if len(pair)==2
                for m,n in [pair] if m.distance<ratio*n.distance}
    ab=one_way(first,second);ba=one_way(second,first)
    return {i:(j,max(score,ba[j][1])) for i,(j,score) in ab.items() if j in ba and ba[j][0]==i}


def three_view_tracks(images,minimum_separation=12):
    if len(images)!=3:raise ValueError('Exactly three named image crops are required.')
    roles=list(images);detector=cv2.SIFT_create(nfeatures=1800,contrastThreshold=.015)
    features={}
    for role,image in images.items():
        rgba=np.asarray(image.convert('RGBA').resize((512,512)))
        mask=cv2.erode(np.uint8(rgba[:,:,3]>200)*255,np.ones((7,7),np.uint8))
        features[role]=detector.detectAndCompute(cv2.cvtColor(rgba[:,:,:3],cv2.COLOR_RGB2GRAY),mask)
    a,b,c=roles
    ab=mutual_matches(features[a][1],features[b][1]);bc=mutual_matches(features[b][1],features[c][1]);ac=mutual_matches(features[a][1],features[c][1])
    candidates=[]
    for i,(j,score) in ab.items():
        if j not in bc or i not in ac or bc[j][0]!=ac[i][0]:continue
        indices=[i,j,bc[j][0]]
        pixels=np.array([features[r][0][k].pt for r,k in zip(roles,indices)])
        candidates.append((max(score,bc[j][1],ac[i][1]),pixels))
    selected=[];tracks={}
    for score,pixels in sorted(candidates,key=lambda p:p[0]):
        # SIFT can assign multiple orientations/scales to the same mark.
        if any(np.any(np.linalg.norm(pixels-previous,axis=1)<minimum_separation) for previous in selected):continue
        selected.append(pixels)
        tracks[f'track_{len(tracks):03d}']=[dict(role=r,pixel=p.tolist()) for r,p in zip(roles,pixels)]
    spans={r:float(np.linalg.norm(np.ptp(np.array(selected)[:,index],axis=0))/512) if len(selected)>1 else 0 for index,r in enumerate(roles)}
    report=dict(method='SIFT mutual ratio matches with a closed three-image cycle and spatial deduplication',
                roles=roles,keypoints={r:len(v[0]) for r,v in features.items()},pair_matches={a+'-'+b:len(ab),b+'-'+c:len(bc),a+'-'+c:len(ac)},
                raw_cycles=len(candidates),distinct_tracks=len(tracks),span_fraction=spans,
                minimum_tracks=4,validation_protocol='Two folds with at least two training and two reserved tracks each.',
                sufficient=bool(len(tracks)>=4 and min(spans.values())>=.10),
                limitation='Repeated motifs and stylized changes can still produce incorrect correspondences; no semantic identity is asserted.')
    return tracks,report
