"""Repair smooth paired UV cuts only after checking all reference views."""

from .head_zones import stitch
from .paint_guard import compare
from .regional_projection import assess, semantic_regions, known_cameras


def repair(mesh, refs, obs):
    material = mesh.visual.material
    original = material.baseColorTexture
    if original is None or original.mode != "RGB" or original.width != original.height:
        return dict(applied=False, reason="texture")
    candidate = None
    try:
        report = stitch(mesh, None, body=True)
        if not report["applied"]:
            return report
        candidate = material.baseColorTexture
    finally:
        material.baseColorTexture = original
    faces = {}
    try:
        scores = assess(
            mesh,
            refs,
            {"base": original, "repair": candidate},
            semantic_regions(dict(obs,adaptive_paint=True)),
            faces,
        )
        check = compare(
            scores["base"], scores["repair"], faces["base"], faces["repair"]
        )
    except ValueError:
        check = dict(accepted=False, reason="insufficient_evidence")
    check["roles"] = list(known_cameras(mesh))
    report["paint_guard"] = check
    if check["accepted"]:
        material.baseColorTexture = candidate
    else:
        report.update(applied=False, reason="paint_guard")
    return report
