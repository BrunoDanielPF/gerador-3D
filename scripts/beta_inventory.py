"""Record declared package metadata. Does not grant distribution clearance."""

import importlib.metadata as metadata
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def inventory():
    for name in ["requirements-lock.txt", "requirements-hunyuan.txt"]:
        for line in (ROOT / name).read_text(encoding="utf8").splitlines():
            if "==" in line and not line.startswith("#"):
                yield line.split("==", 1)
    yield "torchvision", "0.23.0"


def report():
    yield "# Metadados declarados das dependências Python"
    yield ""
    yield "Conferência dos pacotes fixados pelos instaladores e das versões locais. A coluna de licença transcreve campos curtos dos metadados ou indica revisão manual. A conferência de termos, pesos e dependências transitivas permanece pendente."
    yield ""
    yield "| Pacote | Solicitado | Instalado | Declaração |"
    yield "|---|---|---|---|"
    for package, pin in sorted(inventory(), key=lambda x: x[0].lower()):
        try:
            dist = metadata.distribution(package)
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
            yield f"| {package} | {pin} | {dist.version} | {declared or 'Revisar'} |"
        except metadata.PackageNotFoundError:
            yield f"| {package} | {pin} | Ausente | Revisar |"


if __name__ == "__main__":
    (ROOT / "docs/INVENTARIO-PYTHON.md").write_text(
        "\n".join(report()) + "\n", encoding="utf8"
    )
