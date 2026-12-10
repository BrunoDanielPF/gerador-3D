import sys
import filelock
from app.generation_lock import run_exclusive


def test_cached_cli_can_wait_for_gpu_without_worker_job_flag(monkeypatch,capsys):
    calls=[]
    class Lock:
        def acquire(self,timeout=None):
            calls.append(('acquire',timeout))
            if timeout==0:raise filelock.Timeout('busy')
        def release(self):calls.append(('release',None))
    monkeypatch.setattr(filelock,'FileLock',lambda *_:Lock())
    monkeypatch.setattr(sys,'argv',['refine_turnaround_cached.py','cached-id'])
    run_exclusive(lambda:calls.append(('callback',None)))
    assert calls==[('acquire',0),('acquire',None),('callback',None),('release',None)]
    assert 'Aguardando' in capsys.readouterr().out
