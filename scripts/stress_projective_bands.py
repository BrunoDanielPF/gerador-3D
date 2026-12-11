"""Perturb training masks by two pixels; keep held-out masks and cameras fixed."""
import argparse
import json
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import numpy as np
import trimesh
from PIL import Image
from scipy.ndimage import binary_erosion, binary_dilation
from scripts.experiment_projective_bands import fit_bands, sha, save, TRAIN, RESERVED
from scripts.benchmark_stage_quality import CASES, ROLES
from app.projective_bands import ProjectiveBands
from app.master_benchmark import compare_geometry
from app.stage_quality import silhouette_metrics
from app.texturing import SurfaceRenderer
from app.generation_lock import run_exclusive


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--parent', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    parent_path = args.parent/'manifest.json'
    parent = json.loads(parent_path.read_text(encoding='utf-8'))
    if parent['status'] != 'completed' or not parent['source_unchanged']:
        raise ValueError('Completed parent required.')
    for name, digest in {**parent['input_sha256'], **parent['code_sha256']}.items():
        if sha(ROOT/name) != digest:
            raise ValueError('Parent source drift: ' + name)
    controls = json.loads((args.parent/'summary.json').read_text(encoding='utf-8'))
    manifest = dict(status='running', input_sha256=dict(parent['input_sha256']),
        parent_sha256=sha(parent_path), summary_sha256=sha(args.parent/'summary.json'),
        code_sha256={**parent['code_sha256'], 'scripts/stress_projective_bands.py':sha(Path(__file__))},
        perturbations=['erode_2px','dilate_2px'], strength=.5, training_roles=list(TRAIN), reserved_roles=list(RESERVED),
        perturbation_selection='Symmetric training-mask uncertainty only; no held-out tuning.',
        known_development_cases=True, applied_to_production=False, new_neural_inference=False)
    save(args.output/'manifest.json', manifest)
    results = {}
    for case, ident in CASES.items():
        source = ROOT/parent['parent']
        masters = source.parent
        mesh = trimesh.load(masters/case/'triposr-single/native-aligned.glb', force='mesh', process=False)
        control = json.loads((ROOT/'data/experiments/stage-quality-v4'/case/'report.json').read_text(encoding='utf-8'))
        matrices = {r:np.asarray(m) for r,m in control['fixed_matrices'].items()}
        refs = {r:Image.open(ROOT/'data/models'/ident/'references'/f'{r}.png').convert('RGBA') for r in ROLES}
        field = ProjectiveBands(matrices['front'], control['baseline_camera_records']['front']['position'], mesh.bounds)
        before = controls[case]['variants']['base']['metrics']
        variants = {}
        for name, operation in [('erode_2px',binary_erosion), ('dilate_2px',binary_dilation)]:
            training = {r:im.copy() for r,im in refs.items()}
            for role in TRAIN:
                alpha = operation(np.asarray(refs[role])[:,:,3]>128, iterations=2)
                training[role].putalpha(Image.fromarray(np.uint8(alpha)*255))
            coefficients, fit = fit_bands(mesh, field, matrices, training)
            candidate, geometry = field.deform(mesh, coefficients, .5)
            renderer = SurfaceRenderer(candidate, clay=True)
            metrics = {}
            try:
                for role in ROLES:
                    rgba = renderer.render(matrices[role], 512)
                    metrics[role] = silhouette_metrics(np.asarray(refs[role])[:,:,3]>128, rgba[:,:,3]>.5)
            finally:
                renderer.close()
            decision = compare_geometry(before, metrics, RESERVED)
            stable = all(metrics[r]['valid'] and metrics[r]['iou'] >= before[r]['iou']-.005
                and metrics[r]['contour_pixels'] <= before[r]['contour_pixels']*1.05 for r in ROLES)
            # Front vertex projections are invariant, with no change in front silhouette statistics.
            front_equal = all(metrics['front'][key] == before['front'][key] for key in ('iou','contour_pixels','rendered_pixels'))
            decision.update(all_eight_views_stable=stable, frontal_statistics_equal=front_equal,
                accepted=bool(decision['accepted'] and stable and front_equal
                    and geometry['maximum_frontal_vertex_error_pixels'] <= .0001
                    and geometry['ground_band_exact'] and geometry['quality']['accepted']), global_promotion=False)
            variants[name] = dict(fit=fit, geometry=geometry, metrics=metrics, decision=decision)
            print(case, name, round(decision['after']['mean_contour_pixels'],4), 'accepted',decision['accepted'], flush=True)
        results[case] = variants
        save(args.output/'summary.json', results)
    manifest.update(status='completed', source_unchanged=all(sha(ROOT/name)==digest for name,digest in manifest['input_sha256'].items()))
    save(args.output/'manifest.json', manifest)


if __name__ == '__main__':
    run_exclusive(main)
