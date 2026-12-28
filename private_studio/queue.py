"""One durable FIFO per studio, sharing the production GPU lock across modes."""

import json
import os
import subprocess
import sys
import threading
from pathlib import Path
from app.model_job_state import read_verified_export

ROOT = Path(__file__).resolve().parents[1]


def stop_process(p):
    if p.poll() is None:
        p.terminate()
        try:
            p.wait(timeout=10)
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait()


class Queue:
    def __init__(self, store):
        self.store = store
        self.stop = threading.Event()
        self.thread = threading.Thread(target=self.loop, daemon=True)

    def loop(self):
        while not self.stop.is_set():
            key = self.store.next()
            if key is None:
                self.stop.wait(0.5)
                continue
            try:
                self.generate(key)
            except Exception:
                self.store.finish(key, "failed", "internal")

    def generate(self, key):
        folder = self.store.home / "models" / key
        settings = json.loads((folder / "request.json").read_text(encoding="utf8"))
        worker = (
            "reconstruct_multiview.py"
            if settings["engine"] == "hunyuan-mv"
            else "reconstruct.py"
        )
        command = [ROOT / "scripts" / worker]
        if settings["engine"] == "hunyuan-mv" and (
            settings.get("animated_parts") or settings.get("export_mode") == "game"
        ):
            command = ["-m", "private_studio.multiview"]
        p = subprocess.Popen(
            [sys.executable, "-u", *command, "--job", folder],
            cwd=ROOT,
            env={**os.environ, "PYTHONIOENCODING": "utf-8"},
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        try:
            while p.poll() is None:
                if self.stop.wait(0.5):
                    stop_process(p)
                    self.store.finish(key, "failed", "shutdown")
                    return
                with self.store.db() as db:
                    state = db.execute(
                        "SELECT state FROM tasks WHERE id=?", (key,)
                    ).fetchone()[0]
                if state == "cancelling":
                    stop_process(p)
                    self.store.finish(key, "cancelled")
                    return
            if p.returncode:
                self.store.finish(key, "failed", "generation")
                return
            try:
                meta = read_verified_export(folder)
            except Exception:
                self.store.finish(key, "failed", "export")
                return
            self.store.finish(key, "completed", vram=meta.get("peak_vram_mb"))
        finally:
            stop_process(p)
