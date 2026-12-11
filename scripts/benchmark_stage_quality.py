"""E00: frozen-master/LOD/appearance audit with paired render protocols."""
import argparse,hashlib,json,subprocess,sys,time,importlib.metadata
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import numpy as np,trimesh,psutil
from PIL import Image,ImageDraw,ImageFont
from scipy.ndimage import binary_erosion
from scipy.optimize import minimize
from app.asset_attributes import load_paint_mesh
from app.stage_quality import silhouette_metrics,geometric_difference,shared_appearance_mask,appearance_metrics,macro_metrics
from app.texturing import SurfaceRenderer,pose_matrix,fit_reference_camera
from app.turnaround import CANONICAL_AZIMUTHS
from app.mesh import simplify_colored
from app.parts import select_head
from app.region_masks import load_region_masks
from app.generation_lock import run_exclusive

CASES=dict(fisher='0cdd7e51-862f-46e7-80d8-4a2642fc30ee',cat='70563453-41f7-4c18-99b0-1822614d8890',capy='58e682a2-907f-4925-98d4-373c755b190e',chest='ab425c5c-d447-4f1c-a1bb-5158c958e35c')
ROLES=('front','front_left','left','back_left','back','back_right','right','front_right')
TRAINING=('front','left','back','right')
RESERVED=tuple(r for r in ROLES if r not in TRAINING)


def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def save(path,value):Path(path).write_text(json.dumps(value,indent=2,allow_nan=False),encoding='utf-8')
def rgba_image(array):return Image.fromarray(np.uint8(np.rint(np.clip(array,0,1)*255)))


def mesh_record(mesh):
    # UV seams split vertices; audit geometry closure after exact-coordinate weld.
    vertices,remap=np.unique(mesh.vertices,axis=0,return_inverse=True)
    solid=trimesh.Trimesh(vertices,remap[mesh.faces],process=False)
    return dict(triangles=len(mesh.faces),vertices=len(mesh.vertices),bounds=mesh.bounds.tolist(),
        closed_after_exact_weld=bool(solid.is_watertight),winding_consistent=bool(solid.is_winding_consistent),
        base_color_texture=bool(getattr(mesh.visual,'kind',None)=='texture'),normal_map=bool(getattr(getattr(mesh.visual,'material',None),'normalTexture',None) is not None))


def shared_reframe(mesh,matrices,references,extent,max_evaluations=600):
    """One bounded 3D scale/translation for all views, fitted on cardinals only.

    This is a restricted shared framing diagnostic, not per-view camera truth.
    Projection proxies have the same 8k triangle cap for every stage.
    """
    proxy=mesh.simplify_quadric_decimation(face_count=8000) if len(mesh.faces)>8000 else mesh.copy()
    renderer=SurfaceRenderer(proxy,clay=True);limit=extent*.04
    masks={r:np.asarray(references[r].resize((96,96),Image.Resampling.LANCZOS))[:,:,3]>128 for r in TRAINING}
    center=mesh.bounds.mean(0)
    def transform(p):
        matrix=np.eye(4);matrix[:3,:3]*=p[3];matrix[:3,3]=center*(1-p[3])+p[:3];return matrix
    def objective(p):
        t=transform(p);loss=[]
        for role in TRAINING:
            mask=renderer.render(matrices[role]@t,96)[:,:,3]>.5;ref=masks[role]
            loss.append(1-float((mask&ref).sum()/max(1,(mask|ref).sum())))
        return float(np.mean(loss)+.0002*np.sum(np.r_[p[:3]/limit,(p[3]-1)/.06]**2))
    initial=np.array([0.,0.,0.,1.]);started=time.monotonic()
    try:
        before=objective(initial);fit=minimize(objective,initial,method='Powell',bounds=[(-limit,limit)]*3+[(.94,1.06)],options=dict(maxiter=12,maxfev=max_evaluations,xtol=1e-4,ftol=1e-5))
        parameters=fit.x if fit.fun<before else initial;after=objective(parameters)
        return transform(parameters),dict(parameters=parameters.tolist(),matrix=transform(parameters).tolist(),training_roles=list(TRAINING),reserved_roles=list(RESERVED),
            objective_before=before,objective_after=after,optimizer_success=bool(fit.success),message=str(fit.message),evaluations=int(fit.nfev),
            proxy_triangles=len(proxy.faces),translation_limit_m=limit,scale_limits=[.94,1.06],seconds=round(time.monotonic()-started,3),
            limitation='Shared framing only; no independent per-view pose/rotation/FOV fit. Reserved obliques are excluded from this optimization, not from prior baseline camera preparation.')
    finally:renderer.close()


