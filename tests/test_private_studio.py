import json
from fastapi.testclient import TestClient
from PIL import Image
import io
import pytest
from private_studio.server import build, COOKIE
from private_studio.store import Store

origin = "http://127.0.0.1:8766"


@pytest.fixture
def studio(tmp_path):
    app = build(tmp_path, run_queue=False)
    with TestClient(app, base_url=origin, headers={"origin": origin}) as c:
        yield c, app.state.store


def enter(c, store, name):
    key = store.invite(name)
    assert c.post("/login", data={"key": key}).status_code == 200
    return c.cookies[COOKIE]


def upload(c):
    b = io.BytesIO()
    Image.new("RGB", (64, 64), "blue").save(b, "PNG")
    return c.post(
        "/api/assets", files={"file": ("example.png", b.getvalue(), "image/png")}
    ).json()["id"]


def create(c, p):
    return c.post("/api/models", json={"asset_id": p, "name": "<b>nome</b>"})


def test_remove_account_requires_own_key_and_no_projects(studio):
    c, s = studio
    key = s.invite("A")
    other = s.invite("B")
    foreign = s.login(other)
    session = s.login(key)
    route = "/account/delete"
    assert c.post(route, data={"key": key}).status_code == 401
    c.post("/login", data={"key": key})
    assert c.post(route, data={"key": other}).status_code == 403
    project = upload(c)
    assert c.post(route, data={"key": key}).status_code == 409
    assert s.user(session)
    assert c.post(f"/projects/{project}/delete").status_code == 200
    assert c.post(route, data={"key": key}).status_code == 200
    assert not s.user(session) and not s.login(key) and s.user(foreign)
    assert c.get("/projects").status_code == 401


def test_upload_failure_removes_partial_image(studio, monkeypatch):
    c, s = studio
    enter(c, s, "test")
    original = Image.Image.save

    def fail(image, path, *args, **kwargs):
        if isinstance(path, io.BytesIO):
            return original(image, path, *args, **kwargs)
        path.write_bytes(b"partial")
        raise OSError("disk full")

    monkeypatch.setattr(Image.Image, "save", fail)
    with pytest.raises(OSError):
        upload(c)
    assert not list((s.home / "assets").iterdir())
    assert c.get("/api/projects").json() == []


def test_access(studio):
    c, s = studio
    assert c.get("/api/projects").status_code == 401
    assert c.get("/api/models/engine").status_code == 401
    assert c.get("/studio.js").status_code == 401
    assert c.post("/login", data={"key": "x"}).status_code == 401
    assert (
        c.post(
            "/login", data={"key": "x"}, headers={"origin": "http://outside"}
        ).status_code
        == 403
    )
    assert c.get("/", headers={"host": "outside"}).status_code == 400
    token = enter(c, s, "a")
    assert "/static/viewer.js" in c.get("/studio.js").text
    p = upload(c)
    r = create(c, p)
    assert r.status_code == 202
    k = r.json()["id"]
    assert "&lt;b&gt;" in c.get("/projects").text
    assert c.get("/api/projects").json()[0]["model"] == k
    folder = s.home / "models" / k
    (folder / "process").mkdir()
    (folder / "process" / "details.json").write_text("{}")
    (folder / "model.zip").write_bytes(b"archive")
    (folder / "paint").mkdir()
    (folder / "paint" / "godot-asset.zip").write_bytes(b"variant")
    routes = [
        f"/models/{k}/paint/godot-asset.zip",
        f"/assets/{p}.png",
        f"/api/models/{k}",
        f"/models/{k}/request.json",
        f"/models/{k}/process/details.json",
        f"/models/{k}/model.zip",
    ]
    for path in routes:
        assert c.get(path).status_code == 200
        assert "no-store" in c.get(path).headers["cache-control"]
    assert c.get(f"/models/{k}/%2e%2e%2frequest.json").status_code == 404
    c.post("/logout")
    assert not s.user(token)
    for path in routes:
        assert c.get(path).status_code == 401
    enter(c, s, "b")
    for path in routes:
        assert c.get(path).status_code == 404
    assert c.get("/api/projects").json() == []
    assert create(c, p).status_code == 404
    assert c.post(f"/api/models/{k}/cancel").status_code == 404
    with s.db() as db:
        db.execute("UPDATE sessions SET expires=0")
    assert c.get("/api/projects").status_code == 401


