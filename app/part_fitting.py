"""Fit complete solids to independently detected instances on a camera orbit."""

import itertools
import numpy as np
import trimesh
from scipy.optimize import least_squares
from .component_depth import project


def observations(views, cams):
    data = []
    for r, masks in views.items():
        for mask in masks:
            y, x = np.nonzero(mask)
            box = np.array([x.min(), y.min(), x.max() + 1, y.max() + 1], float)
            center = (box[:2] + box[2:]) / 2
            m = cams[r][1]
            ndc = (center / len(mask) - 0.5) * [2, -2]
            linear = m[:2] - ndc[:, None] * m[3]
            data.append((r, mask, box, center, linear))
    return data


def matches(obs, cams, bounds):
    used = set()
    for a, b in itertools.combinations(obs, 2):
        if a[0] == b[0]:
            continue
        eq = np.vstack([a[4], b[4]])
        p, _, _, sv = np.linalg.lstsq(eq[:, :3], -eq[:, 3], rcond=None)
        if sv.min() < sv.max() * 0.2 or (p < bounds[0]).any() or (p > bounds[1]).any():
            continue
        best = {}
        for i, (r, mask, box, center, _) in enumerate(obs):
            uv = project(p[None], cams[r][1], len(mask))[0]
            error = np.linalg.norm(uv - center) / np.linalg.norm(box[2:] - box[:2])
            if error < 0.31 and (r not in best or error < best[r][0]):
                best[r] = (error, i)
        key = tuple(sorted(i for err, i in best.values()))
        if len(key) < 3 or key in used:
            continue
        used.add(key)
        yield p, [obs[i] for i in key]


def round_parts(obj, cams, refs, groups):
    extent = obj.extents.max()
    for label in ("wheel", "ear", "nose", "eye"):
        if label not in groups:
            continue
        obs = observations(groups[label], cams)
        for center, track in matches(
            obs, cams, obj.bounds + np.array([[-1], [1]]) * 0.04 * extent
        ):
            if label == "wheel":
                axle = (
                    np.array(cams["left"][0]["position"]) - cams["right"][0]["position"]
                )
                axle /= np.linalg.norm(axle)
                t = np.linspace(0, 2 * np.pi, 49)[:-1]
                profile = np.array(
                    [
                        [0, -1],
                        [0.83, -1],
                        [0.95, -0.85],
                        [1, -0.58],
                        [1, 0.58],
                        [0.95, 0.85],
                        [0.83, 1],
                        [0, 1],
                    ]
                )
                base = trimesh.creation.revolve(profile, sections=len(t))
                base.apply_transform(trimesh.geometry.align_vectors([0, 0, 1], axle))

                def scale(q):
                    return np.full(3, q[3]) + np.abs(axle) * (q[4] - q[3])

                n = 2
            else:
                base = trimesh.creation.icosphere(subdivisions=2)

                def scale(q):
                    return q[3:]

                n = 3

            def residual(q):
                points = base.vertices * scale(q) + q[:3]
                out = []
                for r, mask, box, _, _ in track:
                    xy = project(points, cams[r][1], len(mask))
                    out.extend(np.r_[xy.min(0), xy.max(0)] - box)
                return np.array(out)

            q = least_squares(
                residual,
                np.r_[center, np.full(n, 0.06 * extent)],
                loss="soft_l1",
                f_scale=4,
                bounds=(
                    np.r_[center - 0.12 * extent, np.full(n, 0.009 * extent)],
                    np.r_[center + 0.12 * extent, np.full(n, 0.28 * extent)],
                ),
                max_nfev=28,
            ).x
            if label == "wheel" and not 0.12 < q[4] / q[3] < 0.95:
                continue
            base.vertices = base.vertices * scale(q) + q[:3]
            if label == "wheel":
                # Add sampling rings across the hub without changing the fitted contour.
                radii = np.linspace(0, 0.83, 19)
                rings = np.vstack(
                    [
                        np.column_stack((radii, -np.ones_like(radii))),
                        profile[2:-2],
                        np.column_stack((radii[::-1], np.ones_like(radii))),
                    ]
                )
                base = trimesh.creation.revolve(rings, sections=48)
                base.apply_transform(trimesh.geometry.align_vectors([0, 0, 1], axle))
                base.vertices = base.vertices * scale(q) + q[:3]
            masks = {r: mask for r, mask, *_ in track}
            if base.is_volume:
                yield label, base, masks


def paint_piece(part, masks, refs, cams):
    """Choose front-facing mask samples with a component-local fallback."""
    samples = []
    quality = []
    fallback = []
    for r, mask in masks.items():
        cam, matrix = cams[r]
        xy = project(part.vertices, matrix, len(mask))
        y0, x0 = np.nonzero(mask)
        lower = np.array([x0.min(), y0.min()])
        span = np.array([np.ptp(x0), np.ptp(y0)])
        xy = lower + (xy - xy.min(0)) * span / np.maximum(np.ptp(xy, axis=0), 1)
        x, y = xy.astype(int).clip(0, len(mask) - 1).T
        valid = mask[y, x] & ((xy >= 0) & (xy < len(mask))).all(1)
        ray = cam["position"] - part.vertices
        ray /= np.linalg.norm(ray, axis=1, keepdims=True)
        quality.append(valid * np.maximum(0, np.sum(ray * part.vertex_normals, axis=1)))
        samples.append(refs[r][y, x, :3])
        fallback.append(refs[r][mask, :3])
    best = np.argmax(quality, axis=0)
    rgb = np.array(samples)[best, np.arange(len(best))]
    rgb[np.max(quality, axis=0) < 0.18] = np.median(np.vstack(fallback), axis=0)
    part.visual.vertex_colors = rgb
