import importlib.util
import logging
import json
import os
import subprocess
import sys
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, field_validator, model_validator
from app.reference_sheet import validate_reference_roles
from app.model_job_state import atomic_job_json, read_final_progress, read_verified_export

ROOT=Path(__file__).resolve().parent.parent
DATA=ROOT/"data"
MODELS=DATA/"models"
MODELS.mkdir(parents=True,exist_ok=True)
router=APIRouter(prefix="/api/models",tags=["Reconstrução 3D"])
executor=ThreadPoolExecutor(max_workers=1)
lock=threading.RLock()
active={}
processes={}


class Reconstruction(BaseModel):
    engine: Literal['triposr','hunyuan-mini','hunyuan-mv']='triposr'
    asset_id: str
    name: str=Field(default="Meu modelo",min_length=1,max_length=80)
    triangles: int=Field(default=3000,ge=100,le=20000)
    export_mode: Literal['faithful','game']='faithful'
    resolution: Literal[96,128,192,256]=256
    size_m: float=Field(default=2.0,ge=0.05,le=100)
    flat: bool=False
    remove_bg: bool=True
    appearance: Literal['texture','vertex']='texture'
    texture_resolution: Literal[512,1024,2048]=1024
    projection_strength: float=Field(default=.95,ge=0,le=1)
    coherent_parts: bool=True
    regular_wheels: bool=False
    segmented_head: bool=False
    head_quality_cycle: bool=False
    normal_maps: bool=False
    wheel_paint: bool=False
    preserve_thin_parts: bool=False
    head_details: bool=False
    regional_projection: bool=False
    adaptive_paint: bool=False
    body_seams: bool=False
    diagonal_views: bool=False
    part_geometry: bool=False
    regional_head: bool=False
    wheel_atlas: bool=False
    frontal_owner: bool=False
    full_lod_texture: bool=False
    animated_parts: bool=False
    passenger_motion: bool=False
    preserve_topology: bool=False
    precise_visibility: bool=False
    local_paint_completion: bool=False
    reference_roles: list[str] | None = None

    @model_validator(mode='after')
    def validate_detail_options(self):
        if self.passenger_motion and not self.animated_parts:
            raise ValueError('O movimento do passageiro exige peças animadas.')
        if self.head_quality_cycle and (self.engine!='hunyuan-mv' or not self.coherent_parts or not self.segmented_head or self.appearance!='texture'):
            raise ValueError('Avaliar cabeça exige prancha multivista, textura UV e refinamento regional do rosto.')
        if self.local_paint_completion and (self.engine!='hunyuan-mv' or not self.precise_visibility):
            raise ValueError('Completar lacunas exige prancha multivista e verificação por raios.')
        if self.precise_visibility and self.engine!='hunyuan-mv':
            raise ValueError('A verificação por raios exige prancha multivista.')
        if (self.regional_head or self.wheel_atlas) and self.engine!='hunyuan-mv':
            raise ValueError('A reconstrução regional exige oito vistas.')
        if self.wheel_atlas and self.regular_wheels:
            raise ValueError('Pintura lateral exige as rodas da malha original.')
        if self.frontal_owner and (self.engine!='hunyuan-mv' or self.head_quality_cycle):
            raise ValueError('A projeção facial única exige multivista e ciclo de cabeça desativado.')
        if self.adaptive_paint and not self.regional_projection:
            raise ValueError("A nitidez adaptativa requer projeção regional.")
        if self.body_seams and not self.regional_projection:
            raise ValueError("A correção de emendas exige projeção regional.")
        if self.diagonal_views and not self.regional_projection:
            raise ValueError("A conferência das diagonais exige projeção regional.")
        if self.part_geometry and not self.head_details:
            raise ValueError("A geometria por partes requer análise de cabeça e acessórios.")
        if self.regional_projection and not self.head_details:
            raise ValueError('A projeção regional requer a análise de cabeça, roupas e acessórios.')
        if self.head_details and (self.export_mode!='game' or self.engine!='hunyuan-mv' or self.normal_maps or self.flat):
            raise ValueError('Detalhes da cabeça exigem multivista para jogos com superfície suave e sem mapa normal.')
        if self.full_lod_texture and (self.export_mode!='game' or self.engine!='hunyuan-mv'):
            raise ValueError('A textura integral dos níveis exige multivista para jogos.')
        if self.animated_parts and (self.engine!='hunyuan-mv' or self.export_mode!='game' or self.flat or self.regular_wheels or self.normal_maps):
            raise ValueError('Peças animadas exigem multivista para jogos sem faces planas, rodas substituídas ou mapas normais.')
        if self.preserve_topology and (self.export_mode!='game' or self.engine!='hunyuan-mv' or self.preserve_thin_parts or self.regular_wheels):
            raise ValueError('Preservar topologia exige modo de jogos multivista sem substituição de rodas ou proteção de acessórios.')
        if self.preserve_thin_parts and self.engine!='hunyuan-mv':
            raise ValueError('A proteção de partes finas é experimental para prancha multivista.')
        if self.normal_maps and (self.engine!='hunyuan-mv' or self.appearance!='texture' or self.flat):
            raise ValueError('Preservar relevo exige prancha multivista, textura UV e faces suaves.')
        if self.wheel_paint and (self.engine!='hunyuan-mv' or not self.regular_wheels):
            raise ValueError('Proteger pintura das rodas exige prancha multivista e correção das rodas.')
        if self.export_mode=='faithful' and (self.flat or self.regular_wheels or self.preserve_thin_parts):
            raise ValueError('Faces marcadas, correção geométrica de rodas e proteção na redução exigem otimização explícita para jogos.')
        return self

    @field_validator('reference_roles')
    @classmethod
    def check_reference_roles(cls, value):
        if value is not None:
            return list(validate_reference_roles(value))
        return value