def test_heading_advisory_only_for_owner_of_completed_job(studio):
    c, s = studio
    enter(c, s, "user")
    key = create(c, upload(c)).json()["id"]
    assert s.next() == key
    folder = s.home / "models" / key
    endpoint = "/api/models/" + key
    (folder / "metadata.json").write_text("{}")
    marker = folder / "heading-check.json"
    marker.write_text('{"state":"review"}')
    for name in ("paint", "openings", "selective"):
        (folder / name).mkdir()
        (folder / name / "godot-asset.zip").write_bytes(b"variant")
    assert "heading_review" not in c.get(endpoint).json()
    assert "selective_available" not in c.get(endpoint).json()
    assert "openings_available" not in c.get(endpoint).json()
    s.finish(key, "completed")
    assert c.get(endpoint).json()["heading_review"]
    assert c.get(endpoint).json()["selective_available"]
    selective = f"/models/{key}/selective/godot-asset.zip"
    assert c.get(selective).content == b"variant"
    assert c.get(endpoint).json()["openings_available"]
    download = f"/models/{key}/openings/godot-asset.zip"
    assert c.get(download).content == b"variant"
    marker.write_text("incomplete")
    assert "heading_review" not in c.get(endpoint).json()
    enter(c, s, "other")
    assert c.get(endpoint).status_code == 404
    assert c.get(selective).status_code == 404
    assert c.get(download).status_code == 404


def test_fifo_restart_cancel(studio):
    c, s = studio
    enter(c, s, "user")
    p = upload(c)
    a, b = [create(c, p).json()["id"] for _ in range(2)]
    assert create(c, p).status_code == 429
    assert s.next() == a
    reopened = Store(s.home)
    reopened.recover()
    assert c.get("/api/models/" + a).json()["reason"] == "restart"
    assert reopened.next() == b
    assert c.post("/api/models/" + b + "/cancel").json()["cancel_requested"]
    s.finish(b, "completed")
    assert c.get("/api/models/" + b).json()["status"] == "cancelled"
    k = create(c, p).json()["id"]
    assert c.post("/api/models/" + k + "/cancel").json()["status"] == "cancelled"
    assert s.next() is None


def test_retention_and_metrics(studio):
    c, s = studio
    token = enter(c, s, "owner")
    p = upload(c)
    job = create(c, p).json()["id"]
    route = f"/projects/{p}/delete"
    assert c.post(route).status_code == 409
    assert s.next() == job
    s.finish(job, "failed", "export")
    metrics = c.get("/api/metrics").json()
    assert metrics[0]["total"] == 1 and metrics[0]["reason"] == "export"
    assert p not in str(metrics) and job not in str(metrics)
    enter(c, s, "other")
    assert c.get("/api/metrics").json() == []
    assert c.post(route).status_code == 404
    c.cookies.clear()
    c.cookies.set(COOKIE, token)
    assert c.post(route).status_code == 200
    assert not (s.home / "models" / job).exists()
    assert not (s.home / "assets" / (p + ".png")).exists()
    assert c.get("/api/projects").json() == []


def test_cancel_real_worker_before_gpu(tmp_path, monkeypatch):
    import time
    from private_studio import queue

    # Redirect the worker to a short-lived process in this test, without loading weights.
    original = queue.subprocess.Popen
    started = queue.threading.Event()
    children = []

    def spawn(command, **kwargs):
        child = original([command[0], "-c", "import time;time.sleep(20)"], **kwargs)
        children.append(child)
        started.set()
        return child

    monkeypatch.setattr(queue.subprocess, "Popen", spawn)
    app = build(tmp_path)
    with TestClient(app, base_url=origin, headers={"origin": origin}) as c:
        enter(c, app.state.store, "a")
        key = create(c, upload(c)).json()["id"]
        assert started.wait(4)
        c.post("/api/models/" + key + "/cancel")
        for i in range(40):
            if c.get("/api/models/" + key).json()["status"] == "cancelled":
                break
            time.sleep(0.1)
        assert children[0].poll() is not None
        assert c.get("/api/models/" + key).json()["status"] == "cancelled"


def test_detail_trial_private_and_optional(studio):
    c, s = studio
    enter(c, s, "owner")
    assert c.get("/api/models/engine").json()["detail_trial_available"]
    image = upload(c)
    url = "/api/models?detail=true"
    assert c.post(url, json={"asset_id": image}).status_code == 422
    result = c.post(
        url,
        json=dict(
            asset_id=image,
            name="car",
            engine="hunyuan-mv",
            animated_parts=True,
            wheel_atlas=True,
            export_mode="game",
            appearance="texture",
            flat=False,
        ),
    )
    assert result.status_code == 202, result.text
    key = result.json()["id"]
    assert s.next() == key
    folder = s.home / "models" / key
    assert (folder / "detail-request.json").exists()
    (folder / "metadata.json").write_text("{}")
    (folder / "detail").mkdir()
    (folder / "detail/godot-asset.zip").write_bytes(b"car")
    (folder / "paint-progress.json").write_text('{"state":"detail","level":1}')
    endpoint = "/api/models/" + key
    assert "2 de 3" in c.get(endpoint).json()["message"]
    assert "detail_available" not in c.get(endpoint).json()
    s.finish(key, "completed")
    assert c.get(endpoint).json()["detail_available"]
    download = f"/models/{key}/detail/godot-asset.zip"
    assert c.get(download).content == b"car"
    enter(c, s, "other")
    assert c.get(download).status_code == 404
    assert c.get(endpoint).status_code == 404


