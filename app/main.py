import io
import json
import threading
import uuid
import zipfile
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image, UnidentifiedImageError
from pydantic import BaseModel, Field, model_validator

from . import gpu
from . import models3d
from .imaging import MOTIONS, animate, detect_elements, prepare, remove_background, save_collection

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
for directory in (DATA / "assets", DATA / "jobs"):
    directory.mkdir(parents=True, exist_ok=True)
@asynccontextmanager
async def lifespan(app):
    yield
    models3d.shutdown()


app = FastAPI(title="Forma Local", docs_url="/api/docs", lifespan=lifespan)
app.include_router(models3d.router)
executor = ThreadPoolExecutor(max_workers=1)
lock = threading.RLock()
jobs = {}


def valid_id(value: str):
    try:
        return str(uuid.UUID(value))
    except ValueError:
        raise HTTPException(404, "Identificador inválido.")


class Element(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    box: tuple[int, int, int, int]

    @model_validator(mode="after")
    def valid_box(self):
        x, y, right, bottom = self.box
        if min(x, y) < 0 or right <= x or bottom <= y:
            raise ValueError("Recorte inválido.")
        return self


class Generate(BaseModel):
    asset_id: str
    elements: list[Element] = Field(min_length=1, max_length=12)
    motions: list[Literal["idle", "sway", "jump", "pulse"]] = Field(min_length=1, max_length=4)
    mode: Literal["faithful", "gpu"] = "faithful"
    size: Literal[32, 48, 64, 96, 128] = 64
    frames: int = Field(default=8, ge=4, le=16)
    fps: int = Field(default=10, ge=1, le=30)
    colors: int = Field(default=32, ge=4, le=128)
    remove_bg: bool = True
    tolerance: int = Field(default=24, ge=0, le=100)
    prompt: str = Field(default="", max_length=800)
    seed: int = Field(default=42, ge=0, le=2**32-1)
    strength: float = Field(default=0.25, ge=0.1, le=0.55)
    fidelity: float = Field(default=0.85, ge=0.5, le=1.0)
    steps: int = Field(default=20, ge=10, le=40)


def update(job_id, **fields):
    with lock:
        jobs[job_id].update(fields)
        folder = DATA/"jobs"/job_id
        folder.mkdir(exist_ok=True)
        (folder/"job.json").write_text(json.dumps(jobs[job_id], ensure_ascii=False), encoding="utf-8")


def cancelled(job_id):
    with lock:
        return jobs[job_id].get("cancel_requested", False)


def run_job(job_id, request):
    try:
        if cancelled(job_id):
            raise InterruptedError()
        update(job_id, status="running", message="Preparando recortes e paleta…")
        with Image.open(DATA/"assets"/f"{request.asset_id}.png") as source:
            source = source.convert("RGBA")
        if request.mode == "gpu":
            update(job_id, message="Carregando IA local. No primeiro uso, baixando os pesos do modelo (vários GB)…")
            gpu.load_pipeline()
        total = len(request.elements)*len(set(request.motions))*request.frames
        done, results = 0, []
        for ei, element in enumerate(request.elements):
            crop = source.crop(element.box)
            if request.remove_bg:
                crop = remove_background(crop, request.tolerance)
            base = prepare(crop, request.size, request.colors)
            animations = {}
            for motion in dict.fromkeys(request.motions):
                frames = []
                for i in range(request.frames):
                    if cancelled(job_id):
                        raise InterruptedError()
                    frame = animate(base, motion, i, request.frames)
                    if request.mode == "gpu":
                        frame = gpu.refine(frame, f"{element.name}, {request.prompt}", request.seed,
                                           request.strength, request.steps, request.colors,
                                           lambda: cancelled(job_id), request.fidelity)
                    frames.append(frame)
                    done += 1
                    update(job_id, progress=round(done/total*100), message=f"{element.name} · {MOTIONS[motion]} · quadro {i+1}/{request.frames}")
                animations[motion] = frames
            folder = DATA/"jobs"/job_id/f"element-{ei}"
            metadata = save_collection(folder, animations, request.fps, request.model_dump())
            results.append({"name": element.name, "path": f"/outputs/{job_id}/element-{ei}", "metadata": metadata})
        # Cancellation should also win during the final export.
        if cancelled(job_id):
            raise InterruptedError()
        root = DATA/"jobs"/job_id
        with zipfile.ZipFile(root/"collection.zip", "w", zipfile.ZIP_DEFLATED) as archive:
            for result in root.glob("element-*/*"):
                if result.is_file() and result.suffix != ".zip":
                    archive.write(result, result.relative_to(root).as_posix())
            for result in root.glob("element-*/*/*.png"):
                archive.write(result, result.relative_to(root).as_posix())
            archive.writestr("collection.json", json.dumps({"elements": [{"name": r["name"], "folder": f"element-{i}"} for i, r in enumerate(results)]}, ensure_ascii=False, indent=2))
        update(job_id, status="completed", progress=100, message="Coleção pronta para exportar.", results=results, download=f"/outputs/{job_id}/collection.zip")
    except InterruptedError:
        update(job_id, status="cancelled", message="Geração cancelada.")
    except Exception as error:
        update(job_id, status="failed", message=str(error)[:1200])


@app.get("/api/hardware")
def hardware():
    return gpu.hardware()


@app.post("/api/assets")
async def upload(file: UploadFile = File(...)):
    contents = await file.read(16*1024*1024 + 1)
    if len(contents) > 16*1024*1024:
        raise HTTPException(413, "Use uma imagem de até 16 MB.")
    try:
        with Image.open(io.BytesIO(contents)) as image:
            if image.width*image.height > 24_000_000:
                raise HTTPException(413, "A imagem deve ter até 24 megapixels.")
            from PIL import ImageOps
            image = ImageOps.exif_transpose(image).convert("RGBA")
            image.thumbnail((2048, 2048))
            asset_id = str(uuid.uuid4())
            image.save(DATA/"assets"/f"{asset_id}.png")
            return {"id": asset_id, "url": f"/assets/{asset_id}.png", "width": image.width, "height": image.height}
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        raise HTTPException(400, "Não foi possível abrir a imagem. Use PNG, JPG ou WebP.")


@app.get("/api/assets/{asset_id}/elements")
def elements(asset_id: str, tolerance: int = 24):
    path = DATA/"assets"/f"{valid_id(asset_id)}.png"
    if not path.exists():
        raise HTTPException(404, "Imagem não encontrada.")
    with Image.open(path) as image:
        return {"boxes": detect_elements(image, max(0, min(tolerance, 100)))}


@app.post("/api/jobs", status_code=202)
def generate(request: Generate):
    request.asset_id = valid_id(request.asset_id)
    path = DATA/"assets"/f"{request.asset_id}.png"
    if not path.exists():
        raise HTTPException(404, "Importe uma imagem primeiro.")
    with Image.open(path) as image:
        for element in request.elements:
            if element.box[2] > image.width or element.box[3] > image.height:
                raise HTTPException(422, "O recorte ultrapassa a imagem.")
    if request.mode == "gpu" and not gpu.hardware()["cuda"]:
        raise HTTPException(409, "GPU CUDA indisponível. Execute instalar.ps1.")
    with lock:
        if any(job["status"] in ("queued", "running") for job in jobs.values()):
            raise HTTPException(409, "Já há uma geração em andamento. Aguarde ou cancele.")
        job_id = str(uuid.uuid4())
        jobs[job_id] = {"id": job_id, "status": "queued", "progress": 0, "message": "Na fila…", "results": []}
        update(job_id)
        executor.submit(run_job, job_id, request)
    return jobs[job_id].copy()


@app.get("/api/jobs/{job_id}")
def get_job(job_id: str):
    job_id = valid_id(job_id)
    with lock:
        if job_id in jobs:
            return jobs[job_id].copy()
    path = DATA/"jobs"/job_id/"job.json"
    if not path.exists():
        raise HTTPException(404, "Geração não encontrada.")
    result = json.loads(path.read_text(encoding="utf-8"))
    if result["status"] in ("running", "queued"):
        result.update(status="failed", message="O servidor foi encerrado durante esta geração. Gere novamente.")
    return result


@app.post("/api/jobs/{job_id}/cancel")
def cancel(job_id: str):
    job_id = valid_id(job_id)
    with lock:
        if job_id not in jobs:
            raise HTTPException(404, "Geração não encontrada nesta sessão.")
        if jobs[job_id]["status"] in ("queued", "running"):
            update(job_id, cancel_requested=True, message="Cancelando após a operação atual…")
    return get_job(job_id)


@app.get("/")
def home():
    return FileResponse(ROOT/"web"/"model.html")


app.mount("/static", StaticFiles(directory=ROOT/"web"), name="static")
app.mount("/assets", StaticFiles(directory=DATA/"assets"), name="assets")
app.mount("/outputs", StaticFiles(directory=DATA/"jobs"), name="outputs")
app.mount("/models", StaticFiles(directory=models3d.MODELS), name="models")
