"""Local named-reference reconstruction worker, selected explicitly by the UI."""
import argparse,json,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
def main():
    p=argparse.ArgumentParser();p.add_argument('--job',type=Path,required=True);folder=p.parse_args().job
    settings=json.loads((folder/'request.json').read_text(encoding='utf-8'))
    from app.process_preview import ProcessJournal,reference_analysis
    journal=ProcessJournal(folder)
    progress=journal.notify
    import torch
    from app.reference_sheet import prepare_reference_sheet
    from app.geometry import generate_hunyuan,clean_fragments
    from PIL import Image
    if not torch.cuda.is_available():raise RuntimeError('CUDA indisponível.')
    started=time.monotonic();torch.cuda.reset_peak_memory_stats();references=folder/'references'
    journal.publish(5,'Separando as oito vistas e removendo fundo e legendas…','references')
    prepare_reference_sheet(folder/'source.png',references,notify=lambda role:journal.publish(10,f'Preparando referência {role}…','references'),roles=settings.get('reference_roles'))
    journal.publish(18,'Oito vistas recortadas e separadas do fundo.','references',
        dict(file='references/prepared-sheet.png',label='Referências preparadas',kind='image',description='Recortes reais usados na geração.'))
    reference_analysis(references,folder/'process')
    journal.publish(22,'Contornos e paleta das referências disponíveis para conferência.','contours',
        dict(file='process/contours-colors.png',label='Contornos e cores',kind='image',description='Verde: limite do objeto; lilás: bordas da imagem. Paleta observada. Visualização auxiliar, sem condicionamento extra da IA.'))
    plan=None
    animated=settings.get('animated_parts',False)
    if animated or any(settings.get(k) for k in ('head_details','frontal_owner','regional_head','wheel_atlas')):
        from app.semantic_generation import begin_generation
        journal.publish(24,'Procurando membros, acessórios e peças nas oito vistas…','geometry')
        plan=begin_generation(references,folder,head_details=True) if settings.get("head_details") else begin_generation(references,folder)
    images={role:Image.open(references/f'{role}.png').convert('RGBA') for role in ('front','left','back','right')}
    journal.publish(25,'Reconstruindo com frente, laterais e traseira na GPU…','geometry')
    mesh,stats=generate_hunyuan(images,settings['resolution'],8,multiview=True,notify=lambda m:journal.publish(35,m,'geometry'))
    mesh=clean_fragments(mesh)
    finish(folder,settings,journal,mesh,stats,plan,started)


def finish(folder,settings,journal,mesh,stats,plan,started,*,replay=False):
    from app.turnaround import export_turnaround
    from app.mesh import package_asset
    from app.process_preview import geometry_preview
    from app.semantic_generation import dense_plan,deliver
    progress=journal.notify
    animated=settings.get('animated_parts',False)
    references=folder/'references'
    original=mesh
    geometry_preview(original,folder/'process',settings['size_m'])
    if settings.get('regional_head') and plan is None:
        journal.publish(52,'Conferindo proporções da cabeça nas quatro diagonais…','geometry')
        from app.region_shape import refine
        obs=json.loads((folder/'observations.json').read_text())
        try:
            mesh,stats['regional_head']=refine(mesh,references,obs['views'])
        except ValueError as exc:
            stats['regional_head']=dict(applied=False,reason=str(exc))
    if (animated or settings.get('wheel_atlas')) and plan is None:
        try:
            plan=dense_plan(mesh,references,folder,settings['size_m'])
        except (ValueError,RuntimeError,ImportError) as exc:
            plan=dict(kind='review',reason=str(exc))
    if settings.get('wheel_atlas'):
        stats['wheel_plan']=plan
    journal.publish(55,'Volume reconstruído; prévia sem textura e profundidade disponíveis.','geometry',
        dict(file='process/volume-depth.png',label='Volume e profundidade',kind='image',description='Profundidade relativa calculada da malha estimada. Não é uma medição física da imagem.'))
    journal.publish(56,'Malha inicial disponível para explorar em 3D.','geometry',
        dict(file='process/volume.glb',label='Explorar volume inicial',kind='model',description='Malha reconstruída reduzida para prévia; ainda sem textura nem refinamento de partes.'))
    metadata=export_turnaround(mesh,references,folder,settings,stats,notify=progress,original=original)
    if stats.get('regional_head',{}).get('applied'):
        import trimesh, numpy as np
        from app.mesh import godot_transform
        original=original.copy()
        original.apply_transform(trimesh.transformations.rotation_matrix(np.pi/2,[1,0,0]))
        original.apply_transform(godot_transform(original,settings['size_m']))
        (folder/'model-high.glb').replace(folder/'model-regional.glb')
        original.export(folder/'model-high.glb',file_type='glb',include_normals=True)
        metadata['regional_mesh']='model-regional.glb'
    if animated:
        progress(98,'Validando pivôs e criando animações…')
        try:
            metadata['motion']=deliver(folder,metadata,plan)
        except (ValueError,RuntimeError,ImportError) as exc:
            metadata['motion']=dict(accepted=False,reason=str(exc))
        if metadata['motion']['accepted']:
            metadata['limitations']=[x for x in metadata['limitations'] if x!='No rig or animation']
            with (folder/'GODOT.md').open('a',encoding='utf8') as f:
                f.write('\nAbra motion-0.tscn para os colisores e acessórios procedurais ou use motion-0.glb apenas para o clipe Motion. Mantenha motion_body.gd junto às cenas. Os outros níveis usam os mesmos pivôs.\n')
    metadata['generation_seconds']=round(time.monotonic()-started,1)
    if replay:
        metadata['reused_master']=True
    else:
        import torch
        metadata.update(gpu=torch.cuda.get_device_name(0),peak_vram_mb=round(torch.cuda.max_memory_allocated()/1024**2))
    (folder/'metadata.json').write_text(json.dumps(metadata,indent=2,ensure_ascii=False),encoding='utf-8');package_asset(folder)
    journal.publish(100,'Modelo multivista pronto para revisão em 360 graus.','export',
        dict(file='model.glb',label='Modelo final',kind='model',description='Resultado final com textura e refinamentos aplicados.'))
    package_asset(folder)
if __name__=='__main__':
    from app.generation_lock import run_exclusive
    run_exclusive(main)
