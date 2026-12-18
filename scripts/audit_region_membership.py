"""Separate silhouette disagreement from internal mask conflicts on frozen vertices."""
from evaluate_flow_drawings import (ROOT, CASES, CARDINALS, RESERVED, SurfaceRenderer,
    refine, region_support, Image, json, trimesh, np, sha, save)
from app.region_bundle import load_bundle_case
from scipy.ndimage import distance_transform_edt
from PIL import ImageDraw


def projection(points, matrix):
    clip = points @ matrix[:,:3].T + matrix[:,3]
    uv = (clip[:,:2] / np.maximum(clip[:,3:],1e-9)*[1,-1]+1)*256
    return np.clip(np.floor(uv).astype(int),0,511).T


def main():
    dest = ROOT/"docs/images/eight-input"
    prior = json.loads((dest/"head-guarded-drawings.json").read_text())["results"]
    results = {}
    panel = Image.new("RGB",(800,6*235),"#171a24")
    draw = ImageDraw.Draw(panel)
    row = 0
    for case,ident in CASES.items():
        if case=="chest":
            continue
        folder = ROOT/"data/models"/ident
        stage = json.loads((ROOT/"data/experiments/stage-quality-v4"/case/"report.json").read_text())
        if any(sha(ROOT/p)!=d for p,d in stage["input_sha256"].items()):
            raise ValueError("Source drift")
        cameras = {r:np.array(m) for r,m in stage["fixed_matrices"].items()}
        source = {r:Image.open(folder/"references"/(r+".png")).convert("RGBA") for r in cameras}
        mesh = trimesh.load(folder/"model-high.glb",force="mesh",process=False)
        regions,_ = load_bundle_case(ROOT/"data/experiments/head-bundles-v1",case,ident,ROOT)
        results[case] = {}
        for training,reserved in ((CARDINALS,RESERVED),(RESERVED,CARDINALS)):
            candidate,_ = refine(mesh,{r:cameras[r] for r in training},source,regions=regions)
            points = np.asarray(mesh.vertices)[np.any(candidate.vertices!=mesh.vertices,axis=1)]
            core = np.zeros(len(points),int)
            outside = np.zeros(len(points),bool)
            internal = outside.copy()
            verified = outside.copy()
            worst = np.zeros(len(points))
            renderer = SurfaceRenderer(mesh,clay=True)
            try:
                for idx,r in enumerate(training+reserved):
                    if r not in regions:
                        if idx>=4:
                            draw.text(((idx-4)*200+12,row*235+120),"Sem máscara aceita")
                        continue
                    matrix = cameras[r]
                    pos = renderer.render(matrix,512,positions=True)
                    member,yes,no = region_support(points,matrix,pos,regions[r],mesh.extents.max()*.008)
                    x,y = projection(points,matrix)
                    region = regions[r]>128
                    if idx<4:
                        core += member & (distance_transform_edt(region)[y,x]>4)
                        continue
                    distance = distance_transform_edt(~region)[y,x]
                    foreground = np.asarray(source[r])[:,:,3]>128
                    outside |= no & ~foreground[y,x]
                    internal |= no & foreground[y,x]
                    verified |= yes
                    worst = np.maximum(worst,distance*no)
                    tile = Image.new("RGB",(512,512),"#dfdfdf")
                    tile.paste(source[r],mask=source[r].getchannel("A"))
                    rgb = np.array(tile)
                    for mask,color in [(yes,[0,170,140]),(no,[255,159,0]),(no&(distance>4),[230,0,65]),
                                       (no & ~foreground[y,x],[50,75,240])]:
                        rgb[y[mask],x[mask]]=color
                    left,top,right,bottom=Image.fromarray(regions[r]).getbbox()
                    size=max(right-left,bottom-top)+60
                    left=(right+left-size)//2
                    top=(top+bottom-size)//2
                    tile=Image.fromarray(rgb).crop((left,top,left+size,top+size)).resize((198,198))
                    panel.paste(tile,((idx-4)*200,row*235+30))
                    draw.text(((idx-4)*200+3,row*235+5),case+" / "+r)
            finally:
                renderer.close()
            def stats(keep):
                count = lambda m:int((keep&m).sum())
                return dict(total=int(keep.sum()),disputed=count(worst>0),border=count((worst>0)&(worst<=4)),
                            far=count(worst>4),off_object=count(outside),internal_only=count(internal&~outside),
                            external_only=count(outside&~internal),both=count(outside&internal),
                            supported=count(verified&(worst==0)),
                            unseen=count(~verified&(worst==0)))
            base=stats(core>=0)
            expected=prior[case][training[0]]["heldout_membership"]
            if [base[k] for k in ("total","disputed","unseen")]!=[expected[k] for k in ("moved","disputed","unseen")]:
                raise ValueError("Held-out population changed")
            item=dict(all=base,core=stats(core>=2))
            results[case][training[0]]=item
            print(case,training[0],item,flush=True)
            row+=1
    panel.save(dest/"membership.png")
    save(dest/"membership.json",dict(results=results,margin_pixels=4,adopted=False,
         baseline=sha(dest/"head-guarded-drawings.json"),code=sha(ROOT/"app/silhouette_flow.py")))


if __name__=="__main__":
    main()