@pytest.mark.parametrize("variant", ["parallel", "aspect"])
def test_projection_comparison_is_private_and_optional(studio, variant):
    c, s = studio
    enter(c, s, "owner")
    image = upload(c)
    url = f"/api/models?{variant}=true"
    assert c.get("/api/models/engine").json()[f"{variant}_trial_available"]
    assert c.post(url, json={"asset_id": image}).status_code == 422
    result = c.post(
        url,
        json=dict(
            asset_id=image,
            name="test",
            engine="hunyuan-mv",
            export_mode="game",
            appearance="texture",
            flat=False,
        ),
    )
    assert result.status_code == 202, result.text
    key = result.json()["id"]
    assert s.next() == key
    folder = s.home / "models" / key
    assert (folder / f"{variant}-request.json").is_file()
    (folder / "metadata.json").write_text("{}")
    (folder / variant).mkdir()
    (folder / f"{variant}/godot-asset.zip").write_bytes(b"zip")
    (folder / "paint-progress.json").write_text(
        json.dumps(dict(state=variant, level=1))
    )
    endpoint = "/api/models/" + key
    assert "2 de 3" in c.get(endpoint).json()["message"]
    assert f"{variant}_available" not in c.get(endpoint).json()
    (folder / "pose-review.png").write_bytes(b"pose")
    (folder / "eye-review.png").write_bytes(b"eyes")
    assert "eye_review" not in c.get(endpoint).json()
    s.finish(key, "completed")
    assert "eye_review" not in c.get(endpoint).json()
    assert "pose_review" not in c.get(endpoint).json()
    (folder / "pose-review.json").write_text("{}")
    pose = f"/models/{key}/pose-review.png"
    assert c.get(endpoint).json()["pose_review"]
    assert c.get(pose).content == b"pose"
    (folder / "eye-review.json").write_text("{}")
    assert c.get(endpoint).json()["eye_review"]
    (folder / "arc-review.png").write_bytes(b"arcs")
    assert "arc_review" not in c.get(endpoint).json()
    (folder / "arc-review.json").write_text("{}")
    assert c.get(endpoint).json()["arc_review"]
    arc = f"/models/{key}/arc-review.png"
    assert c.get(arc).content == b"arcs"
    assert "eye_alternative" not in c.get(endpoint).json()
    (folder/"eye-alternative.glb").write_bytes(b"proposal")
    assert c.get(endpoint).json()["eye_alternative"]
    proposal=f"/models/{key}/eye-alternative.glb"
    assert c.get(proposal).content == b"proposal"
    assert "forehead_alternative" not in c.get(endpoint).json()
    (folder/"forehead-alternative.glb").write_bytes(b"extra")
    assert c.get(endpoint).json()["forehead_alternative"]
    extra=f"/models/{key}/forehead-alternative.glb"
    assert c.get(extra).content == b"extra"
    preview = f"/models/{key}/eye-review.png"
    assert c.get(preview).content == b"eyes"
    assert c.get(endpoint).json()[f"{variant}_available"]
    download = f"/models/{key}/{variant}/godot-asset.zip"
    assert c.get(download).content == b"zip"
    enter(c, s, "other")
    assert c.get(preview).status_code == 404
    assert c.get(arc).status_code == 404
    assert c.get(extra).status_code == 404
    assert c.get(proposal).status_code==404
    assert c.get(pose).status_code == 404
    assert c.get(download).status_code == 404


@pytest.mark.parametrize("variant", ["parallel", "aspect"])
def test_projection_review_reports_only_known_reasons(studio, variant):
    c, s = studio
    enter(c, s, "owner")
    image = upload(c)
    url = f"/api/models?{variant}=true"
    assert c.get("/api/models/engine").json()[f"{variant}_trial_available"]
    assert c.post(url, json={"asset_id": image}).status_code == 422
    result = c.post(
        url,
        json=dict(
            asset_id=image,
            name="test",
            engine="hunyuan-mv",
            export_mode="game",
            appearance="texture",
            flat=False,
        ),
    )
    assert result.status_code == 202, result.text
    key = result.json()["id"]
    assert s.next() == key
    folder = s.home / "models" / key
    assert (folder / f"{variant}-request.json").is_file()
    (folder / "metadata.json").write_text("{}")
    report = folder / f"{variant}-review.json"
    endpoint = "/api/models/" + key
    s.finish(key, "completed")
    report.write_text(
        json.dumps(dict(reason="marks" if variant == "parallel" else "shape", level=1))
    )
    job = c.get(endpoint).json()
    assert not job[f"{variant}_available"]
    assert "2 de 3" in job[f"{variant}_note"]
    if variant == "parallel":
        report.write_text(json.dumps(dict(reason="eyes", level=2)))
        note = c.get(endpoint).json()["parallel_note"]
        assert "olhos" in note and "3 de 3" in note
    for invalid in (
        '{"reason":"private","level":0}',
        '{"reason":"views","level":true}',
        '{"reason":"coverage","level":3}',
        "{}",
        "broken",
    ):
        report.write_text(invalid)
        assert f"{variant}_note" not in c.get(endpoint).json()
