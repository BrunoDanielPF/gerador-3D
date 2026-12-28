"""Persist reconstruction progress and validate final local model exports."""
import json
from pathlib import Path
import struct
import time
import zipfile

RETRY_DELAYS = (0.05, 0.12, 0.25, 0.5)
REQUIRED_ASSET_FILES = ("model.glb", "model-lod1.glb", "model-lod2.glb", "collision.glb")

def retry_file_access(operation, *, sleep=time.sleep):
    for delay in RETRY_DELAYS:
        try:
            return operation()
        except PermissionError:
            sleep(delay)
    return operation()

def atomic_job_json(path, payload):
    path = Path(path)
    staged = path.with_suffix(".tmp")
    body = json.dumps(payload, ensure_ascii=False)
    def write():
        staged.write_text(body, encoding="utf-8")
        staged.replace(path)
    return retry_file_access(write)

def read_final_progress(folder):
    """A missing/locked progress snapshot must not override successful output."""
    try:
        data = json.loads((folder / "progress.json").read_text(encoding="utf-8"))
    except (FileNotFoundError, PermissionError, json.JSONDecodeError):
        return {}
    if not isinstance(data, dict):
        return {}
    # Preserve pipeline history and timing, never transient job controls.
    return {key: data[key] for key in ("process", "stages", "elapsed_seconds") if key in data}

def read_verified_export(folder):
    """Only a complete package with valid GLB headers can finish a job."""
    def validate():
        meta = json.loads((folder / "metadata.json").read_text(encoding="utf-8"))
        if not isinstance(meta, dict) or not meta:
            raise ValueError("Expected nonempty model metadata.")
        required=REQUIRED_ASSET_FILES
        if meta.get('export_mode')=='faithful':
            if meta.get('mesh_reduction_applied') is not False or len(meta.get('lods',[]))!=1 or meta['lods'][0].get('file')!='model.glb':
                raise ValueError('Invalid faithful reconstruction package contract.')
            if meta['lods'][0].get('triangles')!=meta.get('source_triangles'):
                raise ValueError('Faithful package changed the source triangle count.')
            required=('model.glb','model-high.glb','collision.glb')
        sidecars = []
        if meta.get("high_mesh") == "model-high.glb":
            if "model-high.glb" not in required:
                required += ("model-high.glb",)
            sidecars.append("metadata.json")
            for index, lod in enumerate(meta["lods"]):
                if lod.get("texture"):
                    name = "model-texture.png" if not index else f"model-lod{index}-texture.png"
                    if lod["texture"] != name:
                        raise ValueError("Unexpected texture file.")
                    sidecars.append(name)
        motion = meta.get("motion", {})
        if motion.get("accepted"):
            levels = motion.get("levels", [])
            if not levels or len(levels) != len(meta["lods"]):
                raise ValueError("Incomplete motion levels.")
            sidecars.append("motion_body.gd")
            for index, level in enumerate(levels):
                name, scene = f"motion-{index}.glb", f"motion-{index}.tscn"
                if level.get("file") != name or level.get("scene") != scene:
                    raise ValueError("Unexpected motion files.")
                required += (name,)
                sidecars.append(scene)
        with zipfile.ZipFile(folder / "godot-asset.zip") as archive:
            corrupt = archive.testzip()
            if corrupt is not None:
                raise zipfile.BadZipFile(f"Invalid CRC for {corrupt!r}.")
            for name in sidecars:
                data = (folder / name).read_bytes()
                if not data or archive.read(name) != data:
                    raise ValueError(f"Missing or stale asset: {name}")
            for name in required:
                actual = (folder / name).read_bytes()
                if len(actual) < 20:
                    raise ValueError(f"Empty or truncated GLB: {name}")
                magic, version, length = struct.unpack_from("<4sII", actual)
                if magic != b"glTF" or version != 2 or length != len(actual):
                    raise ValueError(f"Invalid GLB header: {name}")
                if archive.read(name) != actual:
                    raise ValueError(f"ZIP is not the current export: {name}")
        return meta
    return retry_file_access(validate)
