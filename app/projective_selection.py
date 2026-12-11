"""Backtrack using geometry and training views only, before held-out evaluation."""
import numpy as np


def select_training_safe(mesh, field, coefficients, evaluate_training, baseline):
    roles = ('left', 'back', 'right')
    if set(baseline) != set(roles):
        raise ValueError('Exactly the three training cardinal views required.')
    trials = []
    for scale in (1., .5, .25, .125):
        candidate, geometry = field.deform(mesh, np.asarray(coefficients)*scale, .5)
        valid_geometry = (geometry['quality']['accepted'] and geometry['ground_band_exact']
            and geometry['maximum_frontal_vertex_error_pixels'] <= .0001)
        metrics = evaluate_training(candidate) if valid_geometry else None
        stable = metrics is not None and set(metrics) == set(roles) and all(
            metrics[r]['valid'] and metrics[r]['iou'] >= baseline[r]['iou']-.005
            and metrics[r]['contour_pixels'] <= baseline[r]['contour_pixels']*1.05 for r in roles)
        improved = stable and np.mean([metrics[r]['iou']-baseline[r]['iou'] for r in roles]) > 0
        trial = dict(coefficient_scale=scale, effective_strength=.5*scale, geometry=geometry,
            training_metrics=metrics, training_stable=bool(stable), training_improved=bool(improved))
        trials.append(trial)
        if valid_geometry and improved:
            return candidate, geometry, dict(selected=True, trials=trials, coefficient_scale=scale,
                effective_strength=.5*scale, selection_roles=list(roles), reserved_views_used=False)
    return mesh.copy(), None, dict(selected=False, trials=trials, coefficient_scale=0.,
        effective_strength=0., selection_roles=list(roles), reserved_views_used=False)
