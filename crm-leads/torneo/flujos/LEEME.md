# Flujos de las IA

Aquí van, después de los chats, los flujos que entregó cada IA, guardados tal cual (byte a byte) desde su respuesta:
`chatgpt.json`, `gemini.json`, `claude.json`, `grok.json`, `copilot.json`, `perplexity.json` y `qwen.json`.

Para calificar uno:

```
cd crm-leads
python pruebas/calificar.py torneo/flujos/chatgpt.json --nombre chatgpt --salida torneo/resultados/chatgpt.json
```
