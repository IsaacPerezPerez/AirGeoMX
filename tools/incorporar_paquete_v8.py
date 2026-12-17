"""Incorpora activos locales desde la entrega v8 aprobada, sin descargar datos."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import shutil
import zipfile


ROOT = Path(__file__).resolve().parents[1]


def digest(stream) -> str:
    value = hashlib.sha256()
    for block in iter(lambda: stream.read(1024 * 1024), b""):
        value.update(block)
    return value.hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paquete", type=Path, help="AirGeoMX_Entrega_Final_v8.zip")
    parser.add_argument("--verificar", action="store_true", help="Verifica sin extraer archivos")
    args = parser.parse_args()
    manifest = json.loads((ROOT / "docs/PROCEDENCIA_V8.json").read_text(encoding="utf-8"))
    with args.paquete.open("rb") as stream:
        if digest(stream) != manifest["archive_sha256"]:
            raise SystemExit("El ZIP no coincide con la entrega v8 aprobada.")
    pending = []
    with zipfile.ZipFile(args.paquete) as archive:
        for record in manifest["local_assets"]:
            member = record["path"]
            relative = PurePosixPath(member)
            target = ROOT.joinpath(*relative.parts).resolve()
            if relative.is_absolute() or ".." in relative.parts or not target.is_relative_to(ROOT):
                raise SystemExit("Ruta de activo fuera del repositorio.")
            if archive.getinfo(member).file_size != record["size_bytes"]:
                raise SystemExit(f"Tamaño distinto: {member}")
            with archive.open(member) as stream:
                if digest(stream) != record["sha256"]:
                    raise SystemExit(f"Hash distinto: {member}")
            if target.exists():
                with target.open("rb") as stream:
                    if digest(stream) != record["sha256"]:
                        raise SystemExit(f"Archivo local distinto; se conserva: {member}")
            else:
                pending.append((member, target))
        if args.verificar:
            print(f"ZIP y {len(manifest['local_assets'])} activos verificados; sin extracción.")
            return
        for member, target in pending:
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(member) as source, target.open("xb") as destination:
                shutil.copyfileobj(source, destination)
    print(f"{len(pending)} activos incorporados. Instale las dependencias e inicie la aplicación.")


if __name__ == "__main__":
    main()
