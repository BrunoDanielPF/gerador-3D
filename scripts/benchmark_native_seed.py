"""Paired seed sensitivity study. Keep the original pilot and its hashes intact."""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.experiment_projective_bands import sha, save

DATA = ROOT / 'data/experiments'
SOURCE = DATA / 'trellis-native-cases-v1'
OUT = DATA / 'trellis-seed42-v1'
DRIVER = ROOT / 'scripts/smoke_trellis_cpp.py'


def main():
    OUT.mkdir(exist_ok=False)
    runs = json.loads((SOURCE / 'summary.json').read_text())
    original = json.loads((SOURCE / 'manifest.json').read_text())
    if original['status'] != 'completed' or sha(SOURCE / 'cat/source-snapshot.py') != original['code_sha256']['scripts/smoke_trellis_cpp.py']:
        raise ValueError('Incomplete or altered control')
    protocol = dict(original, status='running', seed=42, existing_fisher_reused=False,
                    input_sha256={str(SOURCE / 'summary.json'): sha(SOURCE / 'summary.json')},
                    code_sha256={str(p.relative_to(ROOT)): sha(p) for p in (DRIVER, Path(__file__))})
    save(OUT / 'manifest.json', protocol)
    summary = {}
    for case in ('cat', 'chest', 'fisher', 'capy'):
        control = ROOT / runs[case]['folder']
        if sha(control / 'report.json') != runs[case]['report_sha256']:
            raise ValueError('Control drift')
        old = json.loads((control / 'report.json').read_text())
        target = OUT / case
        command = [sys.executable, str(DRIVER), '--case', case, '--attention', 'plain',
                   '--prefetch', str(DATA / 'trellis-cpp-prefetch-f16-v1/report.json'),
                   '--output', str(target), '--seed', '42']
        with (OUT / f'{case}.log').open('w') as log:
            subprocess.run(command, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, check=True)
        report = target / 'report.json'
        new = json.loads(report.read_text())
        expected = [s.replace(str(control), str(target)) for s in old['argv']]
        if expected[expected.index('--seed')+1] != '12345':
            raise ValueError('Unexpected original seed')
        expected[expected.index('--seed')+1] = '42'
        if new['argv'] != expected or new['status'] != 'completed':
            raise ValueError('Configuration drift')
        for name in ('conditioning.png', 'model_cutout.png'):
            if sha(target / name) != old['output_sha256'][name]:
                raise ValueError('Conditioning drift')
        summary[case] = dict(folder=str(target.relative_to(ROOT)), report_sha256=sha(report))
        save(OUT / 'summary.json', summary)
        print(case, new['triangles'], flush=True)
    protocol.update(status='completed', source_unchanged=sha(SOURCE / 'summary.json') == protocol['input_sha256'][str(SOURCE / 'summary.json')])
    save(OUT / 'manifest.json', protocol)


if __name__ == '__main__':
    main()
