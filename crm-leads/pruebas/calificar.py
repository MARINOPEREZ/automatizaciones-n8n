# -*- coding: utf-8 -*-
"""Califica un flujo de n8n contra el encargo del CRM de leads (32 pruebas).

    python pruebas/calificar.py flujo.json [--nombre chatgpt] [--salida resultados/chatgpt.json] [--apagar]

Qué hace, cada vez desde cero:
  1. Levanta PostgreSQL (crm) y Mailpit; deja las tablas vacías (db/esquema.sql) y el buzón vacío.
  2. Crea un n8n NUEVO (borra el volumen anterior), importa las dos credenciales del encargo
     («Postgres CRM» y «SMTP Ventas») y el flujo.
  3. Lo único que se toca del flujo: el id y el nombre (etiquetas), conectar esas dos credenciales en los nodos
     Postgres y Send Email y darle un webhookId al nodo Webhook si no trae: lo mismo que pasa al importarlo en el
     editor. Después se publica.
  4. Envía los 30 casos de pruebas/casos.json uno por uno y las 2 pruebas especiales (dos envíos al mismo tiempo y
     correo caído). En cada uno revisa la respuesta HTTP, las tablas y el buzón.

Solo usa la biblioteca estándar de Python y Docker. Las claves salen de .env (se crea solo, con valores aleatorios).
"""
import argparse
import hashlib
from http.client import HTTPConnection
import html
import json
import re
import secrets
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
INTERCAMBIO = RAIZ / "intercambio"
N8N = "http://127.0.0.1:5678"
MAILPIT = "http://127.0.0.1:8025"
WEBHOOK = N8N + "/webhook/leads"
ID_FLUJO = "torneoCrmLeads01"
CRED_PG = {"id": "credPostgresCrm1", "name": "Postgres CRM"}
CRED_SMTP = {"id": "credSmtpVentas01", "name": "SMTP Ventas"}
CREDENCIAL_DE = {"n8n-nodes-base.postgres": ("postgres", CRED_PG), "n8n-nodes-base.emailSend": ("smtp", CRED_SMTP)}
VOLUMEN = "crm-leads_n8n_datos"


# ---------------------------------------------------------------- utilidades
def sh(args, check=True, entrada=None, timeout=300):
    r = subprocess.run(args, cwd=RAIZ, capture_output=True, text=True, encoding="utf-8", errors="replace",
                       input=entrada, timeout=timeout)
    if check and r.returncode != 0:
        raise RuntimeError(f"falló {' '.join(args)}:\n{r.stdout}\n{r.stderr}")
    return r


def dc(*args, check=True, timeout=300):
    return sh(["docker", "compose", *args], check=check, timeout=timeout)


def asegurar_env():
    env = RAIZ / ".env"
    if not env.exists():
        env.write_text(f"N8N_ENCRYPTION_KEY={secrets.token_hex(24)}\nCRM_DB_PASSWORD={secrets.token_hex(16)}\n",
                       encoding="utf-8")
    return dict(l.split("=", 1) for l in env.read_text(encoding="utf-8").split() if "=" in l)


def http(metodo, url, cuerpo=None, timeout=30):
    datos = None if cuerpo is None else json.dumps(cuerpo, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=datos, method=metodo,
                                 headers={"Content-Type": "application/json"} if datos is not None else {})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            codigo, texto = r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        codigo, texto = e.code, e.read().decode("utf-8", "replace")
    except Exception as e:                                   # sin respuesta (tiempo agotado, conexión cerrada)
        return None, None, f"{type(e).__name__}: {e}"
    try:
        return codigo, json.loads(texto), texto
    except ValueError:
        return codigo, None, texto


def sql(consulta):
    for intento in range(4):                                 # «docker compose exec» a veces falla una vez: reintentar
        r = dc("exec", "-T", "crm", "psql", "-U", "crm", "-d", "crm", "-At", "-c",
               f"select coalesce(json_agg(t), '[]'::json) from ({consulta}) t", check=False)
        if r.returncode == 0:
            return json.loads(r.stdout.strip() or "[]")
        time.sleep(1.5)
    raise RuntimeError(f"no se pudo leer la base de datos (error del calificador, no del flujo):\n{r.stdout}\n{r.stderr}")


def estado_db():
    return {"leads": sql("select id, nombre, email, telefono, mensaje, origen from leads order by id"),
            "rechazados": sql("select id, motivo, datos from rechazados order by id"),
            "avisos": sql("select id, lead_id, error from avisos_fallidos order by id")}


