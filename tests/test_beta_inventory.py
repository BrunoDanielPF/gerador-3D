from types import SimpleNamespace
from importlib.metadata import PackageNotFoundError
from scripts.beta_inventory import graph, reviewed_file


def test_transitive_cycles_extras_and_conflicts():
    deps = {
        "root": ["child", "second", "skip; python_version < '2'"],
        "child": ["root", "plugin; extra == 'opt'"],
        "second": ["child[opt]>=2", "missing"],
        "plugin": [],
    }

    def lookup(name):
        if name not in deps:
            raise PackageNotFoundError(name)
        return SimpleNamespace(requires=deps[name], version="1")

    packages, parents, errors = graph([("Root", "1")], lookup)
    assert set(packages) == set(deps) | {"missing"}
    assert parents["child"] == {"root", "second"}
    assert parents["plugin"] == {"child"}
    assert len(errors) == 2
    assert any("child>=2" in s for s in errors)
    assert any("missing" in s for s in errors)


def test_modified_license_requires_review():
    class Changed:
        def __str__(self):
            return "xatlas.dist-info/licenses/LICENSE"

        def read_binary(self):
            return b"changed"

    assert reviewed_file("xatlas", SimpleNamespace(files=[Changed()])) == "Revisar"
