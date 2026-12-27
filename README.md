# Automatizaciones con n8n · MenteXYZ

Flujos de n8n hechos como para un cliente real, probados con pruebas automáticas y listos para correr en tu equipo
con Docker. Sin cuentas ni servicios de pago: n8n autoalojado, PostgreSQL y un servidor de correo de pruebas.

## 1. CRM de leads (`crm-leads/`)

Un formulario de contacto manda cada envío a un webhook de n8n, y el flujo:

1. descarta el spam (campo oculto «website»);
2. limpia los datos: espacios, email en minúsculas, teléfono al formato internacional (+57…, +34…, +54…);
3. valida nombre, email y teléfono, y guarda lo rechazado con su motivo;
4. evita duplicados por email o por teléfono, también cuando el mismo lead llega varias veces en el mismo instante
   (doble clic);
5. guarda el lead en PostgreSQL y responde con su id;
6. avisa a ventas por correo y, si el correo falla, el lead no se pierde: el fallo queda anotado.

```
Webhook ─ Limpiar y validar ─ ¿spam? ─ sí → «recibido»
                                      └ no → ¿errores? ─ sí → rechazados → 400 «invalido»
                                                        └ no → guardar ─ ¿nuevo? ─ no → «duplicado»
                                                                                   └ sí → «creado» → correo ─ falla → avisos_fallidos
```

| Pieza | Versión |
|---|---|
| n8n (autoalojado) | 3.7.6 |
| PostgreSQL | 16 |
| Mailpit (correo de pruebas) | 1.35.1 |

### Probarlo

Necesitas Docker Desktop y Python 3.10 o más nuevo (solo la biblioteca estándar).

```
cd crm-leads
python pruebas/calificar.py torneo/referencias/becario.json --nombre becario
```

`calificar.py` levanta todo con Docker Compose, crea un n8n nuevo, importa el flujo, le conecta las credenciales, lo
publica y corre las 32 pruebas de `pruebas/casos.json` (datos sucios, duplicados disfrazados, inválidos, spam, doble
clic y correo caído). Las claves se crean solas en `crm-leads/.env` (no se suben al repositorio). El buzón de pruebas
se ve en http://localhost:8025.

### El torneo

Le dimos este mismo encargo, con un solo mensaje, a 7 IA gratis (ChatGPT, Gemini, Claude, Grok, Copilot, Perplexity y
Qwen) e importamos lo que entregó cada una tal cual. Reglas: [`crm-leads/torneo/REGLAS.md`](crm-leads/torneo/REGLAS.md).
Mensaje: [`crm-leads/torneo/ENCARGO.md`](crm-leads/torneo/ENCARGO.md). Todo quedó congelado en un commit público antes
de los chats (`crm-leads/torneo/HUELLAS.txt`). El banco de pruebas lo hicimos con Claude Code, y Claude compite: por
eso es público y repetible.

**Resultado** (26 de diciembre de 2026, dos pasadas completas con el mismo resultado):

| IA (versión gratis) | Pruebas pasadas (de 32) | Nota |
|---|---|---|
| ChatGPT | 32 | |
| Gemini | 32 | |
| Claude | 32 | |
| Copilot | 32 | recibió el mensaje más tarde: pide iniciar sesión |
| Perplexity | 32 | |
| Grok | 0 | entregó un JSON que no se puede importar («dilemmas» donde iba un número) |
| Qwen | 0 | lee los datos fuera de `body` y usa un parámetro de la versión 1 del nodo Postgres: HTTP 500 en las 32 |
| *Referencia MenteXYZ* | *32* | *fuera de competencia: hecha con Claude Code* |
| *El Becario* | *0* | *fuera de competencia: guarda todo tal cual llega* |

Un empate es un empate: las cinco que pasaron todo evitan el doble clic con un solo `INSERT … ON CONFLICT DO NOTHING`.

- Flujos de las IA, tal cual: [`crm-leads/torneo/flujos/`](crm-leads/torneo/flujos/)
- Resultados por prueba: [`crm-leads/torneo/resultados/`](crm-leads/torneo/resultados/)
- Referencia MenteXYZ: [`crm-leads/flujo/crm-leads.json`](crm-leads/flujo/crm-leads.json) (su huella estaba publicada
  antes de los chats)
- Extra fuera del puntaje, el flujo de Qwen con arreglos nuestros:
  [`crm-leads/torneo/extra_qwen/`](crm-leads/torneo/extra_qwen/)

Reto: dale el mismo mensaje a otra IA, guarda lo que te entregue en `mi_flujo.json` y califícalo con
`python pruebas/calificar.py mi_flujo.json --nombre yo`.

---

## English summary

Production-style n8n workflows with automated tests, runnable locally with Docker (self-hosted n8n, PostgreSQL,
Mailpit; no accounts, no paid services).

**crm-leads**: a contact-form webhook that filters spam (honeypot), normalizes names, emails and phone numbers (E.164),
validates and logs rejected submissions, de-duplicates by email or phone, including simultaneous double submissions,
stores leads in PostgreSQL, returns the new id, and emails the sales team; if the email fails, the lead is kept and
the failure is logged. `pruebas/calificar.py` spins up a fresh n8n, imports a workflow and runs 32 end-to-end tests
(HTTP response, database rows and the delivered email).

The same brief was given to 7 free AI chatbots in a single message each; the rules, the brief and the test suite were
frozen in a public commit before the chats.

Result (two full passes, identical): ChatGPT, Gemini, Claude, Copilot and Perplexity passed 32/32; Grok 0 (its JSON
cannot be imported) and Qwen 0 (HTTP 500 on every test). The reference workflow (made with Claude Code, out of
competition) passes 32/32.