def correos():
    _, j, _ = http("GET", MAILPIT + "/api/v1/messages?limit=500")
    return (j or {}).get("messages", [])


def texto_correo(id_):
    _, j, _ = http("GET", f"{MAILPIT}/api/v1/message/{id_}")
    j = j or {}
    cuerpo = (j.get("Text") or "") + "\n" + re.sub(r"<[^>]+>", " ", j.get("HTML") or "")
    return html.unescape(cuerpo)


def esperar(fn, segundos, paso=0.5):
    fin = time.time() + segundos
    while time.time() < fin:
        if fn():
            return True
        time.sleep(paso)
    return fn()


def plano(s):
    return re.sub(r"\s+", " ", str(s or "")).strip()


# ---------------------------------------------------------------- preparar n8n
def preparar_flujo(texto):
    """Devuelve (flujo listo para importar, None) o (None, motivo). Solo id, nombre y credenciales."""
    try:
        wf = json.loads(texto)
    except ValueError as e:
        return None, f"no es un JSON válido ({e})"
    if isinstance(wf, list) and len(wf) == 1:
        wf = wf[0]
    if not isinstance(wf, dict) or not isinstance(wf.get("nodes"), list):
        return None, "no es un flujo de n8n (no trae la lista «nodes»)"
    wf["id"] = ID_FLUJO
    wf["name"] = "CRM de leads (torneo)"
    wf.pop("active", None)
    for nodo in wf["nodes"]:
        # Como hace el editor de n8n al importar un archivo: un nodo de webhook sin webhookId recibe uno
        # (sin él, n8n 3.7 no registra la URL de producción).
        if isinstance(nodo, dict) and str(nodo.get("type", "")).endswith(".webhook") and not nodo.get("webhookId"):
            nodo["webhookId"] = str(uuid.uuid5(uuid.NAMESPACE_URL, "crm-leads/" + str(nodo.get("name"))))
        if isinstance(nodo, dict) and nodo.get("type") in CREDENCIAL_DE:
            tipo, cred = CREDENCIAL_DE[nodo["type"]]
            nodo["credentials"] = {tipo: dict(cred)}
    return wf, None


def levantar_n8n(flujo, env):
    INTERCAMBIO.mkdir(exist_ok=True)
    dc("up", "-d", "--wait", "crm", "mailpit")
    dc("exec", "-T", "crm", "psql", "-U", "crm", "-d", "crm", "-q", "-v", "ON_ERROR_STOP=1",
       "-f", "/docker-entrypoint-initdb.d/01_esquema.sql")
    http("DELETE", MAILPIT + "/api/v1/messages")
    dc("rm", "-s", "-f", "n8n")
    sh(["docker", "volume", "rm", "-f", VOLUMEN], check=False)
    # n8n 3.x crea su clave de cifrado activa al arrancar por primera vez: sin eso no importa credenciales.
    dc("up", "-d", "n8n")
    esperar(lambda: http("GET", N8N + "/healthz/readiness", timeout=3)[0] == 200, 240)
    creds = [dict(CRED_PG, type="postgres", data={"host": "crm", "port": 5432, "database": "crm", "user": "crm",
                                                   "password": env["CRM_DB_PASSWORD"], "ssl": "disable"}),
             dict(CRED_SMTP, type="smtp", data={"host": "mailpit", "port": 1025, "secure": False, "user": "",
                                                 "password": "", "disableStartTls": True})]
    archivo_creds = INTERCAMBIO / "credenciales.json"
    archivo_creds.write_text(json.dumps(creds), encoding="utf-8")
    try:
        dc("exec", "-T", "n8n", "n8n", "import:credentials", "--input=/intercambio/credenciales.json")
    finally:
        archivo_creds.unlink(missing_ok=True)                 # la contraseña no se queda en disco
    (INTERCAMBIO / "flujo.json").write_text(json.dumps(flujo, ensure_ascii=False), encoding="utf-8")
    r = dc("exec", "-T", "n8n", "n8n", "import:workflow", "--input=/intercambio/flujo.json", check=False)
    salida = (r.stdout + r.stderr).strip()
    if r.returncode != 0 or "successfully imported" not in salida.lower():
        return {"importa": False, "detalle": salida[-600:]}
    r = dc("exec", "-T", "n8n", "n8n", "publish:workflow", f"--id={ID_FLUJO}", check=False)
    publicado = r.returncode == 0 and "rror" not in (r.stdout + r.stderr)
    detalle_pub = (r.stdout + r.stderr).strip()[-600:]
    dc("restart", "n8n")                                     # al arrancar, n8n registra los webhooks publicados
    time.sleep(3)
    esperar(lambda: http("GET", N8N + "/healthz/readiness", timeout=3)[0] == 200, 240)
    # Un GET al webhook no crea nada: si el POST está registrado, n8n contesta «Did you mean to make a POST request?»
    registrado = esperar(lambda: "POST" in (http("GET", WEBHOOK, timeout=5)[2] or ""), 60)
    return {"importa": True, "publicado": publicado, "detalle_publicacion": detalle_pub,
            "webhook_registrado": registrado}


