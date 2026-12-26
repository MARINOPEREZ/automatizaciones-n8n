# -*- coding: utf-8 -*-
"""Escribe torneo/HUELLAS.txt: el sha256 de todo lo que decide el resultado del torneo.

    python pruebas/huellas.py            # escribe el archivo
    python pruebas/huellas.py --revisar  # compara los archivos de hoy con las huellas guardadas
"""
import hashlib
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
ARCHIVOS = ["torneo/ENCARGO.md", "torneo/REGLAS.md", "pruebas/casos.json", "pruebas/calificar.py", "pruebas/torneo.py",
            "db/esquema.sql", "docker-compose.yml", "torneo/referencias/becario.json",
            "flujo/crm-leads.json"]
NOTA = {"flujo/crm-leads.json": "  (Referencia MenteXYZ: se publica después de los chats)"}


def huella(p):
    # Se normalizan los finales de línea: la huella es la misma con CRLF (Windows) o LF (git en Linux/Mac).
    return hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def main():
    destino = RAIZ / "torneo" / "HUELLAS.txt"
    if "--revisar" in sys.argv:
        bien = True
        for linea in destino.read_text(encoding="utf-8").splitlines():
            partes = linea.split()
            if len(partes) >= 2 and len(partes[0]) == 64:
                p = RAIZ / partes[1]
                hoy = huella(p) if p.exists() else "(no está)"
                ok = hoy == partes[0]
                bien &= ok
                print(("ok    " if ok else "CAMBIÓ") + " " + partes[1])
        sys.exit(0 if bien else 1)
    lineas = ["sha256 (finales de línea normalizados a LF) de lo que decide el torneo, fijado antes de los chats.",
              "Comprobar: python pruebas/huellas.py --revisar", ""]
    lineas += [f"{huella(RAIZ / a)}  {a}{NOTA.get(a, '')}" for a in ARCHIVOS]
    destino.write_text("\n".join(lineas) + "\n", encoding="utf-8", newline="\n")
    print("\n".join(lineas))


if __name__ == "__main__":
    main()
