# -*- coding: utf-8 -*-
"""Corre el torneo completo: cada flujo de torneo/flujos/ dos veces y la tabla final.

    python pruebas/torneo.py [--referencias]

Una prueba cuenta solo si pasa en las DOS pasadas (si da distinto, se marca «inestable» y cuenta como fallada).
Escribe torneo/resultados/pasada1/<ia>.json, pasada2/<ia>.json, tabla.json y tabla.md.
--referencias agrega, fuera de competencia, la Referencia MenteXYZ (flujo/crm-leads.json) y El Becario.
"""
import json
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
IAS = ["chatgpt", "gemini", "claude", "grok", "copilot", "perplexity", "qwen"]
NOMBRES = {"chatgpt": "ChatGPT", "gemini": "Gemini", "claude": "Claude", "grok": "Grok", "copilot": "Copilot",
           "perplexity": "Perplexity", "qwen": "Qwen", "referencia": "Referencia MenteXYZ", "becario": "El Becario"}
REFERENCIAS = {"referencia": RAIZ / "flujo" / "crm-leads.json", "becario": RAIZ / "torneo" / "referencias" / "becario.json"}


def calificar(nombre, ruta, pasada):
    salida = RAIZ / "torneo" / "resultados" / f"pasada{pasada}" / f"{nombre}.json"
    print(f"\n== pasada {pasada}: {NOMBRES[nombre]}", flush=True)
    subprocess.run([sys.executable, "-u", str(RAIZ / "pruebas" / "calificar.py"), str(ruta), "--nombre", nombre,
                    "--salida", str(salida)], cwd=RAIZ, check=True)
    return json.loads(salida.read_text(encoding="utf-8"))


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    participantes = [(ia, RAIZ / "torneo" / "flujos" / f"{ia}.json") for ia in IAS]
    if "--referencias" in sys.argv:
        participantes += list(REFERENCIAS.items())
    tabla = []
    pasadas = {}
    for pasada in (1, 2):
        for ia, ruta in participantes:
            if ruta.exists():
                pasadas.setdefault(ia, []).append(calificar(ia, ruta, pasada))
    for ia, ruta in participantes:
        fila = {"ia": ia, "nombre": NOMBRES[ia], "fuera_de_competencia": ia in REFERENCIAS}
        if not ruta.exists():
            fila.update(puntos=0, entrego=False, detalle="no entregó un flujo")
        else:
            p1, p2 = pasadas[ia]
            fila.update(entrego=True, importa=p1.get("importa", False), sha256=p1["sha256_flujo"])
            if not p1.get("importa"):
                fila.update(puntos=0, detalle=p1.get("detalle", "")[:300])
            else:
                casos = []
                for a, b in zip(p1["casos"], p2["casos"]):
                    estado = "paso" if a["paso"] and b["paso"] else ("inestable" if a["paso"] != b["paso"] else "fallo")
                    casos.append({"id": a["id"], "trampa": a["trampa"], "estado": estado,
                                  "fallos": a["fallos"] or b["fallos"]})
                fila.update(puntos=sum(c["estado"] == "paso" for c in casos),
                            inestables=[c["id"] for c in casos if c["estado"] == "inestable"], casos=casos)
        tabla.append(fila)
    tabla.sort(key=lambda f: (f["fuera_de_competencia"], -f["puntos"]))
    destino = RAIZ / "torneo" / "resultados"
    destino.mkdir(parents=True, exist_ok=True)
    (destino / "tabla.json").write_text(json.dumps(tabla, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    lineas = ["| IA | Pruebas pasadas (de 32) | Notas |", "|---|---|---|"]
    for f in tabla:
        notas = []
        if not f.get("entrego"):
            notas.append("no entregó un flujo")
        elif not f.get("importa"):
            notas.append("no se pudo importar")
        if f.get("inestables"):
            notas.append("inestable en: " + ", ".join(map(str, f["inestables"])))
        if f["fuera_de_competencia"]:
            notas.append("fuera de competencia")
        lineas.append(f"| {f['nombre']} | {f['puntos']} | {'; '.join(notas)} |")
    (destino / "tabla.md").write_text("\n".join(lineas) + "\n", encoding="utf-8")
    print("\n" + "\n".join(lineas))


if __name__ == "__main__":
    main()
