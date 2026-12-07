"""Firma los datos de actualización de una variante TR4 de Windows (lo usa tr4-actualizacion.yml).

Escribe tr4-<variante>-update.json y su firma .sig con el mismo formato que RustDesk
(res/update/generate_update_metadata.py), pero con la clave de TR4. El cliente instalado los lee del
Release "tr4", comprueba la firma con la clave pública integrada al compilar y, si el número de
compilación es mayor que el suyo, descarga el .exe y verifica su tamaño y sha256 antes de instalarlo.

La clave privada (semilla ed25519 de 32 bytes en base64) llega en la variable de entorno
TR4_UPDATE_ED25519_SEED, desde el secreto del mismo nombre en GitHub.

Uso:  python3 firmar_actualizacion.py --variante soporte --exe tr4-soporte-1.5.3-x86_64.exe
                                      --compilacion 20261207153000 --salida carpeta
"""
import argparse
import base64
import datetime
import hashlib
import json
import os
import pathlib
import re

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ed25519

CONTEXTO = b"RustDesk update metadata v1\n"
CLAVE_ID = "tr4-ed25519-1"
PREFIJO = "https://github.com/tr4-repo/rustdesk/releases/download/tr4/"
CLAVE_PUBLICA = pathlib.Path(__file__).resolve().parents[1] / "actualizacion/clave-publica.txt"


def json_estable(valor):
    return json.dumps(valor, separators=(",", ":"), sort_keys=True).encode("utf-8")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--variante", required=True, choices=["soporte", "cliente"])
    p.add_argument("--exe", required=True, type=pathlib.Path)
    p.add_argument("--compilacion", required=True)
    p.add_argument("--salida", required=True, type=pathlib.Path)
    a = p.parse_args()

    if not re.fullmatch(r"\d{14}", a.compilacion):
        raise SystemExit(f"Número de compilación no válido: {a.compilacion!r}")
    nombre = a.exe.name
    if not re.fullmatch(rf"tr4-{a.variante}-[A-Za-z0-9._-]+\.exe", nombre):
        raise SystemExit(f"Nombre de archivo inesperado: {nombre}")

    semilla = base64.b64decode(os.environ.get("TR4_UPDATE_ED25519_SEED", ""), validate=True)
    if len(semilla) != 32:
        raise SystemExit("Falta el secreto TR4_UPDATE_ED25519_SEED o no es una semilla de 32 bytes")
    privada = ed25519.Ed25519PrivateKey.from_private_bytes(semilla)
    publica = privada.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    if base64.b64encode(publica).decode("ascii") != CLAVE_PUBLICA.read_text(encoding="ascii").strip():
        raise SystemExit("El secreto TR4_UPDATE_ED25519_SEED no corresponde a tr4/actualizacion/clave-publica.txt")

    datos = a.exe.read_bytes()
    metadatos = json_estable({
        "schema_version": 1,
        "app": "rustdesk",
        "package_id": "rustdesk",
        "version": a.compilacion,
        "release_id": "tr4",
        "published_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "signature_key_id": CLAVE_ID,
        "artifacts": [{
            "platform": "windows",
            "arch": "x86_64",
            "format": "exe",
            "url": PREFIJO + nombre,
            "file_name": nombre,
            "size": len(datos),
            "sha256": hashlib.sha256(datos).hexdigest(),
        }],
    })
    firma = privada.sign(CONTEXTO + metadatos)
    privada.public_key().verify(firma, CONTEXTO + metadatos)
    firma_json = json_estable({
        "schema_version": 1,
        "algorithm": "ed25519",
        "key_id": CLAVE_ID,
        "signature": base64.b64encode(firma).decode("ascii"),
    })

    a.salida.mkdir(parents=True, exist_ok=True)
    destino = a.salida / f"tr4-{a.variante}-update.json"
    destino.write_bytes(metadatos)
    destino.with_name(destino.name + ".sig").write_bytes(firma_json)
    print(f"{destino.name}: compilación {a.compilacion}, {nombre}, {len(datos)} bytes, "
          f"sha256 {hashlib.sha256(datos).hexdigest()}")


if __name__ == "__main__":
    main()
