"""Loopback-only authenticated 3D workspace, isolated from the desktop library."""

import html
import io
import json
import re
import shutil
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Depends, File, UploadFile, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse, FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware
from filelock import FileLock
from PIL import Image, ImageOps, UnidentifiedImageError
from app import models3d, gpu
from .store import Store, TTL, HOME, digest
from .queue import Queue, ROOT

COOKIE = "forma_private"
WEB = ROOT / "web"


def page(title, body):
    return HTMLResponse(f"""<!doctype html><html lang="pt-BR"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{title} · Forma Local</title>
<link rel="stylesheet" href="/static/style.css">
<main style="max-width:720px;margin:6vh auto;padding:18px">
<p class="eyebrow">FORMA LOCAL · ESTÚDIO PRIVADO</p><h1>{title}</h1>
<section class="panel" style="padding:24px;overflow-wrap:anywhere">{body}</section></main></html>""")


def build(home=HOME, *, run_queue=True):
    store = Store(home)
    for sub in ("assets", "models"):
        (store.home / sub).mkdir(exist_ok=True)

    @asynccontextmanager
    async def lifespan(app):
        with FileLock(store.home / "worker.lock", timeout=0):
            store.recover()
            queue = Queue(store)
            if run_queue:
                queue.thread.start()
            try:
                yield
            finally:
                queue.stop.set()
                if run_queue:
                    queue.thread.join()

    app = FastAPI(lifespan=lifespan, openapi_url=None)
    app.state.store = store
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])

    @app.middleware("http")
    async def local(request: Request, call_next):
        if request.method != "GET" and request.headers.get("origin") != str(
            request.base_url
        ).rstrip("/"):
            return JSONResponse({"detail": "Origem inválida."}, 403)
        if request.headers.get("sec-fetch-site") == "cross-site":
            return JSONResponse({"detail": "Acesso externo indisponível."}, 403)
        response = await call_next(request)
        response.headers.update(
            {
                "Cache-Control": "private, no-store",
                "X-Content-Type-Options": "nosniff",
                "X-Frame-Options": "DENY",
                "Referrer-Policy": "no-referrer",
            }
        )
        return response

    def current(request: Request):
        owner = store.user(request.cookies.get(COOKIE, ""))
        if not owner:
            raise HTTPException(401, "Entre novamente.")
        return owner

    @app.post("/login")
    def login(key: str = Form(..., max_length=100)):
        token = store.login(key.strip())
        if not token:
            raise HTTPException(401, "Chave inválida.")
        response = RedirectResponse("/", 303)
        response.set_cookie(
            COOKIE, token, httponly=True, samesite="strict", max_age=TTL
        )
        return response

    @app.post("/logout")
    def logout(request: Request):
        store.logout(request.cookies.get(COOKIE, ""))
        response = RedirectResponse("/", 303)
        response.delete_cookie(COOKIE)
        response.headers["Clear-Site-Data"] = '"cache", "storage"'
        return response

    @app.get("/")
    def studio(request: Request):
        if not store.user(request.cookies.get(COOKIE, "")):
            return page(
                "Entrar",
                """<form method="post" action="/login"><label>Chave de acesso
<input type="password" name="key" required autocomplete="current-password"></label>
<button class="button" type="submit">Entrar</button></form>""",
            )
        content = (WEB / "model.html").read_text(encoding="utf8")
        return HTMLResponse(
            content.replace(
                "</header>",
                """<a class="button small" href="/projects">Projetos</a>
<form method="post" action="/logout"><button class="button small">Sair</button></form></header>""",
            ).replace("/static/model.js", "/studio.js")
        )

    @app.get("/studio.js")
    def script(owner=Depends(current)):
        # Keep the editor's last-model shortcut scoped to this account.
        from fastapi.responses import Response

        source = (WEB / "model.js").read_text(encoding="utf8")
        return Response(
            source.replace("forma-last-job", "forma-last-job-" + owner).replace(
                "from './", "from '/static/"
            ),
            media_type="text/javascript",
        )

    @app.get("/projects")
    def projects(owner=Depends(current)):
        items = ['<a href="/">Voltar ao estúdio</a>']
        previous = None
        for row in store.history(owner):
            title = html.escape(row["name"])
            if row["model"]:
                title += f""" · <a href="/?model={row["model"]}">{html.escape(row["title"])}</a> · {row["state"]}"""
            if previous != row["id"]:
                previous = row["id"]
                items.append(f"""<hr><details><summary>Excluir projeto</summary>
                    <form method="post" action="/projects/{previous}/delete"><p>Excluir a imagem, todas as tentativas e os arquivos de {html.escape(row["name"])}?</p>
                    <button class="button small">Excluir definitivamente</button></form></details>""")
            items.append("<p>" + title + "</p>")
        items.append("""<hr><details><summary>Excluir minha conta</summary>
          <p>Exclua primeiro todos os projetos. A exclusão da conta apaga o cadastro e encerra todas as sessões. Downloads e backups ficam fora dessa operação.</p>
          <form method="post" action="/account/delete">
          <label>Confirme sua chave de acesso <input type="password" name="key" required maxlength="100" autocomplete="off"></label>
          <button class="button small">Excluir conta definitivamente</button></form></details>""")
        return page("Meus projetos", "".join(items))

    @app.post("/account/delete")
    def delete_account(
        request: Request, key: str = Form(..., max_length=100), owner=Depends(current)
    ):
        with store.db() as db:
            if not db.execute(
                "SELECT 1 FROM accounts WHERE id=? AND credential=?",
                (owner, digest(key.strip())),
            ).fetchone():
                raise HTTPException(403, "Chave inválida.")
            if db.execute("SELECT 1 FROM projects WHERE owner=?", (owner,)).fetchone():
                raise HTTPException(
                    409, "Exclua seus projetos antes de remover a conta."
                )
            db.execute("DELETE FROM sessions WHERE owner=?", (owner,))
            db.execute("DELETE FROM accounts WHERE id=?", (owner,))
        return logout(request)

    @app.post("/projects/{key}/delete")
    def delete_project(key: str, owner=Depends(current)):
        with store.db() as db:
            if not db.execute(
                "SELECT 1 FROM projects WHERE id=? AND owner=?", (key, owner)
            ).fetchone():
                raise HTTPException(404)
            rows = db.execute(
                "SELECT id,state FROM tasks WHERE project=?", (key,)
            ).fetchall()
            if any(r["state"] in ("queued", "running", "cancelling") for r in rows):
                raise HTTPException(
                    409, "Cancele as tarefas pendentes antes de excluir."
                )
            for row in rows:
                folder = store.home / "models" / row["id"]
                if folder.exists():
                    shutil.rmtree(folder)
            (store.home / "assets" / (key + ".png")).unlink(missing_ok=True)
            db.execute("DELETE FROM tasks WHERE project=?", (key,))
            db.execute("DELETE FROM projects WHERE id=?", (key,))
        return RedirectResponse("/projects", 303)

    @app.get("/api/metrics")
    def metrics(owner=Depends(current)):
        with store.db() as db:
            rows = db.execute(
                """SELECT t.state, t.reason, COUNT(*) AS total,
                    ROUND(AVG(t.finished-t.started),1) AS avg_seconds, MAX(t.vram) AS peak_vram_mb
                    FROM tasks t JOIN projects p ON p.id=t.project WHERE p.owner=?
                    GROUP BY t.state,t.reason""",
                (owner,),
            )
            return [dict(r) for r in rows]

    @app.get("/api/projects")
    def history(owner=Depends(current)):
        return store.history(owner)

    @app.get("/api/hardware")
    def hardware(owner=Depends(current)):
        return gpu.hardware()

    @app.get("/api/models/engine")
    def engine(owner=Depends(current)):
        return {
            **models3d.engine(),
            "detail_trial_available": True,
            "parallel_trial_available": True,
            "aspect_trial_available": True,
        }

    @app.post("/api/assets")
    def upload(file: UploadFile = File(...), owner=Depends(current)):
        contents = file.file.read(16 * 1024**2 + 1)
        if len(contents) > 16 * 1024**2:
            raise HTTPException(413, "Limite de 16 MB.")
        key = str(uuid.uuid4())
        path = store.home / "assets" / (key + ".png")
        try:
            with Image.open(io.BytesIO(contents)) as im:
                if im.width * im.height > 24_000_000:
                    raise HTTPException(413, "Limite de 24 megapixels.")
                image = ImageOps.exif_transpose(im).convert("RGBA")
                image.thumbnail((2048, 2048))
                image.info.clear()
        except (
            UnidentifiedImageError,
            Image.DecompressionBombError,
            OSError,
            ValueError,
        ):
            raise HTTPException(400, "Imagem inválida.")
        try:
            with store.db() as db:
                if not db.execute(
                    "SELECT 1 FROM accounts WHERE id=?", (owner,)
                ).fetchone():
                    raise HTTPException(401, "Conta indisponível.")
                db.execute(
                    "INSERT INTO projects VALUES(?,?,?,?)",
                    (key, owner, (file.filename or "Projeto")[:96], time.time()),
                )
                image.save(path)
        except Exception:
            path.unlink(missing_ok=True)
            raise
        return dict(
            id=key, url=f"/assets/{key}.png", width=image.width, height=image.height
        )

    @app.get("/assets/{key}.png")
    def asset(key: str, owner=Depends(current)):
        if not store.project(owner, key):
            raise HTTPException(404)
        return FileResponse(store.home / "assets" / (key + ".png"))

    @app.post("/api/models", status_code=202)
    def create(
        request: models3d.Reconstruction,
        owner=Depends(current),
        detail: bool = False,
        parallel: bool = False,
        aspect: bool = False,
    ):
        if (parallel or aspect) and not (
            request.engine == "hunyuan-mv"
            and request.export_mode == "game"
            and not request.normal_maps
            and not request.head_quality_cycle
        ):
            raise HTTPException(
                422,
                "A comparação exige prancha no perfil de jogos sem mapas normais ou ciclo facial.",
            )
        if detail and not (
            request.engine == "hunyuan-mv"
            and request.export_mode == "game"
            and request.animated_parts
            and request.wheel_atlas
            and not request.head_quality_cycle
            and not request.normal_maps
        ):
            raise HTTPException(
                422,
                "A pintura de detalhes exige o perfil de veículo com rodas animadas.",
            )
        if request.engine == "hunyuan-mv" and (
            not request.remove_bg or request.appearance != "texture"
        ):
            raise HTTPException(422, "A prancha exige remoção de fundo e textura.")

        def prepare(key):
            folder = store.home / "models" / key
            folder.mkdir()
            shutil.copyfile(
                store.home / "assets" / (request.asset_id + ".png"),
                folder / "source.png",
            )
            (folder / "request.json").write_text(
                request.model_dump_json(), encoding="utf8"
            )
            if aspect:
                (folder / "aspect-request.json").write_text("true", encoding="utf8")
            if parallel:
                (folder / "parallel-request.json").write_text("true", encoding="utf8")
            if detail:
                (folder / "detail-request.json").write_text("true", encoding="utf8")

        try:
            key = store.reserve(owner, request.asset_id, request.name, prepare)
        except KeyError:
            raise HTTPException(404)
        except OverflowError:
            raise HTTPException(429, "Fila cheia. Aguarde uma geração terminar.")
        return status(key, owner)

    @app.get("/api/models/{key}")
    def status(key: str, owner=Depends(current)):
        task = store.task(owner, key)
        if not task:
            raise HTTPException(404)
        folder = store.home / "models" / key
        state = task["state"]
        job = dict(
            id=key, name=task["name"], status=state, progress=0, message="Na fila…"
        )
        if state in ("running", "cancelling", "completed"):
            try:
                progress = json.loads(
                    (folder / "progress.json").read_text(encoding="utf8")
                )
            except (OSError, ValueError):
                progress = {}
            job.update(
                {
                    k: progress[k]
                    for k in (
                        "progress",
                        "message",
                        "process",
                        "stages",
                        "elapsed_seconds",
                    )
                    if k in progress
                }
            )
        marker = folder / "paint-progress.json"
        if state == "running" and marker.exists():
            try:
                paint_status = json.loads(marker.read_text(encoding="utf8"))
                level = paint_status.get("level")
                if paint_status.get("state") == "aspect" and level in (0, 1, 2):
                    job.update(
                        progress=99,
                        message=f"Conferindo forma e pintura no nível {level + 1} de 3…",
                    )
                    level = None
                if paint_status.get("state") == "parallel" and level in (0, 1, 2):
                    job.update(
                        progress=99,
                        message=f"Conferindo pintura paralela e detalhes no nível {level + 1} de 3…",
                    )
                    level = None
                if paint_status.get("state") == "selective" and level in (0, 1, 2):
                    job.update(
                        progress=99,
                        message=f"Preservando áreas sensíveis da pintura no nível {level + 1} de 3…",
                    )
                    level = None
                if paint_status.get("state") == "detail" and level in (0, 1, 2):
                    job.update(
                        progress=99,
                        message=f"Protegendo traços e conferindo a pintura do nível {level + 1} de 3…",
                    )
                    level = None
                if level in (0, 1, 2):
                    job.update(
                        progress=99,
                        message=f"Conferindo a pintura nas oito vistas · nível {level + 1} de 3",
                    )
            except (OSError, ValueError):
                pass
        if state == "cancelling":
            job.update(status="running", cancel_requested=True, message="Cancelando…")
        if state == "completed":
            job.update(
                progress=100,
                url="/models/" + key,
                metadata=json.loads(
                    (folder / "metadata.json").read_text(encoding="utf8")
                ),
                message="Modelo pronto.",
            )
            if (folder / "pose-review.png").is_file() and (
                folder / "pose-review.json"
            ).is_file():
                job["pose_review"] = True
            if (folder / "eye-review.png").is_file() and (
                folder / "eye-review.json"
            ).is_file():
                job["eye_review"] = True
                if (folder / "arc-review.png").is_file() and (
                    folder / "arc-review.json"
                ).is_file():
                    job["arc_review"] = True
                    if (folder / "eye-alternative.glb").is_file():
                        job["eye_alternative"] = True
                        if (folder / "forehead-alternative.glb").is_file():
                            job["forehead_alternative"] = True
            if (folder / "paint" / "godot-asset.zip").is_file():
                job["paint_available"] = True
                if (folder / "selective" / "godot-asset.zip").is_file():
                    job["selective_available"] = True
                if (folder / "openings" / "godot-asset.zip").is_file():
                    job["openings_available"] = True
            if (folder / "aspect-request.json").exists():
                job["aspect_requested"] = True
                job["aspect_available"] = (
                    folder / "aspect" / "godot-asset.zip"
                ).is_file()
                if not job["aspect_available"]:
                    try:
                        info = json.loads(
                            (folder / "aspect-review.json").read_text(encoding="utf8")
                        )
                        reasons = {
                            "coverage": "Cobertura insuficiente",
                            "shape": "A silhueta não passou na comparação",
                            "paint": "A pintura perdeu precisão",
                            "interior": "A cor interna das rodas mudou",
                            "rig": "O ajuste ainda não atende a esta articulação",
                            "profile": "Perfil incompatível com a comparação",
                        }
                        msg = reasons[info["reason"]]
                        level = info.get("level")
                        if type(level) is int and level in (0, 1, 2):
                            msg += f" no nível {level + 1} de 3"
                        elif (
                            info["reason"] not in {"profile", "rig"} or "level" in info
                        ):
                            raise ValueError("Invalid comparison level")
                        job["aspect_note"] = msg + "."
                    except (OSError, ValueError, TypeError, KeyError):
                        pass
            if (folder / "parallel-request.json").exists():
                job["parallel_requested"] = True
                job["parallel_available"] = (
                    folder / "parallel" / "godot-asset.zip"
                ).is_file()
                if not job["parallel_available"]:
                    try:
                        info = json.loads(
                            (folder / "parallel-review.json").read_text(encoding="utf8")
                        )
                        reasons = {
                            "coverage": "Há regiões sem cobertura suficiente",
                            "views": "A comparação de cor e contornos não atingiu o mínimo nas oito vistas",
                            "marks": "A verificação de detalhes de contraste não passou",
                            "eyes": "A pintura alternativa aumentou os traços ausentes ou extras na região dos olhos",
                        }
                        if type(info["level"]) is int and info["level"] in (0, 1, 2):
                            job["parallel_note"] = (
                                f"{reasons[info['reason']]} no nível {info['level'] + 1} de 3."
                            )
                    except (OSError, ValueError, KeyError, TypeError):
                        pass
            if (folder / "detail-request.json").exists():
                job["detail_requested"] = True
                job["detail_available"] = (
                    folder / "detail" / "godot-asset.zip"
                ).is_file()
            try:
                heading = json.loads(
                    (folder / "heading-check.json").read_text(encoding="utf8")
                )
                if isinstance(heading, dict) and heading.get("state") == "review":
                    job["heading_review"] = True
            except (ValueError, OSError):
                pass
        if state == "failed":
            job.update(message="Falha durante a geração.", reason=task["reason"])
        if state == "cancelled":
            job.update(message="Geração cancelada.")
        return job

    @app.post("/api/models/{key}/cancel")
    def cancel(key: str, owner=Depends(current)):
        try:
            store.cancel(owner, key)
        except KeyError:
            raise HTTPException(404)
        return status(key, owner)

    @app.get("/models/{key}/{file:path}")
    def download(key: str, file: str, owner=Depends(current)):
        if not store.task(owner, key):
            raise HTTPException(404)
        if not all(
            re.fullmatch(r"[a-zA-Z0-9_-]+(?:\.[a-zA-Z0-9_-]+)*", p)
            for p in file.split("/")
        ):
            raise HTTPException(404)
        folder = store.home / "models" / key
        path = (folder / file).resolve()
        if (
            not path.is_relative_to(folder.resolve())
            or not path.is_file()
            or path.suffix.lower()
            not in {
                ".png",
                ".webp",
                ".jpg",
                ".glb",
                ".json",
                ".zip",
                ".md",
                ".gd",
                ".tscn",
                ".gif",
            }
        ):
            raise HTTPException(404)
        return FileResponse(path)

    app.mount("/static", StaticFiles(directory=WEB))
    return app
