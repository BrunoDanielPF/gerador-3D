"""Record declared package metadata. Does not grant distribution clearance."""

import importlib.metadata as metadata
import hashlib
import re
from collections import defaultdict, deque
from packaging.requirements import Requirement
from packaging.utils import canonicalize_name
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# Reviewed files from the installed wheels. Changes require a fresh review.
REVIEWED = {
    "embreex": (
        "8c7290aa341e04b1144400b11ab6a19645ea816d4843e685d4e179cafbe1e0f0",
        "BSD-2-Clause",
    ),
    "xatlas": (
        "42748bf52af17692c091202a3b584a84037536bbf0c421fc8531e0693567dcf3",
        "MIT",
    ),
}


def reviewed_file(package, dist):
    if package in REVIEWED:
        digest, license_name = REVIEWED[package]
        for f in dist.files or ():
            if (
                str(f).endswith(".dist-info/licenses/LICENSE")
                and hashlib.sha256(f.read_binary()).hexdigest() == digest
            ):
                return license_name + " (arquivo conferido)"
    return "Revisar"


def inventory():
    for name in ["requirements-lock.txt", "requirements-hunyuan.txt"]:
        for line in (ROOT / name).read_text(encoding="utf8").splitlines():
            if "==" in line and not line.startswith("#"):
                yield line.split("==", 1)
    yield "torchvision", "0.23.0"


def graph(roots, lookup=metadata.distribution):
    pending = deque(
        (Requirement(f"{name}=={pin}"), "instalador") for name, pin in roots
    )
    visited = set()
    packages = {}
    parents = defaultdict(set)
    errors = set()
    while pending:
        req, parent = pending.popleft()
        name = canonicalize_name(req.name)
        parents[name].add(parent)
        if name not in packages:
            try:
                packages[name] = lookup(name)
            except metadata.PackageNotFoundError:
                packages[name] = None
        dist = packages[name]
        if not dist:
            errors.add(f"{parent} requer {name} ausente")
            continue
        if not req.specifier.contains(dist.version, prereleases=True):
            errors.add(
                f"{parent} requer {name}{req.specifier}, instalado {dist.version}"
            )
        for extra in sorted({""} | req.extras):
            if (name, extra) in visited:
                continue
            visited.add((name, extra))
            for raw in dist.requires or []:
                child = Requirement(raw)
                if child.marker is None or child.marker.evaluate({"extra": extra}):
                    pending.append((child, name))
    return packages, parents, sorted(errors)


def report():
    pins = {canonicalize_name(name): pin for name, pin in inventory()}
    packages, parents, errors = graph(pins.items())
    yield "# Metadados declarados das dependências Python"
    yield ""
    yield f"Ambiente local com {len(pins)} pacotes fixados e {len(packages) - len(pins)} dependências adicionais alcançadas pelos metadados de instalação. A análise segue os marcadores da plataforma e os extras solicitados. Componentes nativos incorporados e downloads em execução exigem conferência separada."
    yield ""
    yield f"Conflitos ou ausências detectados no grafo de dependências Python — {len(errors)}."
    for error in errors:
        yield "- " + error
    yield ""
    yield "| Pacote | Solicitado | Instalado | Declaração | Origem |"
    yield "|---|---|---|---|---|"
    for package, dist in sorted(packages.items()):
        pin = pins.get(package, "indireto")
        origin = (
            "instalador" if package in pins else ", ".join(sorted(parents[package]))
        )
        if dist:
            meta = dist.metadata
            declared = meta.get("License-Expression") or meta.get("License", "")
            if not declared or not re.fullmatch(
                r"[a-zA-Z0-9._ (),+/-]{1,90}", declared
            ):
                declared = ", ".join(
                    c.split(" :: ")[-1]
                    for c in meta.get_all("Classifier", [])
                    if c.startswith("License ::") and not c.endswith("Approved")
                )
            yield f"| {package} | {pin} | {dist.version} | {declared or reviewed_file(package, dist)} | {origin} |"
        else:
            yield f"| {package} | {pin} | Ausente | Revisar | {origin} |"


if __name__ == "__main__":
    (ROOT / "docs/INVENTARIO-PYTHON.md").write_text(
        "\n".join(report()) + "\n", encoding="utf8"
    )