def identifier(value):
    try:
        return str(uuid.UUID(value))
    except ValueError:
        raise HTTPException(404,"Identificador inválido.")


def save(job_id,**fields):
    with lock:
        payload={**active[job_id],**fields}
        atomic_job_json(MODELS/job_id/"job.json",payload)
        active[job_id].update(fields)


def worker(job_id):
    folder=MODELS/job_id
    try:
        with lock:
            if active[job_id].get("cancel_requested"):
                save(job_id,status="cancelled",message="Reconstrução cancelada.")
                return
            save(job_id,status="running",message="Iniciando reconstrução local…")
            log=(folder/"worker.log").open("w",encoding="utf-8")
            settings=json.loads((folder/'request.json').read_text(encoding='utf-8'))
            script='reconstruct_multiview.py' if settings.get('engine')=='hunyuan-mv' else 'reconstruct.py'
            process=subprocess.Popen([sys.executable,'-u',str(ROOT/"scripts"/script),"--job",str(folder)],
                                     cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,
                                     env={**os.environ,'PYTHONIOENCODING':'utf-8'},
                                     creationflags=subprocess.CREATE_NO_WINDOW if os.name=="nt" else 0)
            processes[job_id]=process
        try:
            while process.poll() is None:
                with lock:
                    if active[job_id].get("cancel_requested"):
                        process.terminate()
                        process.wait(timeout=15)
                        save(job_id,status="cancelled",message="Reconstrução cancelada.")
                        return
                progress=folder/"progress.json"
                if progress.exists():
                    try:
                        save(job_id,**json.loads(progress.read_text(encoding="utf-8")))
                    except (json.JSONDecodeError,PermissionError):
                        pass
                time.sleep(1)
            if active[job_id].get("cancel_requested"):
                save(job_id,status="cancelled",message="Reconstrução cancelada.")
            elif process.returncode:
                save(job_id,status="failed",message="A reconstrução falhou. Consulte worker.log na pasta desta geração para o diagnóstico.")
            else:
                meta=read_verified_export(folder)
                with lock:
                    if active[job_id].get("cancel_requested"):
                        save(job_id,status="cancelled",message="Reconstrução cancelada.")
                    else:
                        save(job_id,**read_final_progress(folder),status="completed",progress=100,
                             message="Modelo 3D pronto para revisão e exportação.",metadata=meta,url=f"/models/{job_id}")
        finally:
            log.close()
    except Exception as error:
        logging.getLogger(__name__).exception("Model job %s failed during generation or finalization",job_id)
        message=f"Não foi possível concluir a reconstrução: {type(error).__name__}."
        try:
            save(job_id,status="failed",message=message)
        except PermissionError:
            # A permanent write failure must not leave a job running forever
            # in this session or present its package as successfully persisted.
            logging.getLogger(__name__).exception("Model job %s status could not be saved",job_id)
            with lock:
                active[job_id].update(status="failed",message=message)
    finally:
        with lock:
            processes.pop(job_id,None)