def head_regions(folder,refs):
    if not (folder/'diagnostics/regions/regions.json').exists():return {},dict(valid=False,reason='No target-head masks; non-face case.')
    parts=json.loads((folder/'parts.json').read_text(encoding='utf-8'));head=select_head(parts['detections'].get('front',[]));yy,xx=np.nonzero(np.asarray(refs['front'])[:,:,3]>128)
    relative=float(np.prod(np.asarray(head['box'])[2:]-head['box'][:2])/max(1,np.ptp(xx)*np.ptp(yy))) if head else 1.
    if relative>.35:return {},dict(valid=False,reason='Ambiguous target head relative to complete object.',head_box_relative_area=relative)
    masks=load_region_masks(folder/'diagnostics/regions')
    return masks,dict(valid=True,head_box_relative_area=relative,roles=list(masks),limitation='Previously accepted SAM masks, not ground-truth anatomy.')


def board(path,columns,rows,images,refs,head_masks=None):
    font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',18);width=300;canvas=Image.new('RGB',(width*len(columns),46+330*len(rows)),'#151923');draw=ImageDraw.Draw(canvas)
    for i,(_,label) in enumerate(columns):draw.text((i*width+5,8),label,font=font,fill='white')
    for j,role in enumerate(rows):
        draw.text((6,46+j*330),role,font=font,fill='white')
        for i,(key,_) in enumerate(columns):
            im=refs[role] if key=='reference' else images[key][role]
            if head_masks is not None and role in head_masks:
                yy,xx=np.nonzero(np.asarray(head_masks[role])>128);center=np.array([(xx.min()+xx.max())/2,(yy.min()+yy.max())/2]);edge=max(np.ptp(xx),np.ptp(yy))*1.3;im=im.crop(tuple(np.rint(np.r_[center-edge/2,center+edge/2]).astype(int)))
            tile=im.resize((290,290),Image.Resampling.LANCZOS);bg=Image.new('RGB',tile.size,'#eee9df');bg.paste(tile,mask=tile.getchannel('A'));canvas.paste(bg,(i*width+5,74+j*330))
    canvas.save(path,quality=93)


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True);parser.add_argument('--cases',nargs='+',choices=list(CASES),default=list(CASES));args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=False)
    started=time.monotonic();source_files=['app/stage_quality.py','scripts/benchmark_stage_quality.py','app/texturing.py','app/asset_attributes.py']
    manifest=dict(experiment='E00-stage-quality-v1',status='running',code_head_before_run=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),code_sha256={p:digest(ROOT/p) for p in source_files},
        cases={k:CASES[k] for k in args.cases},resolution=512,protocols=['fixed','shared_reframed'],fixed_camera_source='Current LOD0 metadata; missing obliques fitted to current LOD0 before measurements.',
        reframe=dict(training_roles=list(TRAINING),reserved_roles=list(RESERVED),proxy_budget=8000,max_evaluations=600,translation_fraction=.04,scale_limits=[.94,1.06]),
        thresholds=dict(thin_radius_pixels=2.5,thin_minimum_samples=20,interior_erosion_pixels=2,stable_surface_relative_tolerance=.005),
        versions={p:importlib.metadata.version(p) for p in ('numpy','trimesh','moderngl','Pillow')},
        limitations=['Known development cases; no unseen generalization case in E00.','No colored master baseline: color residual to input is not an isolated paint loss.','Normals/shading do not establish physical depth correctness.'],applied_to_final_model=False)
    save(args.output/'manifest.json',manifest);summary={};rss=[]
    try:
        for case in args.cases:
            case_started=time.monotonic();folder=ROOT/'data/models'/CASES[case];out=args.output/case;out.mkdir()
            inputs=[folder/'metadata.json',folder/'model-high.glb',*(folder/f for f in ('model.glb','model-lod1.glb','model-lod2.glb')),*(folder/'references'/f'{r}.png' for r in ROLES)]
            for p in (folder/'parts.json',folder/'diagnostics/regions/regions.json'):
                if p.exists():inputs.append(p)
            if (folder/'diagnostics/regions').exists():inputs+=sorted((folder/'diagnostics/regions').glob('head-*.png'))
            hashes={str(p.relative_to(ROOT)).replace('\\','/'):digest(p) for p in inputs};meta=json.loads((folder/'metadata.json').read_text(encoding='utf-8'));refs={r:Image.open(folder/'references'/f'{r}.png').convert('RGBA') for r in ROLES};ref_arrays={r:np.asarray(im,float)/255 for r,im in refs.items()}
            master=trimesh.load(folder/'model-high.glb',force='mesh',process=False);meshes={'master':master,**{f'lod{i}':load_paint_mesh(folder/filename) for i,filename in enumerate(('model.glb','model-lod1.glb','model-lod2.glb'))}};extent=float(master.extents.max());stage_roles=list(meshes)
            report=dict(case=case,source=folder.name,status='running',input_sha256=hashes,extent_m=extent,source_geometry_engine=meta.get('geometry_engine'),
                master_stage=meta.get('high_mesh_stage','Neural source before LOD reduction; compare with export history.'),
                structural_path_changed=bool(meta.get('high_mesh_stage')),settings=meta.get('settings'),stages={},protocols={},applied_to_final_model=False)
            save(out/'report.json',report);print('CASE',case,'loaded',flush=True)
            if report['structural_path_changed']:
                try:
                    reduced=simplify_colored(master,len(meshes['lod0'].faces));meshes['reduction_only']=reduced;stage_roles.append('reduction_only');reduced.export(out/'reduction-only.glb')
                    report['reduction_only_control']=dict(valid=True,method='Same triangle budget and closed-body reduction, without constrained wheel replacement; not a bit-exact replay of the structural path.')
                except ValueError as error:report['reduction_only_control']=dict(valid=False,reason=str(error))
            matrices={};cameras={};rotation=trimesh.transformations.rotation_matrix(np.pi/2,[1,0,0]);zup=meshes['lod0'].copy();zup.apply_transform(rotation)
            for role in ROLES:
                if role in meta['reference_cameras']:
                    camera=meta['reference_cameras'][role];matrix=pose_matrix(camera['position'],camera['target'],(0,1,0),camera['fov'])
                else:
                    camera,matrix=fit_reference_camera(zup,refs[role],color_weight=0,azimuth_hint=CANONICAL_AZIMUTHS[role]);matrix=matrix@rotation
                    camera=camera.copy()
                    for key in ('position','target','center'):camera[key]=trimesh.transform_points([camera[key]],np.linalg.inv(rotation))[0].tolist()
                    camera['parameters_coordinate_system']='Original optimizer parameters are Z-up; position/target/center and projection matrix are Y-up.'
                matrices[role]=matrix;cameras[role]=camera
            report['fixed_matrices']={r:m.tolist() for r,m in matrices.items()};report['baseline_camera_records']=cameras
            regions,region_report=head_regions(folder,refs);report['head_evidence']=region_report
            render_cache={};positions={};normals={};images={};detail_images={};reframes={}
            for stage in stage_roles:
                mesh=meshes[stage];stage_started=time.monotonic();record=mesh_record(mesh);report['stages'][stage]=record
                reframes[stage],record['shared_reframe']=shared_reframe(mesh,matrices,refs,extent)
                print(case,stage,'reframe',record['shared_reframe']['optimizer_success'],flush=True)
                render_cache[stage]={};positions[stage]={};normals[stage]={};images[stage]={};detail_images[stage]={}
                # Windows WGL can fail when several standalone contexts are
                # created concurrently. Hold exactly one renderer at a time.
                alphas={};gray=SurfaceRenderer(mesh,clay=True)
                try:
                    for protocol in ('fixed','shared_reframed'):
                        render_cache[stage][protocol]={};alphas[protocol]={};transform=np.eye(4) if protocol=='fixed' else reframes[stage]
                        for role in ROLES:
                            matrix=matrices[role]@transform;clay=gray.render(matrix,512);entry=dict(shape=silhouette_metrics(ref_arrays[role][:,:,3]>.5,clay[:,:,3]>.5))
                            alphas[protocol][role]=clay[:,:,3]>.5
                            if protocol=='fixed':positions[stage][role]=gray.render(matrix,512,positions=True);images[stage][role]=rgba_image(clay)
                            render_cache[stage][protocol][role]=entry
                finally:gray.close()
                normal=SurfaceRenderer(mesh,normal_pass=True)
                try:
                    for role in ROLES:normals[stage][role]=normal.render(matrices[role],512)
                finally:normal.close()
                if stage.startswith('lod'):
                    paint=SurfaceRenderer(mesh)
                    try:
                        for protocol in ('fixed','shared_reframed'):
                            transform=np.eye(4) if protocol=='fixed' else reframes[stage]
                            for role in ROLES:
                                color=paint.render(matrices[role]@transform,512);entry=render_cache[stage][protocol][role]
                                entry['paint_alpha_changed_pixels']=int(np.count_nonzero((color[:,:,3]>.5)!=alphas[protocol][role]))
                                if entry['paint_alpha_changed_pixels']:raise RuntimeError('Paint/clay shape changed under the same camera.')
                                if protocol=='fixed':
                                    images.setdefault(stage+'_paint',{})[role]=rgba_image(color)
                                    # Temporary arrays stay within this experiment.
                                    np.save(out/f'{stage}-{role}-color.npy',color)
                                else:
                                    region=binary_erosion((ref_arrays[role][:,:,3]>.5)&(color[:,:,3]>.5),iterations=2)
                                    entry['appearance_own_interior']=appearance_metrics(ref_arrays[role],color,region)
                    finally:paint.close()
                if record['normal_map']:
                    mapped=SurfaceRenderer(mesh,normal_mapped=True)
                    try:
                        for role in ROLES:detail_images[stage][role]=rgba_image(mapped.render(matrices[role],512))
                    finally:mapped.close()
                record['seconds']=round(time.monotonic()-stage_started,3);rss.append(psutil.Process().memory_info().rss/1024**2);save(out/'report.json',report)
            for protocol in ('fixed','shared_reframed'):
                report['protocols'][protocol]={}
                for stage in stage_roles:
                    views=render_cache[stage][protocol]
                    report['protocols'][protocol][stage]=dict(views=views,shape_macro=macro_metrics([v['shape'] for v in views.values()]),
                        reserved_shape_macro=macro_metrics([views[r]['shape'] for r in RESERVED]))
            coverage={}
            for role in ROLES:
                stable,coverage[role]=shared_appearance_mask(ref_arrays[role],[positions[f'lod{i}'][role] for i in range(3)],extent)
                for stage in stage_roles:
                    entry=report['protocols']['fixed'][stage]['views'][role]
                    entry['geometry_to_master']=geometric_difference(positions['master'][role],positions[stage][role],normals['master'][role],normals[stage][role],extent)
                    overlap=binary_erosion((positions['master'][role][:,:,3]>.5)&(positions[stage][role][:,:,3]>.5),iterations=2)
                    master_gray=np.asarray(images['master'][role],float)/255;gray=np.asarray(images[stage][role],float)/255
                    entry['geometry_to_master']['shade_mae']=appearance_metrics(master_gray,gray,overlap)['rgb_mae']
                    if detail_images[stage]:entry['geometry_to_master']['normal_mapped_shade_mae']=appearance_metrics(master_gray,np.asarray(detail_images[stage][role],float)/255,overlap)['rgb_mae']
                    if role in regions:
                        head_mask=np.asarray(regions[role])>128
                        entry['head_geometry_to_master']=geometric_difference(positions['master'][role],positions[stage][role],normals['master'][role],normals[stage][role],extent,region_mask=head_mask)
                        head_overlap=overlap&binary_erosion(head_mask,iterations=2)
                        entry['head_geometry_to_master']['shade_mae']=appearance_metrics(master_gray,gray,head_overlap)['rgb_mae']
                        if detail_images[stage]:entry['head_geometry_to_master']['normal_mapped_shade_mae']=appearance_metrics(master_gray,np.asarray(detail_images[stage][role],float)/255,head_overlap)['rgb_mae']
                    else:entry['head_geometry_to_master']=dict(valid=False,pixels=0)
                    if stage.startswith('lod'):
                        path=out/f'{stage}-{role}-color.npy';color=np.load(path);path.unlink()
                        entry['appearance_shared']=appearance_metrics(ref_arrays[role],color,stable)
                        if role in regions:entry['head_appearance_shared']=appearance_metrics(ref_arrays[role],color,stable&(np.asarray(regions[role])>128))
                        else:entry['head_appearance_shared']=dict(valid=False,pixels=0,rgb_mae=None)
                        images[stage][role].save(out/f'{stage}-{role}-gray.png');images[stage+'_paint'][role].save(out/f'{stage}-{role}-paint.png')
                    if stage=='master':images[stage][role].save(out/f'master-{role}-gray.png')
                # Diagnostic heat map: visible geometric distance, 0 to 3% extent.
                delta=np.linalg.norm(positions['master'][role][:,:,:3]-positions['lod0'][role][:,:,:3],axis=2);valid=(positions['master'][role][:,:,3]>.5)&(positions['lod0'][role][:,:,3]>.5)
                t=np.clip(delta/(extent*.03),0,1);heat=np.zeros((512,512,4));heat[valid,:3]=np.c_[t[valid],1-t[valid],np.zeros(valid.sum())];heat[valid,3]=1;rgba_image(heat).save(out/f'{role}-geometry-distance.png')
            report['appearance_shared_coverage']=coverage
            for stage in stage_roles:
                row=report['protocols']['fixed'][stage];row['geometry_macro']=macro_metrics([v['geometry_to_master'] for v in row['views'].values()])
                row['head_geometry_macro']=macro_metrics([v['head_geometry_to_master'] for v in row['views'].values()])
                if stage.startswith('lod'):
                    row['appearance_macro']=macro_metrics([v['appearance_shared'] for v in row['views'].values()]);row['head_appearance_macro']=macro_metrics([v['head_appearance_shared'] for v in row['views'].values()])
                    report['protocols']['shared_reframed'][stage]['appearance_macro_own_interior']=macro_metrics([v['appearance_own_interior'] for v in report['protocols']['shared_reframed'][stage]['views'].values()])
            board(out/'overview.jpg',[('reference','Referencia'),('master','Mestre cinza'),('lod0','LOD 0 cinza'),('lod0_paint','LOD 0 cor sem luz')],('front_left','back','back_right'),images,refs)
            board(out/'lods.jpg',[('master','Mestre cinza'),('lod0','LOD 0 cinza'),('lod1','LOD 1 cinza'),('lod2','LOD 2 cinza')],('front_left','left','back_right'),images,refs)
            if regions:board(out/'head-detail.jpg',[('reference','Referencia'),('master','Mestre cinza'),('lod0','LOD 0 cinza'),('lod0_paint','LOD 0 cor sem luz')],('front','front_left','front_right'),images,refs,regions)
            if detail_images['lod0']:
                images['lod0_normal']=detail_images['lod0'];board(out/'relief.jpg',[('master','Mestre cinza'),('lod0','LOD 0 geometria'),('lod0_normal','LOD 0 + normais')],('front_left','back_right'),images,refs)
            report.update(status='completed',seconds=round(time.monotonic()-case_started,3),source_assets_unchanged=all(digest(ROOT/path)==value for path,value in hashes.items()))
            if not report['source_assets_unchanged']:raise RuntimeError('Frozen input changed during experiment.')
            save(out/'report.json',report);summary[case]=report;save(args.output/'summary.json',summary);print('DONE',case,report['seconds'],flush=True)
        manifest.update(status='completed',seconds=round(time.monotonic()-started,3),sampled_process_rss_mb=max(rss),gpu_peak_measured=False,source_assets_unchanged=all(x['source_assets_unchanged'] for x in summary.values()))
    except BaseException as error:
        manifest.update(status='failed',error=str(error));raise
    finally:save(args.output/'manifest.json',manifest)


if __name__=='__main__':run_exclusive(main)
