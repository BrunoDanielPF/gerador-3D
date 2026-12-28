import json
import struct
import zipfile

import pytest
from app import model_job_state as state

def put_export(tmp_path):
    (tmp_path/"metadata.json").write_text('{"name":"test"}',encoding="utf-8")
    glb=struct.pack("<4sII",b"glTF",2,24)+struct.pack("<I4s",4,b"JSON")+b"{}  "
    with zipfile.ZipFile(tmp_path/"godot-asset.zip","w") as archive:
        for key in state.REQUIRED_ASSET_FILES:
            (tmp_path/key).write_bytes(glb)
            archive.writestr(key,glb)
    return glb

def test_atomic_job_status_retries_a_transient_replace_lock(tmp_path,monkeypatch):
    old=state.Path.replace
    attempts=[]
    def replace(path,target):
        if not attempts:
            attempts.append(True)
            raise PermissionError("simulated Windows sharing violation")
        return old(path,target)
    monkeypatch.setattr(state.Path,"replace",replace)
    path=tmp_path/"job.json"
    state.atomic_job_json(path,{"status":"completed"})
    assert json.loads(path.read_text())=={"status":"completed"}
    assert not (tmp_path/"job.tmp").exists()


@pytest.mark.parametrize("stale", [
    "motion-1.glb", "motion-0.tscn", "motion_body.gd",
    "model-lod2-texture.png", "model-high.glb", "metadata.json"
])
def test_verify_full_motion_package(tmp_path, stale):
    glb = put_export(tmp_path)
    files = {"model-high.glb": glb, "motion_body.gd": b"extends Node3D"}
    lods, levels = [], []
    for i in range(3):
        texture = "model-texture.png" if not i else f"model-lod{i}-texture.png"
        name, scene = f"motion-{i}.glb", f"motion-{i}.tscn"
        lods.append(dict(texture=texture))
        levels.append(dict(file=name, scene=scene))
        files.update({texture:b"texture", name:glb, scene:b"scene"})
    metadata = dict(high_mesh="model-high.glb", lods=lods,
                    motion=dict(accepted=True, levels=levels))
    files["metadata.json"] = json.dumps(metadata).encode()
    with zipfile.ZipFile(tmp_path/"godot-asset.zip", "a") as archive:
        for name, data in files.items():
            (tmp_path/name).write_bytes(data)
            archive.writestr(name, data)
    assert state.read_verified_export(tmp_path) == metadata
    with (tmp_path/stale).open("ab") as out:
        out.write(b" ")
    with pytest.raises(ValueError):
        state.read_verified_export(tmp_path)

def test_retry_never_turns_permanent_permission_or_other_errors_into_success():
    waits=[]
    def fail():raise PermissionError("persistent lock")
    with pytest.raises(PermissionError):state.retry_file_access(fail,sleep=waits.append)
    assert waits==list(state.RETRY_DELAYS)
    waits.clear()
    def invalid():raise ValueError("invalid archive")
    with pytest.raises(ValueError):state.retry_file_access(invalid,sleep=waits.append)
    assert not waits

def test_optional_progress_is_ignored_if_locked_or_invalid(tmp_path,monkeypatch):
    p=tmp_path/"progress.json"
    p.write_text('{"status":"running","process":{"events":[]}}',encoding="utf-8")
    assert state.read_final_progress(tmp_path)=={"process":{"events":[]}}
    def read_fail(*_,**__):raise PermissionError("locked status snapshot")
    monkeypatch.setattr(state.Path,"read_text",read_fail)
    assert state.read_final_progress(tmp_path)=={}

def test_verifies_zip_contents_and_rejects_stale_exports(tmp_path):
    glb=put_export(tmp_path)
    assert state.read_verified_export(tmp_path)=={"name":"test"}
    (tmp_path/"collision.glb").write_bytes(glb[:-1]+b"x")
    with pytest.raises(ValueError,match="not the current export"):
        state.read_verified_export(tmp_path)

def test_rejects_corrupt_zip_before_marking_complete(tmp_path):
    put_export(tmp_path)
    (tmp_path/"godot-asset.zip").write_bytes(b"bad")
    with pytest.raises(zipfile.BadZipFile):state.read_verified_export(tmp_path)


def test_worker_finishes_real_package_despite_transient_terminal_status_lock(tmp_path,monkeypatch):
    from app import models3d
    from types import SimpleNamespace
    job="test-job"
    folder=tmp_path/job
    folder.mkdir()
    put_export(folder)
    (folder/"request.json").write_text('{}',encoding="utf-8")
    progress=folder/"progress.json"
    progress.write_text('{"progress":100,"message":"done","process":{"events":[]}}',encoding="utf-8")
    monkeypatch.setattr(models3d,"MODELS",tmp_path)
    monkeypatch.setattr(models3d,"active",{job:{"id":job,"status":"queued"}})
    monkeypatch.setattr(models3d,"processes",{})
    fake=SimpleNamespace(poll=lambda:0,returncode=0)
    monkeypatch.setattr(models3d.subprocess,"Popen",lambda *a,**k:fake)
    old=state.Path.replace
    hit=[]
    def lock_once(src,dst):
        if json.loads(src.read_text(encoding="utf-8")).get("status")=="completed" and not hit:
            hit.append(True)
            raise PermissionError("simulated terminal sharing violation")
        return old(src,dst)
    monkeypatch.setattr(state.Path,"replace",lock_once)
    models3d.worker(job)
    final=json.loads((folder/"job.json").read_text(encoding="utf-8"))
    assert hit and final["status"]=="completed"
    assert final["process"]=={"events":[]}
    assert final["url"]==f"/models/{job}"
    assert models3d.active[job]==final