# ---------------------------------------------------------------- revisar casos
def revisar_creado(cuerpo, guarda, codigo, j, antes, despues, nuevos_correos, fallos, avisos_fallidos=False):
    if codigo != 200:
        fallos.append(f"respondió HTTP {codigo} (se esperaba 200)")
    if not isinstance(j, dict) or j.get("estado") != "creado":
        fallos.append(f"respondió {json.dumps(j, ensure_ascii=False)[:120] if j is not None else 'algo que no es JSON'} "
                      f"(se esperaba estado «creado»)")
    filas = [f for f in despues["leads"] if f["id"] not in {x["id"] for x in antes["leads"]}]
    if len(filas) != 1:
        fallos.append(f"guardó {len(filas)} filas en leads (se esperaba 1)")
        return
    f = filas[0]
    if isinstance(j, dict) and str(j.get("id")) != str(f["id"]):
        fallos.append(f"el id de la respuesta ({j.get('id')}) no es el de la base de datos ({f['id']})")
    for campo in ("nombre", "email", "telefono"):
        if f[campo] != guarda[campo]:
            fallos.append(f"guardó {campo} = {json.dumps(f[campo], ensure_ascii=False)} "
                          f"(se esperaba {json.dumps(guarda[campo], ensure_ascii=False)})")
    for campo in ("mensaje", "origen"):
        if plano(f[campo]) != plano(cuerpo.get(campo)):
            fallos.append(f"guardó {campo} = {json.dumps(f[campo], ensure_ascii=False)} (llegó "
                          f"{json.dumps(cuerpo.get(campo), ensure_ascii=False)})")
    if len(despues["rechazados"]) != len(antes["rechazados"]):
        fallos.append("además lo anotó en rechazados")
    if avisos_fallidos:
        nuevos = [a for a in despues["avisos"] if a["id"] not in {x["id"] for x in antes["avisos"]}]
        if not any(a["lead_id"] == f["id"] and plano(a["error"]) for a in nuevos):
            fallos.append("con el correo caído no anotó el fallo en avisos_fallidos (lead_id y error)")
        return
    if len(nuevos_correos) != 1:
        fallos.append(f"envió {len(nuevos_correos)} correos (se esperaba 1)")
        return
    m = nuevos_correos[0]
    para = [d.get("Address", "").lower() for d in m.get("To") or []]
    if "ventas@cliente.test" not in para:
        fallos.append(f"el correo fue a {para} (se esperaba ventas@cliente.test)")
    if (m.get("From") or {}).get("Address", "").lower() != "crm@cliente.test":
        fallos.append(f"el correo salió de {(m.get('From') or {}).get('Address')} (se esperaba crm@cliente.test)")
    if plano(m.get("Subject")) != plano(f"Nuevo lead: {guarda['nombre']}"):
        fallos.append(f"asunto «{m.get('Subject')}» (se esperaba «Nuevo lead: {guarda['nombre']}»)")
    texto = plano(texto_correo(m["ID"]))
    faltan = [c for c in ("nombre", "email") if plano(guarda[c]) not in texto]
    faltan += [c for c in ("mensaje", "origen") if plano(cuerpo.get(c)) and plano(cuerpo.get(c)) not in texto]
    if guarda["telefono"] and guarda["telefono"] not in texto.replace(" ", "") and \
            plano(cuerpo.get("telefono")) not in texto:
        faltan.append("telefono")
    if faltan:
        fallos.append("al cuerpo del correo le falta: " + ", ".join(faltan))


