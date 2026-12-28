"""Replay production after dense reconstruction with fixed inputs and verified observations."""

from study_surface import run, ROOT, CASES, mesh, json, np, digest

models = ROOT / "data/models"
demo = models / "2b98eb71-4deb-4c60-b1b8-d095bb9f1c5c"
audit = run.parent / "audit-v1"


def meta(d):
    return json.loads((d / "metadata.json").read_text(encoding="utf8"))


def best(k):
    return run / k / "product"


from app.models3d import Reconstruction
from app.model_job_state import (
    read_final_progress,
    read_verified_export,
    atomic_job_json,
)
from app.process_preview import ProcessJournal, reference_analysis
from app.generation_lock import run_exclusive
from reconstruct_multiview import finish
import uuid, sys, time, shutil


def replay(k, regional=False, adaptive=False, body_seams=False):
    adaptive = adaptive or body_seams
    regional = regional or adaptive
    src = models / CASES[k]
    name = {"capy": "Capivara", "cat": "Gato", "fisher": "Pescador", "chest": "Baú"}[
        k
    ] + " · auditoria multivista"
    config = meta(best(k))["settings"].copy()
    config.update(
        name=name, asset_id=meta(src)["settings"]["asset_id"], animated_parts=True
    )
    if regional:
        config.update(
            regional_projection=True,
            adaptive_paint=adaptive,
            name=name.replace(
                "auditoria multivista",
                "nitidez adaptativa" if adaptive else "projeção regional",
            ),
        )
    if body_seams:
        config.update(
            body_seams=True,
            part_geometry=True,
            name=name.replace("auditoria multivista", "emendas de textura"),
        )
    settings = Reconstruction(**config).model_dump()
    folder = models / str(uuid.uuid4())
    folder.mkdir()
    print(k, folder.name, flush=True)
    (folder / "request.json").write_text(json.dumps(settings), encoding="utf8")
    shutil.copyfile(src / "source.png", folder / "source.png")
    shutil.copytree(src / "references", folder / "references")
    shutil.copyfile(best(k) / "observations.json", folder / "observations.json")
    obs = json.loads((folder / "observations.json").read_text())
    assert len(obs["sha256"]) == 8
    assert all(
        digest(folder / "references" / (r + ".png")) == h
        for r, h in obs["sha256"].items()
    )
    started = time.monotonic()
    journal = ProcessJournal(folder)
    journal.publish(
        18,
        "Oito recortes reutilizados e verificados.",
        "references",
        dict(
            file="references/prepared-sheet.png",
            label="Referências preparadas",
            kind="image",
            description="Recortes originais.",
        ),
    )
    reference_analysis(folder / "references", folder / "process")
    journal.publish(
        22,
        "Contornos e cores recalculados.",
        "contours",
        dict(
            file="process/contours-colors.png",
            label="Contornos e cores",
            kind="image",
            description="Contornos e paleta.",
        ),
    )
    journal.publish(
        35, "Mestre e observações reutilizados para isolar a exportação.", "geometry"
    )
    finish(
        folder,
        settings,
        journal,
        mesh(src, "model-high.glb"),
        dict(engine="Mestre local reutilizado", source=src.name),
        None,
        started,
        replay=True,
    )
    result = read_verified_export(folder)
    atomic_job_json(
        folder / "job.json",
        dict(
            id=folder.name,
            name=name,
            status="completed",
            progress=100,
            message="Reexportação com mestre reutilizado.",
            metadata=result,
            url="/models/" + folder.name,
            **read_final_progress(folder),
        ),
    )
    output = (
        audit.parent / ("projection-v2" if adaptive else "projection-v1")
        if regional
        else audit
    )
    if body_seams:
        output = audit.parent / "body-seams-replay"
    output.mkdir(exist_ok=True)
    (output / (k + ".txt")).write_text(folder.name)
    print(
        k, result["motion"].get("accepted"), result["motion"].get("reason"), flush=True
    )


if __name__ == "__main__":
    for key in [
        arg
        for arg in sys.argv[1:]
        if arg not in ("--regional", "--adaptive", "--body-seams")
    ] or [
        "capy",
        "cat",
        "fisher",
        "chest",
    ]:
        run_exclusive(
            lambda: replay(
                key,
                regional="--regional" in sys.argv,
                adaptive="--adaptive" in sys.argv,
                body_seams="--body-seams" in sys.argv,
            )
        )
