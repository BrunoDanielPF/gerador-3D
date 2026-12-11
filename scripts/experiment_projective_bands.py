"""Fit three depth bands on cardinals; evaluate four held-out oblique views."""
import argparse
import hashlib
import json
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import numpy as np
import trimesh
from PIL import Image
from scipy.optimize import minimize
from app.projective_bands import ProjectiveBands
from app.master_benchmark import compare_geometry
from app.stage_quality import silhouette_metrics
from app.texturing import SurfaceRenderer
from app.generation_lock import run_exclusive
from scripts.benchmark_stage_quality import CASES, ROLES, board, rgba_image

TRAIN = ('left', 'back', 'right')
RESERVED = ('front_left', 'back_left', 'back_right', 'front_right')


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def save(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False), encoding='utf-8')


def fit_bands(mesh, field, matrices, references):
    proxy = mesh.simplify_quadric_decimation(face_count=8000) if len(mesh.faces) > 8000 else mesh.copy()
    normals = proxy.vertex_normals.copy()
    masks = {r: np.asarray(references[r].getchannel('A').resize((128,128), Image.Resampling.NEAREST)) > 128 for r in TRAIN}
    renderer = SurfaceRenderer(proxy, clay=True)
    def objective(parameters):
        vertices, _ = field.move(proxy.vertices, parameters)
        with renderer.ctx:
            renderer.buffer.write(np.c_[vertices, normals].astype('f4').tobytes())
        losses = []
        for role in TRAIN:
            alpha = renderer.render(matrices[role], 128)[:,:,3] > .5
            expected = masks[role]
            losses.append(1 - float((alpha & expected).sum() / max(1, (alpha | expected).sum())))
        return float(np.mean(losses) + .002 * np.sum(np.asarray(parameters)**2))
    try:
        zero = np.zeros(3)
        initial = objective(zero)
        fit = minimize(objective, zero, method='Powell', bounds=[(-.35,.35)]*3,
            options=dict(maxfev=600, maxiter=15, xtol=.001, ftol=.0001))
        parameters = fit.x if fit.fun < initial else zero
    finally:
        renderer.close()
    return parameters, dict(initial_loss=initial, final_loss=min(float(fit.fun), initial),
        evaluations=int(fit.nfev), optimizer_success=bool(fit.success), coefficients=parameters.tolist(),
        training_roles=list(TRAIN), reserved_roles=list(RESERVED), proxy_faces=len(proxy.faces))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--masters', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    parent_path = args.masters / 'manifest.json'
    parent = json.loads(parent_path.read_text(encoding='utf-8'))
    if parent['status'] != 'completed' or not parent['source_unchanged']:
        raise ValueError('Completed controls required.')
    for name, digest in {**parent['input_sha256'], **parent['code_sha256']}.items():
        if sha(ROOT / name) != digest:
            raise ValueError('Control drift: ' + name)
    manifest = dict(status='running', parent=str(parent_path), parent_sha256=sha(parent_path),
        input_sha256=dict(parent['input_sha256']),
        code_sha256={name:sha(ROOT/name) for name in ('app/projective_bands.py','scripts/experiment_projective_bands.py','app/master_benchmark.py')},
        native_engine='triposr-single', neural_conditioning=['front'], fitting_roles=list(TRAIN),
        reserved_roles=list(RESERVED), band_centers=[.25,.55,.85], sigma=.22, coefficient_bounds=[-.35,.35],
        strengths=[.5,1.], displacement_limit_fraction=.05, regularizer=.002,
        proxy_resolution=128, evaluation_resolution=512, proxy_faces=8000, max_evaluations=600,
        criteria=dict(minimum_relative_gain=.05, minimum_absolute_gain_pixels=.2,
            maximum_iou_loss_per_view=.005, maximum_contour_regression_fraction=.05,
            minimum_front_mask_iou=.9995, maximum_front_vertex_error_pixels=.0001),
        known_development_cases=True, new_neural_inference=False, applied_to_production=False,
        limitation='Height bands are not semantic parts; silhouette metrics do not certify internal detail or self-intersections.')
    save(args.output/'manifest.json', manifest)
    summary = {}
    for case, ident in CASES.items():
        out = args.output/case
        out.mkdir()
        source = args.masters/case/'triposr-single/native-aligned.glb'
        camera_path = ROOT/'data/experiments/stage-quality-v4'/case/'report.json'
        for path in (source, camera_path):
            manifest['input_sha256'][str(path)] = sha(path)
        control = json.loads(camera_path.read_text(encoding='utf-8'))
        matrices = {r:np.asarray(m) for r,m in control['fixed_matrices'].items()}
        references = {r:Image.open(ROOT/'data/models'/ident/'references'/f'{r}.png').convert('RGBA') for r in ROLES}
        mesh = trimesh.load(source, force='mesh', process=False)
        field = ProjectiveBands(matrices['front'], control['baseline_camera_records']['front']['position'], mesh.bounds)
        parameters, fit = fit_bands(mesh, field, matrices, references)
        print(case, 'fit', fit, flush=True)
        report = dict(source=ident, fit=fit, variants={}, applied_to_final_model=False)
        images, front_masks = {}, {}
        for key, strength in [('base', None), ('half', .5), ('full', 1.)]:
            candidate, geometry = (mesh.copy(), None) if strength is None else field.deform(mesh, parameters, strength)
            candidate.export(out/f'{key}.glb')
            metrics, images[key] = {}, {}
            renderer = SurfaceRenderer(candidate, clay=True)
            try:
                for role in ROLES:
                    rgba = renderer.render(matrices[role], 512)
                    metrics[role] = silhouette_metrics(np.asarray(references[role])[:,:,3]>128, rgba[:,:,3]>.5)
                    images[key][role] = rgba_image(rgba)
                    if role == 'front':
                        front_masks[key] = rgba[:,:,3]>.5
            finally:
                renderer.close()
            item = dict(metrics=metrics, geometry=geometry)
            report['variants'][key] = item
            if strength is not None:
                before = report['variants']['base']['metrics']
                decision = compare_geometry(before, metrics, RESERVED)
                stable = all(metrics[r]['valid'] and metrics[r]['iou'] >= before[r]['iou']-.005
                    and metrics[r]['contour_pixels'] <= before[r]['contour_pixels']*1.05 for r in ROLES)
                a, b = front_masks['base'], front_masks[key]
                front_iou = float((a&b).sum()/max(1,(a|b).sum()))
                projection = front_iou >= .9995 and geometry['maximum_frontal_vertex_error_pixels'] <= .0001
                decision.update(all_eight_views_stable=stable, frontal_mask_iou=front_iou,
                    frontal_projection_passed=projection, accepted=bool(decision['accepted'] and stable and projection
                    and geometry['ground_band_exact'] and geometry['quality']['accepted']), global_promotion=False)
                item['decision'] = decision
                print(case, key, 'reserved', decision['before']['mean_contour_pixels'], '->', decision['after']['mean_contour_pixels'], 'accepted', decision['accepted'], flush=True)
        report['source_unchanged'] = all(sha(ROOT/name)==digest for name,digest in control['input_sha256'].items())
        summary[case] = report
        save(out/'report.json', report)
        save(args.output/'summary.json', summary)
        board(out/'comparison.jpg', [('reference','Referencia'),('base','TripoSR: controle'),('half','Faixas 50%'),('full','Faixas 100%')],
            ('front','front_left','back_right'), images, references)
    manifest.update(status='completed', source_unchanged=all(sha(ROOT/name)==digest for name,digest in manifest['input_sha256'].items()))
    save(args.output/'manifest.json', manifest)


if __name__ == '__main__':
    run_exclusive(main)
