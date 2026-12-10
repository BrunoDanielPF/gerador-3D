"""Package an isolated, navigable review job; never overwrite the control."""
import argparse,json,shutil,sys,time,uuid
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
import trimesh,numpy as np
from PIL import Image,ImageDraw
from app.mesh import package_asset
from app.process_preview import ProcessJournal
from app.asset_attributes import load_paint_mesh,without_normal_map
from app.texturing import rasterize_uv
from app.reference_views import ReferenceSetSampler
from app.spare_paint import box_registration,spare_surface_votes
from app.spare_geometry import projected_spare_box


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('job',type=Path);p.add_argument('--experiment',type=Path,required=True);p.add_argument('--output',type=Path,required=True);args=p.parse_args()
    report=json.loads((args.experiment/'report.json').read_text());source=args.job
    if not report.get('applied') or report['job']!=source.name:raise ValueError('A matching completed paint experiment is required.')
    started=time.monotonic();job_id=str(uuid.uuid4());folder=ROOT/'data/models'/job_id
    shutil.copytree(source,folder,ignore=shutil.ignore_patterns('godot-asset.zip','job.json','metadata.json','quality-report.json','process.json','progress.json'))
    meta=json.loads((source/'metadata.json').read_text(encoding='utf-8'));name='Capivara · revisão experimental do estepe';meta['settings']['name']=name
    journal=ProcessJournal(folder);journal.reuse_previews(source);journal.publish(22,'Referências preservadas do controle.','references',dict(file='references/prepared-sheet.png',label='Referências preservadas',kind='image',description='As mesmas imagens, sem nova geração neural.'),origin='reused')
    journal.publish(56,'Volume e geometria reutilizados; revisão apenas da pintura.','geometry',origin='reused')
    diagnostic=folder/'diagnostics/spare-component';diagnostic.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(source/'model.glb',diagnostic/'control.glb');shutil.copyfile(args.experiment/'report.json',diagnostic/'report.json')
    canvas=Image.new('RGB',(1536,540),'#151923');draw=ImageDraw.Draw(canvas)
    for col,role in enumerate(('back_left','back','back_right')):
        image=Image.open(source/'references'/f'{role}.png').convert('RGBA');mask=np.asarray(Image.open(args.experiment/'masks'/f'{role}.png'))>128
        rgb=Image.new('RGB',image.size,'white');rgb.paste(image,mask=image.getchannel('A'));pixels=np.array(rgb);pixels[mask]=np.uint8(pixels[mask]*.55+np.array([30,190,120])*.45)
        canvas.paste(Image.fromarray(pixels),(col*512,25));draw.text((col*512+8,5),role,fill='white')
    canvas.save(diagnostic/'masks.jpg',quality=94)
    journal.publish(80,'Componente confirmado nas três vistas; regiões incertas preservadas.','parts',dict(file='diagnostics/spare-component/masks.jpg',label='Fontes do estepe',kind='image',stage='parts',description='Máscaras locais aceitas; a confiança automática não comprova identidade perfeita.'))
    validation=[]
    for level,lod in enumerate(meta['lods']):
        candidate=load_paint_mesh(args.experiment/f'component-{level}.glb');control=load_paint_mesh(source/lod['file'])
        if not np.array_equal(candidate.vertex_attributes.get('_PART_ID'),control.vertex_attributes.get('_PART_ID')):raise ValueError('Paint experiment changed existing part identities.')
        if not np.array_equal(candidate.vertices,control.vertices) or not np.array_equal(candidate.faces,control.faces) or not np.array_equal(candidate.visual.uv,control.visual.uv):raise ValueError('A paint-only candidate changed geometry or UVs.')
        shutil.copyfile(args.experiment/f'component-{level}.glb',folder/lod['file']);candidate.visual.material.baseColorTexture.save(folder/lod['texture']);lod['bytes']=(folder/lod['file']).stat().st_size
        lod['spare_component_paint']=report['lods'][level]['modes']['component'];check=candidate.copy();check.merge_vertices(merge_tex=True,merge_norm=True)
        validation.append(dict(file=lod['file'],triangles=len(candidate.faces),closed=bool(check.is_watertight),oriented=bool(check.is_winding_consistent),geometry_and_uv_identical=True))
        if not check.is_watertight or not check.is_winding_consistent:raise ValueError('Review LOD is not closed and oriented.')
        if level==0:
            normal_control=lod.get('diagnostic_models',{}).get('normal-baseline')
            if normal_control:without_normal_map(folder/lod['file'],folder/normal_control)
            parameters=report['fit']['parameters'];views={};masks={}
            for role,camera in report['cameras'].items():
                matrix=np.asarray(report['matrices'][role]);box=report['components']['views'][role][0]['box'];transform,_=box_registration(projected_spare_box(parameters,matrix),box)
                views[role]=(Image.open(source/'references'/f'{role}.png').convert('RGBA'),camera,transform@matrix);masks[role]=np.asarray(Image.open(args.experiment/'masks'/f'{role}.png'))>128
            resolution=candidate.visual.material.baseColorTexture.width;positions,normals=rasterize_uv(candidate,candidate.faces,candidate.visual.uv,np.arange(len(candidate.vertices)),resolution);occupied=positions[:,:,3]>.5
            points=positions[occupied,:3];n=normals[occupied,:3];n/=np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1e-8)
            labels,confidence=spare_surface_votes(points,n,parameters,ReferenceSetSampler(candidate,views,precise_visibility=True),masks)
            pixels=np.zeros((resolution,resolution,3),np.uint8);values=np.tile([40,125,205],(len(points),1));values[labels<0]=[255,105,25];values[labels==9]=[180,50,240];values[labels==10]=[50,200,100];pixels[occupied]=values
            image=Image.fromarray(pixels[::-1]);image.save(diagnostic/'regions.png');region=candidate.copy(include_cache=True);region.visual=trimesh.visual.TextureVisuals(uv=candidate.visual.uv.copy(),material=trimesh.visual.material.PBRMaterial(baseColorTexture=image,roughnessFactor=1,metallicFactor=0));region.export(diagnostic/'regions.glb',include_normals=True)
            lod.setdefault('diagnostic_models',{})['spare-component-regions']='diagnostics/spare-component/regions.glb';validation[-1]['component_regions']=confidence
    for role,camera in report['cameras'].items():
        if role not in meta['reference_cameras']:
            meta.setdefault('comparison_views',{})[role]=dict(file=f'references/{role}.png',camera=camera)
    meta.update(spare_component_paint=dict(experimental=True,geometry_changed=False,visual_accepted=False,control='diagnostics/spare-component/control.glb',report='diagnostics/spare-component/report.json',source_job=source.name,
        source_roles=['back','back_left','back_right'],
        limitation='Partial paint cleanup; large junction artifacts remain. This candidate is not promoted to the standard generator.'),
        geometry_reused_from=source.name,review_asset=True,quality_report='quality-report.json')
    meta['generation_seconds']=round(time.monotonic()-started,1)
    quality=dict(spare_component_paint=report,validation=validation,visual_acceptance=False,interpretation='Partial isolated candidate. Remaining seams require manual review; no claim of complete fidelity.')
    (folder/'quality-report.json').write_text(json.dumps(quality,indent=2),encoding='utf-8');(folder/'metadata.json').write_text(json.dumps(meta,indent=2,ensure_ascii=False),encoding='utf-8')
    request=json.loads((folder/'request.json').read_text(encoding='utf-8'));request['name']=name;(folder/'request.json').write_text(json.dumps(request,indent=2,ensure_ascii=False),encoding='utf-8')
    with (folder/'GODOT.md').open('a',encoding='utf-8') as file:file.write('\n\nRevisão experimental de pintura por componente: geometria e UVs preservadas. Emendas amplas ainda não resolvidas; candidato não aprovado visualmente.\n')
    journal.publish(96,'Texturas candidatas exportadas nos três LODs.','texture',dict(file='model.glb',label='Candidato parcial do estepe',kind='model',description='Compare com o controle preservado. Sem nova inferência, remodelagem ou animação.'))
    journal.publish(100,'Prévia experimental preparada; emendas amplas ainda exigem revisão.','export')
    process=json.loads((folder/'process.json').read_text(encoding='utf-8'));job=dict(id=job_id,name=name,status='completed',progress=100,message='Prévia experimental do estepe; revisão visual pendente.',metadata=meta,process=process,url='/models/'+job_id)
    (folder/'job.json').write_text(json.dumps(job,ensure_ascii=False),encoding='utf-8');package_asset(folder)
    args.output.mkdir(parents=True,exist_ok=True);(args.output/'review-job.json').write_text(json.dumps(dict(id=job_id,source=source.name,validation=validation),indent=2),encoding='utf-8');print(job_id,flush=True)


if __name__=='__main__':main()
