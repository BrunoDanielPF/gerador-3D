"""Serialize GPU reconstruction workers across local server instances."""
import json,sys
from pathlib import Path

def run_exclusive(callback):
    from filelock import FileLock,Timeout
    root=Path(__file__).resolve().parent.parent
    lock=FileLock(root/'data/gpu-generation.lock')
    try:lock.acquire(timeout=0)
    except Timeout:
        if '--job' in sys.argv:
            folder=Path(sys.argv[sys.argv.index('--job')+1])
            (folder/'progress.json').write_text(json.dumps({'progress':1,'message':'Aguardando a GPU terminar outra geração local.'}),encoding='utf-8')
        else:
            print('Aguardando a GPU terminar outra geração local.',flush=True)
        lock.acquire()
    try:callback()
    finally:lock.release()