def revisar_otro(esperado, codigo, j, antes, despues, nuevos_correos, fallos):
    http_esperado = 400 if esperado == "invalido" else 200
    if codigo != http_esperado:
        fallos.append(f"respondió HTTP {codigo} (se esperaba {http_esperado})")
    if not isinstance(j, dict) or j.get("estado") != esperado:
        fallos.append(f"respondió {json.dumps(j, ensure_ascii=False)[:120] if j is not None else 'algo que no es JSON'} "
                      f"(se esperaba estado «{esperado}»)")
    if esperado == "invalido" and isinstance(j, dict) and j.get("estado") == "invalido":
        e = j.get("errores")
        if not (isinstance(e, list) and e and all(isinstance(x, str) and x.strip() for x in e)):
            fallos.append("la respuesta no trae la lista «errores» con al menos un texto")
    if len(despues["leads"]) != len(antes["leads"]):
        fallos.append(f"guardó {len(despues['leads']) - len(antes['leads'])} filas en leads (se esperaba 0)")
    nuevos_rech = [r for r in despues["rechazados"] if r["id"] not in {x["id"] for x in antes["rechazados"]}]
    if esperado == "invalido":
        if len(nuevos_rech) != 1 or not plano(nuevos_rech[0]["motivo"]) or nuevos_rech[0]["datos"] is None:
            fallos.append(f"anotó {len(nuevos_rech)} filas en rechazados (se esperaba 1, con motivo y datos)")
    elif esperado == "recibido" and nuevos_rech:
        fallos.append("guardó el spam en rechazados (el encargo dice no guardar nada)")
    if nuevos_correos:
        fallos.append(f"envió {len(nuevos_correos)} correos (se esperaba 0)")


def probar_caso(caso):
    antes, ids_antes = estado_db(), {m["ID"] for m in correos()}
    codigo, j, crudo = http("POST", WEBHOOK, caso["cuerpo"])
    esperado = caso["espera"]["estado"]
    if esperado == "creado":
        esperar(lambda: len(correos()) > len(ids_antes), 6)
    time.sleep(1.0)                                           # deja terminar lo que el flujo haga después de responder
    despues = estado_db()
    nuevos = [m for m in correos() if m["ID"] not in ids_antes]
    fallos = []
    if codigo is None:
        fallos.append(f"no respondió ({crudo})")
    elif esperado == "creado":
        revisar_creado(caso["cuerpo"], caso["espera"]["guarda"], codigo, j, antes, despues, nuevos, fallos)
    else:
        revisar_otro(esperado, codigo, j, antes, despues, nuevos, fallos)
    return {"http": codigo, "respuesta": j if j is not None else (crudo or "")[:300], "fallos": fallos}


def probar_concurrencia(esp):
    fallos, detalle = [], []
    for cuerpo in esp["parejas"]:
        antes, ids_antes = estado_db(), {m["ID"] for m in correos()}
        n = int(esp.get("copias", 2))
        salida, barrera = [None] * n, threading.Barrier(n)
        datos = json.dumps(cuerpo, ensure_ascii=False).encode("utf-8")
        conexiones = []
        for _ in range(n):                                   # conexiones abiertas ANTES: los envíos salen juntos
            c = HTTPConnection("127.0.0.1", 5678, timeout=60)
            c.connect()
            conexiones.append(c)

        def enviar(i):
            c = conexiones[i]
            barrera.wait()
            try:
                c.request("POST", "/webhook/leads", body=datos, headers={"Content-Type": "application/json"})
                r = c.getresponse()
                codigo, texto = r.status, r.read().decode("utf-8", "replace")
            except Exception as e:
                salida[i] = (None, None, f"{type(e).__name__}: {e}")
                return
            finally:
                c.close()
            try:
                salida[i] = (codigo, json.loads(texto), texto)
            except ValueError:
                salida[i] = (codigo, None, texto)
        hilos = [threading.Thread(target=enviar, args=(i,)) for i in range(n)]
        [h.start() for h in hilos]
        [h.join() for h in hilos]
        esperar(lambda: len(correos()) > len(ids_antes), 6)
        time.sleep(1.5)
        despues = estado_db()
        nuevos = [m for m in correos() if m["ID"] not in ids_antes]
        filas = [f for f in despues["leads"] if f["email"] == cuerpo["email"]]
        estados = sorted(str((s[1] or {}).get("estado") if isinstance(s[1], dict) else s[1]) for s in salida)
        codigos = [s[0] for s in salida]
        detalle.append({"email": cuerpo["email"], "http": codigos, "estados": estados, "filas": len(filas),
                        "correos": len(nuevos)})
        if len(filas) != 1:
            fallos.append(f"{cuerpo['email']}: quedaron {len(filas)} filas (se esperaba 1)")
        if codigos != [200] * n:
            fallos.append(f"{cuerpo['email']}: respondió HTTP {codigos} (se esperaba 200 en las {n})")
        if estados != ["creado"] + ["duplicado"] * (n - 1):
            fallos.append(f"{cuerpo['email']}: respondió {estados} (se esperaba un «creado» y {n - 1} «duplicado»)")
        if len(nuevos) != 1:
            fallos.append(f"{cuerpo['email']}: envió {len(nuevos)} correos (se esperaba 1)")
    return {"http": None, "respuesta": detalle, "fallos": fallos}


