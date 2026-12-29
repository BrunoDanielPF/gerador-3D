from scripts.beta_media import inventory, pending


def test_media_review_bound_to_content_and_path(tmp_path, monkeypatch):
    (tmp_path / "README.md").write_text("![image](a.png)")
    monkeypatch.setattr(
        "scripts.beta_media.subprocess.check_output",
        lambda *a, **kw: b"a.png\x00b.GIF\x00ignore.txt\x00",
    )
    for name in ["a.png", "b.GIF"]:
        (tmp_path / name).write_bytes(b"test")
    rows = inventory(tmp_path)
    assert [r["readme"] for r in rows] == [True, False]
    evidence = dict(
        sha256=rows[0]["sha256"], terms="terms", source="source", approval=" "
    )
    assert pending(rows, {"a.png": evidence}) == ["a.png", "b.GIF"]
    evidence["approval"] = "review"
    assert pending(rows, {"a.png": evidence}) == ["b.GIF"]
    (tmp_path / "a.png").write_bytes(b"updated")
    assert pending(inventory(tmp_path), {"a.png": evidence}) == ["a.png", "b.GIF"]