@router.get("/engine")
def engine():
    return {"engine":"TripoSR", "source_available":(ROOT/"vendor"/"TripoSR"/"tsr"/"system.py").exists(),
            "dependencies_available":all(importlib.util.find_spec(m) is not None for m in ("omegaconf","trimesh","skimage","rembg","fast_simplification")),
            "format":"GLB", "target":"Godot 4", "local":True,'part_refinement_available':True,'region_refinement_available':True,
            'normal_maps_available':importlib.util.find_spec('embreex') is not None,'wheel_paint_available':True,
            'precise_visibility_available':importlib.util.find_spec('embreex') is not None,
            'local_paint_completion_available':importlib.util.find_spec('embreex') is not None,
            'head_quality_cycle_available':importlib.util.find_spec('embreex') is not None and importlib.util.find_spec('transformers') is not None,
            'topology_available':importlib.util.find_spec('pymeshlab') is not None,
            'thin_parts_available':all(importlib.util.find_spec(m) is not None for m in ('embreex','pymeshlab')),
            'hunyuan_available':(ROOT/'vendor'/'Hunyuan3D-2'/'hy3dgen').exists() and all(importlib.util.find_spec(m) is not None for m in ('torchvision','pymeshlab'))}


@router.post("",status_code=202)
def create(request: Reconstruction):
    request.asset_id=identifier(request.asset_id)
    source=DATA/"assets"/f"{request.asset_id}.png"
    if not source.exists():
        raise HTTPException(404,"Importe uma imagem antes de gerar.")
    if not engine()["source_available"] or not engine()["dependencies_available"]:
        raise HTTPException(409,"Execute instalar.ps1 para preparar o motor 3D.")
    if request.engine in ('hunyuan-mini','hunyuan-mv') and not engine()['hunyuan_available']:
        raise HTTPException(409,'Execute instalar-experimento-hunyuan.ps1 para preparar esse motor experimental.')
    if request.normal_maps and not engine().get('normal_maps_available',False):
        raise HTTPException(409,'Instale as dependências atualizadas de requirements-3d.txt e reinicie o servidor para preservar relevo.')
    if request.precise_visibility and not engine().get('precise_visibility_available',False):
        raise HTTPException(409,'Atualize requirements-3d.txt para verificar oclusão por raios.')
    if request.preserve_topology and not engine().get('topology_available',False):
        raise HTTPException(409,'Instale o PyMeshLab para preservar a topologia.')
    if request.preserve_thin_parts and not engine().get('thin_parts_available',False):
        raise HTTPException(409,'Atualize as dependências base e experimentais para proteger partes finas.')
    if request.engine=='hunyuan-mv' and (request.appearance!='texture' or not request.remove_bg):
        raise HTTPException(422,'O modo prancha usa textura UV e separação de fundo para cada vista.')
    with lock:
        if any(j["status"] in ("queued","running") for j in active.values()):
            raise HTTPException(409,"Já há um modelo sendo gerado. Aguarde ou cancele.")
        job_id=str(uuid.uuid4())
        folder=MODELS/job_id
        folder.mkdir()
        import shutil
        shutil.copyfile(source,folder/"source.png")
        (folder/"request.json").write_text(request.model_dump_json(indent=2),encoding="utf-8")
        active[job_id]={"id":job_id,"name":request.name,"status":"queued","progress":0,"message":"Na fila…"}
        save(job_id)
        executor.submit(worker,job_id)
        return active[job_id].copy()


@router.get("/{job_id}")
def get(job_id: str):
    job_id=identifier(job_id)
    with lock:
        if job_id in active:
            return active[job_id].copy()
    path=MODELS/job_id/"job.json"
    if not path.exists():
        raise HTTPException(404,"Modelo não encontrado.")
    job=json.loads(path.read_text(encoding="utf-8"))
    if job["status"] in ("queued","running"):
        job.update(status="failed",message="O servidor foi encerrado durante a geração. Gere novamente.")
    return job


@router.post("/{job_id}/cancel")
def cancel(job_id: str):
    job_id=identifier(job_id)
    with lock:
        if job_id not in active:
            raise HTTPException(404,"Geração não está ativa nesta sessão.")
        if active[job_id]["status"] in ("queued","running"):
            save(job_id,cancel_requested=True,message="Cancelando a reconstrução…")
    return get(job_id)


def shutdown():
    with lock:
        for process in processes.values():
            if process.poll() is None:
                process.terminate()