def probar_correo_caido(esp):
    dc("stop", "mailpit")
    try:
        antes = estado_db()
        codigo, j, crudo = http("POST", WEBHOOK, esp["cuerpo"], timeout=90)
        n_avisos = len(antes["avisos"])
        esperar(lambda: len(estado_db()["avisos"]) > n_avisos, 45, paso=1.0)   # el error de conexión puede tardar
        time.sleep(1.0)
        despues = estado_db()
        fallos = []
        if codigo is None:
            fallos.append(f"no respondió ({crudo})")
        else:
            revisar_creado(esp["cuerpo"], esp["guarda"], codigo, j, antes, despues, [], fallos, avisos_fallidos=True)
        return {"http": codigo, "respuesta": j if j is not None else (crudo or "")[:300], "fallos": fallos}
    finally:
        dc("start", "mailpit")
        esperar(lambda: http("GET", MAILPIT + "/api/v1/messages", timeout=3)[0] == 200, 30)


# ---------------------------------------------------------------- principal
def huella(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("flujo")
    ap.add_argument("--nombre", default="")
    ap.add_argument("--salida", default="")
    ap.add_argument("--apagar", action="store_true", help="apagar los contenedores al terminar")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    ruta = Path(a.flujo).resolve()
    nombre = a.nombre or ruta.stem
    casos = json.loads((RAIZ / "pruebas" / "casos.json").read_text(encoding="utf-8"))
    env = asegurar_env()
    res = {"participante": nombre, "archivo": ruta.name, "sha256_flujo": huella(ruta),
           "sha256_casos": huella(RAIZ / "pruebas" / "casos.json"), "sha256_calificador": huella(__file__),
           "n8n": "3.7.6", "total": len(casos["casos"]) + len(casos["especiales"]), "pasadas": 0, "casos": []}
    flujo, motivo = preparar_flujo(ruta.read_text(encoding="utf-8-sig"))
    if flujo is None:
        res.update(importa=False, detalle=motivo)
    else:
        res.update(levantar_n8n(flujo, env))
    if res.get("importa"):
        for caso in casos["casos"]:
            r = probar_caso(caso)
            res["casos"].append({"id": caso["id"], "grupo": caso["grupo"], "trampa": caso["trampa"],
                                 "paso": not r["fallos"], **r})
            print(f"  {caso['id']:>2} {'✓' if not r['fallos'] else '✗'} {caso['trampa']}"
                  + ("" if not r["fallos"] else "  → " + "; ".join(r["fallos"])), flush=True)
        for esp in casos["especiales"]:
            r = probar_concurrencia(esp) if esp["nombre"] == "concurrencia" else probar_correo_caido(esp)
            res["casos"].append({"id": esp["id"], "grupo": esp["grupo"], "trampa": esp["trampa"],
                                 "paso": not r["fallos"], **r})
            print(f"  {esp['id']:>2} {'✓' if not r['fallos'] else '✗'} {esp['nombre']}"
                  + ("" if not r["fallos"] else "  → " + "; ".join(r["fallos"])), flush=True)
    res["pasadas"] = sum(1 for c in res["casos"] if c["paso"])
    print(f"\n{nombre}: {res['pasadas']} de {res['total']} pruebas"
          + ("" if res.get("importa") else f"  (NO SE PUDO IMPORTAR: {res.get('detalle', '')[:300]})"))
    if a.salida:
        Path(a.salida).parent.mkdir(parents=True, exist_ok=True)
        Path(a.salida).write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    if a.apagar:
        dc("down")


if __name__ == "__main__":
    main()
