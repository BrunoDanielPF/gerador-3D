"""Persist real pipeline milestones and inspection previews, never simulated progress."""
import json
import time
import uuid
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

STAGES = [('references','Referências'), ('contours','Contornos e cores'),
          ('geometry','Volume 3D'), ('alignment','Alinhamento'),
          ('parts','Refinamento'), ('texture','Texturas'), ('export','Exportação')]


def write_preview_json(path,payload):
    """Retry transient Windows reader/sync locks without disabling refinement."""
    path=Path(path);temporary=path.with_name(path.name+'.'+uuid.uuid4().hex+'.tmp')
    try:
        temporary.write_text(json.dumps(payload,ensure_ascii=False,indent=2),encoding='utf-8')
        for attempt in range(6):
            try:
                temporary.replace(path)
                return True
            except PermissionError:
                if attempt==5:break
                time.sleep(.025*2**attempt)
        print('Prévia de progresso temporariamente indisponível; processamento continua.',flush=True)
        return False
    except PermissionError:
        print('Prévia de progresso temporariamente indisponível; processamento continua.',flush=True)
        return False
    finally:
        try:temporary.unlink(missing_ok=True)
        except PermissionError:pass


class ProcessJournal:
    def __init__(self, folder, stages=STAGES):
        self.folder = Path(folder); self.started = time.monotonic()
        self.events = []; self.artifacts = []; self.stages = tuple(stages); self.stage = self.stages[0][0]; self.value = 0

    def reuse_previews(self, source):
        """Expose copied evidence explicitly as reused, without inventing execution."""
        source=Path(source)
        path=source/'process.json'
        previous=json.loads(path.read_text(encoding='utf-8')) if path.is_file() else {}
        known={stage for stage,_ in self.stages}
        artifacts=list(previous.get('artifacts',[]))+[
            dict(file='process/contours-colors.png',kind='image',label='Contornos e cores preservados',stage='contours',description='Bordas e paleta observadas na geração anterior; análise reutilizada.'),
            dict(file='process/volume.glb',kind='model',label='Volume sem textura preservado',stage='geometry',description='Prévia real da superfície reconstruída anteriormente, sem pintura.'),
            dict(file='process/volume-depth.png',kind='image',label='Volume e profundidade preservados',stage='geometry',description='Volume e profundidade relativa registrados na geração anterior.')]
        stages=set()
        for artifact in artifacts:
            relative=Path(artifact['file'])
            if relative.is_absolute() or '..' in relative.parts:continue
            if not (source/relative).is_file() or not (self.folder/relative).is_file():continue
            item=dict(artifact,origin='reused',source_job=source.name)
            if not item.get('stage'):
                name=relative.as_posix()
                item['stage']=('references' if name in ('reference.png','references/prepared-sheet.png') else
                    'contours' if name=='process/contours-colors.png' else
                    'geometry' if name.startswith('process/volume') else
                    'alignment' if name.startswith('diagnostics/anchors/') else
                    'parts' if name.startswith(('diagnostics/regions/','diagnostics/parts/','diagnostics/wheel-paint')) else
                    'texture' if name=='model.glb' else None)
            self.artifacts=[a for a in self.artifacts if a['file']!=item['file']]
            self.artifacts.append(item)
            if item.get('stage') in known:stages.add(item['stage'])
        stages.update(e['stage'] for e in previous.get('events',[]) if e.get('stage') in known)
        for stage,label in self.stages:
            if stage in stages:
                self.events.append(dict(stage=stage,message=label+': registros da geração anterior preservados.',origin='reused',source_job=source.name))

    def publish(self, value, message, stage=None, artifact=None, *, origin=None):
        if stage is not None and stage not in {key for key,_ in self.stages}:
            raise ValueError('Unknown pipeline stage: '+stage)
        self.value = max(self.value, min(100, value))
        if stage: self.stage = stage
        if artifact and artifact not in self.artifacts:
            if not (self.folder / artifact['file']).is_file():
                raise FileNotFoundError(artifact['file'])
            self.artifacts.append(artifact)
        event = dict(stage=self.stage, message=message, seconds=round(time.monotonic()-self.started,1))
        if origin:event['origin']=origin
        if not self.events or self.events[-1]['message'] != message: self.events.append(event)
        payload = dict(progress=self.value, message=message, process=dict(stage=self.stage,
            stages=[dict(id=k,label=v) for k,v in self.stages], events=self.events,
            artifacts=self.artifacts, elapsed_seconds=event['seconds']))
        write_preview_json(self.folder/'progress.json',payload)
        write_preview_json(self.folder/'process.json',payload['process'])
        print(self.value, message, flush=True)

    def notify(self, value, message):
        stage = 'alignment' if value < 78 else 'parts' if value < 80 else 'texture' if value < 96 else 'export'
        available=[dict(file='diagnostics/wheel-paint/wheel-masks.png',label='Máscaras das rodas',kind='image',description='Hipóteses por roda nas referências laterais; delimitam quais pixels podem pintar cada roda.'),
                   dict(file='diagnostics/head-quality/comparison.jpg',label='Cabeça · forma e pintura avaliadas',kind='image',stage='parts',description='Referência, mestre cinza, LOD cinza, pintura anterior e tentativa local. Consulte o relatório: uma tentativa exibida pode ter sido recusada.'),
                   dict(file='diagnostics/wheel-paint-sources.glb',label='Origem da pintura das rodas',kind='model',description='Verde: amostra lateral aceita. Laranja: cor estimada na região sem referência válida. Cinza: outras peças.'),
                   dict(file='diagnostics/parts/parts.png',label='Partes detectadas',kind='image',description='Hipóteses do detector local. Caixas não são máscaras exatas.'),
                   dict(file='diagnostics/regions/region-masks.png',label='Regiões do rosto',kind='image',description='Verde: região estimada da cabeça. Máscaras e traços passam por verificações antes de alterar a projeção.'),
                   dict(file='diagnostics/anchors/anchor-reprojection.png',label='Traços e superfície',kind='image',description='Verde: traço observado. Rosa: ponto na superfície. Azul, quando disponível: previsão pelas outras duas vistas. As distâncias mostram desacordo; esta análise não altera a geometria.'),
                   dict(file='diagnostics/anchors/joint-calibration.png',label='Calibração cruzada',kind='image',description='Contornos: verde observado, rosa anterior, azul candidato. Olhos e narinas são alternados entre ajuste e verificação. Candidato de análise; a projeção do modelo é preservada.'),
                   dict(file='diagnostics/anchors/angular-calibration.png',label='Teste dos ângulos',kind='image',description='Contornos renderizados novamente: verde observado, rosa anterior, azul candidato angular. A análise verifica olhos e narinas separadamente; candidatos reprovados não alteram o modelo.'),
                   dict(file='model.glb',label='Primeiro modelo texturizado',kind='model',description='LOD principal já exportado; outros níveis e colisão podem estar em processamento.')]
        for artifact in available:
            if (self.folder/artifact['file']).is_file() and not any(a['file']==artifact['file'] for a in self.artifacts):
                self.artifacts.append(artifact)
        self.publish(value,message,stage)


