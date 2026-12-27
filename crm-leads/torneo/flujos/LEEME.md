# Flujos de las IA

Los flujos que entregó cada IA, guardados tal cual (byte a byte) desde su respuesta, sin corregir nada:
`chatgpt.json`, `gemini.json`, `claude.json`, `grok.json`, `copilot.json`, `perplexity.json` y `qwen.json`.

- Chats del 26 de diciembre de 2026, versiones gratis, un chat nuevo por IA y el mismo mensaje (`../ENCARGO.md`).
  ChatGPT, Gemini, Claude, Grok, Perplexity y Qwen: 19:53–19:58 (hora de Colombia). Copilot pide iniciar sesión:
  recibió el mismo mensaje a las 22:11, cuando la sesión estuvo abierta.
- `grok.json` no es un JSON válido (línea 299, columna 22: la palabra «dilemmas» donde iba el número de
  `typeVersion`). Se guardó así a propósito; n8n no lo puede importar.

Resultado de las dos pasadas: `../resultados/tabla.md` (detalle por prueba en `../resultados/tabla.json`).

Para calificar uno:

```
cd crm-leads
python pruebas/calificar.py torneo/flujos/chatgpt.json --nombre chatgpt --salida torneo/resultados/chatgpt.json
```
