import io
import json
import time
import zipfile

from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

from app import main
from app.imaging import animate, detect_elements, prepare, remove_background


def reference():
    image = Image.new("RGBA", (160, 128), "white")
    draw = ImageDraw.Draw(image)
    draw.rectangle((20, 25, 55, 90), fill="#ab75dd")
    draw.rectangle((100, 60, 125, 90), fill="#9be876")
    # Interior white details must survive background removal.
    draw.rectangle((30, 40, 40, 50), fill="white")
    return image


def test_border_removal_preserves_interior_and_detects_two_elements():
    source = reference()
    result = remove_background(source, 10)
    assert result.getpixel((0, 0))[3] == 0
    assert result.getpixel((35, 45)) == (255, 255, 255, 255)
    boxes = detect_elements(source, 10)
    assert len(boxes) == 2
    assert boxes[0][0] <= 20 and boxes[0][2] >= 56


def test_authored_alpha_and_motion_bounds():
    image = Image.new("RGBA", (20, 30))
    ImageDraw.Draw(image).rectangle((4, 2, 16, 28), fill="#9be876")
    assert remove_background(image, 100).tobytes() == image.tobytes()
    base = prepare(image, 64, 16)
    for motion in ("idle", "sway", "jump", "pulse"):
        frames = [animate(base, motion, i, 8) for i in range(8)]
        assert all(f.size == (64, 64) and f.getbbox() for f in frames)
        assert len({f.tobytes() for f in frames}) > 1
    assert animate(base, "jump", 0, 8).tobytes() == animate(base, "jump", 7, 8).tobytes()


def test_full_collection_export_and_invalid_requests(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "DATA", tmp_path)
    (tmp_path/"assets").mkdir()
    (tmp_path/"jobs").mkdir()
    client = TestClient(main.app)
    data = io.BytesIO()
    reference().save(data, "PNG")
    asset = client.post("/api/assets", files={"file": ("source.png", data.getvalue(), "image/png")}).json()
    assert len(client.get(f'/api/assets/{asset["id"]}/elements').json()["boxes"]) == 2
    request = {"asset_id": asset["id"], "elements": [{"name": "Hero", "box": [15,20,60,95]}, {"name": "Slime", "box": [95,55,130,95]}], "motions": ["idle", "jump"], "frames": 4, "size": 32}
    response = client.post("/api/jobs", json=request)
    assert response.status_code == 202
    job_id = response.json()["id"]
    deadline = time.monotonic()+15
    while time.monotonic() < deadline:
        job = client.get(f"/api/jobs/{job_id}").json()
        if job["status"] in ("completed", "failed"):
            break
        time.sleep(.05)
    assert job["status"] == "completed", job
    assert len(job["results"]) == 2
    with zipfile.ZipFile(tmp_path/"jobs"/job_id/"collection.zip") as archive:
        assert {"collection.json", "element-0/idle/000.png", "element-1/metadata.json"} <= set(archive.namelist())
    for i in range(2):
        folder = tmp_path/"jobs"/job_id/f"element-{i}"
        sheet = Image.open(folder/"spritesheet.png")
        assert sheet.size == (128, 64) and sheet.mode == "RGBA"
        meta = json.loads((folder/"metadata.json").read_text(encoding="utf-8"))
        assert len(meta["animations"]["jump"]["frames"]) == 4
        assert meta["animations"]["jump"]["loop"] is False
        with zipfile.ZipFile(folder/"collection.zip") as archive:
            assert {"spritesheet.png", "metadata.json", "idle/000.png", "jump/003.png"} <= set(archive.namelist())
            assert len([n for n in archive.namelist() if n.endswith(".png")]) == 9
    request["elements"][0]["box"] = [0,0,9000,9000]
    assert client.post("/api/jobs", json=request).status_code == 422
    assert client.get("/api/jobs/not-a-uuid").status_code == 404
    assert client.post("/api/assets", files={"file": ("bad.png", b"not an image")}).status_code == 400


def test_gpu_error_is_reported_without_fake_success(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "DATA", tmp_path)
    (tmp_path/"assets").mkdir()
    (tmp_path/"jobs").mkdir()
    source_id = "6a566386-4556-4e6b-bc68-350e57131881"
    reference().save(tmp_path/"assets"/f"{source_id}.png")
    monkeypatch.setattr(main.gpu, "load_pipeline", lambda: (_ for _ in ()).throw(RuntimeError("Modelo indisponível")))
    job_id = "9ae0bb3e-d648-44ef-a7ee-86589b64ce78"
    main.jobs[job_id] = {"id": job_id, "status": "queued", "results": []}
    request = main.Generate(asset_id=source_id, elements=[main.Element(name="Hero",box=(0,0,160,128))], motions=["idle"],mode="gpu")
    main.run_job(job_id, request)
    assert main.jobs[job_id]["status"] == "failed"
    assert main.jobs[job_id]["message"] == "Modelo indisponível"
    assert main.jobs[job_id]["results"] == []