def reference_analysis(references, output):
    """Display alpha outlines, observed image edges and measured palette for inspection.

    These edge maps explain the input; they are not extra neural conditioning.
    """
    import cv2
    output=Path(output); output.mkdir(exist_ok=True)
    roles=('front','left','back','right');canvas=Image.new('RGB',(1024,560),'#151923')
    draw=ImageDraw.Draw(canvas)
    for i,role in enumerate(roles):
        rgba=np.array(Image.open(Path(references)/f'{role}.png').convert('RGBA'))
        alpha=rgba[:,:,3]>128
        edge=cv2.Canny(rgba[:,:,:3],90,180)>0
        outline=cv2.morphologyEx(alpha.astype('uint8'),cv2.MORPH_GRADIENT,np.ones((3,3),np.uint8))>0
        pixels=np.full((512,512,3),[21,25,35],dtype=np.uint8)
        pixels[edge&alpha]=[173,150,230];pixels[outline]=[186,241,109]
        canvas.paste(Image.fromarray(pixels).resize((256,256)),(256*i,24));draw.text((256*i+8,8),role,fill='white')
        foreground=rgba[alpha,:3]
        if len(foreground):
            colors=Image.fromarray(foreground.reshape(1,-1,3)).quantize(colors=8)
            palette=colors.getpalette(); counts=sorted(colors.getcolors(),reverse=True)
            for j,(_,index) in enumerate(counts[:8]):
                draw.rectangle((i*256+j*32,286,i*256+(j+1)*32-1,310),fill=tuple(palette[index*3:index*3+3]))
        preview=Image.fromarray(rgba).resize((240,240));canvas.paste(preview,(i*256+8,315),preview)
    canvas.save(output/'contours-colors.png')


def geometry_preview(mesh_y_up, output, size_m):
    """Real reconstructed surface, relative camera-axis depth, and an orbitable draft."""
    import trimesh
    from app.mesh import normalize_for_godot
    from app.texturing import SurfaceRenderer,camera_matrices
    output=Path(output);output.mkdir(exist_ok=True)
    mesh=mesh_y_up.copy();mesh.apply_transform(trimesh.transformations.rotation_matrix(np.pi/2,[1,0,0]))
    mesh=normalize_for_godot(mesh,size_m)
    mesh=mesh.simplify_quadric_decimation(face_count=12000) if len(mesh.faces)>12000 else mesh
    mesh.visual.vertex_colors=[177,190,210,255];mesh.export(output/'volume.glb')
    mesh.apply_transform(trimesh.transformations.rotation_matrix(np.pi/2,[1,0,0]))
    center=mesh.bounds.mean(axis=0);extent=float(mesh.extents.max())
    canvas=Image.new('RGB',(1024,286),'#151923');draw=ImageDraw.Draw(canvas)
    renderer=SurfaceRenderer(mesh,clay=True)
    try:
        for i,azimuth in enumerate((315,45)):
            matrix,eye,_=camera_matrices([azimuth,12,extent*2.5,0,0],center)
            color=renderer.render(matrix,512);positions=renderer.render(matrix,512,positions=True)
            valid=positions[:,:,3]>.5
            # Camera-axis distance, not distance to an arbitrary world origin.
            direction=(center-eye)/np.linalg.norm(center-eye)
            depth=(positions[:,:,:3]-eye)@direction
            pixels=np.zeros((512,512,4),np.uint8);pixels[:,:,3]=valid*255
            if valid.any():
                lo,hi=np.percentile(depth[valid],[1,99]);near=1-np.clip((depth-lo)/max(hi-lo,1e-8),0,1)
                pixels[:,:,:3]=np.uint8(np.stack([near*.7+.15,near*.6+.15,1-near*.5],axis=-1)*255)
            x=i*512; clay=Image.fromarray(np.uint8(np.clip(color,0,1)*255)).resize((256,256))
            depth_image=Image.fromarray(pixels).resize((256,256))
            canvas.paste(clay,(x,30),clay);canvas.paste(depth_image,(x+256,30),depth_image)
            draw.text((x+8,8),'Volume sem textura | Profundidade relativa',fill='white')
    finally:renderer.close()
    canvas.save(output/'volume-depth.png')
