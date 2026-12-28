"""Check local requirements without fetching weights or touching projects."""

import importlib.util
from pathlib import Path
import shutil


def checks():
    root = Path(__file__).resolve().parents[1]
    for dep in (
        "fastapi",
        "uvicorn",
        "filelock",
        "multipart",
        "trimesh",
        "moderngl",
        "onnxruntime",
        "transformers",
        "torch",
        "torchvision",
        "pymeshlab",
        "rembg",
        "xatlas",
    ):
        yield dep, importlib.util.find_spec(dep) is not None
    for path in (
        "vendor/TripoSR/tsr/system.py",
        "vendor/Hunyuan3D-2/hy3dgen",
        "web/vendor/three/three.module.js",
    ):
        yield path, (root / path).exists()
    try:
        import torch

        available = torch.cuda.is_available()
    except (ImportError, OSError, RuntimeError):
        available = False
    yield "CUDA", available
    yield (
        "Espaço livre de 5 GiB para trabalho",
        shutil.disk_usage(root).free >= 5 * 1024**3,
    )


if __name__ == "__main__":
    report = dict(checks())
    for item, value in report.items():
        print("OK" if value else "PENDENTE", item)
    raise SystemExit(int(not all(report.values())))
