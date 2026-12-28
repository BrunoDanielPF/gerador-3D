import json
import pytest
from PIL import Image
from scripts import beta_manifest as manifest, beta_run


def catalog():
    return json.loads(manifest.MANIFEST.read_text())["cases"]


def test_beta_frozen():
    rows = catalog()
    manifest.validate(rows)
    order = beta_run.ordered(rows)
    for i in range(0, 100, 5):
        assert len({r["category"] for r in order[i : i + 5]}) == 5
    assert sum(r["request"]["animated_parts"] for r in rows) == 28


@pytest.mark.parametrize("field", ["pixels", "mesh_sha256", "sheet_sha256", "id"])
def test_duplicate(field):
    rows = catalog()
    rows[1][field] = rows[0][field]
    with pytest.raises(ValueError):
        manifest.validate(rows)


def test_changed_request():
    rows = catalog()
    rows[0]["request"]["animated_parts"] = False
    with pytest.raises(ValueError):
        manifest.validate(rows)


@pytest.mark.parametrize("alpha", [0, 255])
def test_bad_view(alpha):
    with pytest.raises(ValueError, match="front"):
        manifest.pack(Image.new("RGBA", (3072, 1536), (0, 0, 0, alpha)))


def test_refuse_retry(tmp_path, monkeypatch):
    monkeypatch.setattr(beta_run, "sheet", lambda _: tmp_path / "missing.png")
    with pytest.raises(FileExistsError):
        beta_run.attempt(catalog()[0], tmp_path, None, None)


def test_visual_review_requires_every_field_and_correct_model():
    from scripts.beta_review import verdict, decisions

    row = catalog()[0]
    result = dict(
        id=row["id"], technical=True, godot=True, motion=True, model_sha256="abc"
    )
    review = dict(model_sha256="abc", views=decisions(True))
    assert verdict(row, None, review) == "pending"
    assert verdict(row, result, review) == "pending"
    for values in review["views"].values():
        for field in values:
            values[field] = True
    assert verdict(row, result, review) == "passed"
    assert verdict(row, dict(result, motion=False), review) == "failed"
    assert verdict(row, dict(result, technical=False), review) == "failed"
    assert verdict(row, dict(result, model_sha256="def"), review) == "pending"
    review["views"]["back"]["paint"] = False
    assert verdict(row, result, review) == "failed"
    del review["views"]["left"]["motion"]
    assert verdict(row, result, review) == "pending"
