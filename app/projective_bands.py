"""Smooth depth field with a fixed frontal projection and shared mesh coordinates."""
import numpy as np
from app.head_projection import project_pixels
from app.surface_anchors import deformation_quality


class ProjectiveBands:
    def __init__(self, matrix, eye, bounds):
        self.matrix = np.asarray(matrix, float)
        self.eye = np.asarray(eye, float)
        self.bounds = np.asarray(bounds, float)
        if (self.matrix.shape != (4, 4) or self.eye.shape != (3,)
                or self.bounds.shape != (2, 3)
                or not np.isfinite(np.r_[self.matrix.ravel(), self.eye, self.bounds.ravel()]).all()):
            raise ValueError('Finite projection, eye and source bounds required.')
        extent = self.bounds[1] - self.bounds[0]
        if np.any(extent <= 1e-7) or abs(np.r_[self.eye, 1] @ self.matrix[3]) > 1e-5:
            raise ValueError('Nondegenerate bounds and matching eye required.')
        self.extent = float(extent.max())
        self.center_depth = float(np.r_[self.bounds.mean(0), 1] @ self.matrix[3])

    def move(self, points, coefficients, strength=1.):
        points = np.asarray(points, float)
        coefficients = np.asarray(coefficients, float)
        if (points.ndim != 2 or points.shape[1] != 3 or coefficients.shape != (3,)
                or not np.isfinite(points).all() or not np.isfinite(coefficients).all()
                or np.any(np.abs(coefficients) > .35) or strength not in (.5, 1.)):
            raise ValueError('Three bounded coefficients and finite points required.')
        depth = np.c_[points, np.ones(len(points))] @ self.matrix[3]
        if np.any(depth <= 1e-6):
            raise ValueError('Surface must remain in front of camera.')
        height = (points[:, 1] - self.bounds[0, 1]) / (self.bounds[1, 1] - self.bounds[0, 1])
        bands = np.exp(-.5 * ((height[:, None] - np.array([.25, .55, .85])) / .22) ** 2)
        bands /= np.maximum(bands.sum(axis=1, keepdims=True), 1e-12)
        ground = (points[:, 1] - self.bounds[0, 1]) / self.extent
        t = np.clip((ground - .03) / .12, 0, 1)
        weight = t * t * (3 - 2 * t)
        change = (depth - self.center_depth) * (bands @ coefficients) * weight * strength
        delta = (points - self.eye) * (change / depth)[:, None]
        length = np.linalg.norm(delta, axis=1)
        delta *= np.minimum(1, self.extent * .05 / np.maximum(length, 1e-12))[:, None]
        return points + delta, weight == 0

    def deform(self, mesh, coefficients, strength=1.):
        vertices, protected = self.move(mesh.vertices, coefficients, strength)
        candidate = mesh.copy()
        candidate.vertices = vertices
        error = np.linalg.norm(project_pixels(vertices, self.matrix) - project_pixels(mesh.vertices, self.matrix), axis=1)
        return candidate, dict(coefficients=np.asarray(coefficients).tolist(), strength=strength,
            maximum_frontal_vertex_error_pixels=float(error.max()),
            ground_band_exact=bool(np.array_equal(vertices[protected], mesh.vertices[protected])),
            protected_ground_vertices=int(protected.sum()), quality=deformation_quality(mesh, candidate),
            self_intersection_certified=False)
