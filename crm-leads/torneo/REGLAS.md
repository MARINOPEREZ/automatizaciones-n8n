# Reglas del torneo: el mismo encargo de cliente a 7 IA gratis

Fijadas y publicadas ANTES de hablar con ninguna IA. Las huellas (sha256) de todo lo que decide el resultado están en
`HUELLAS.txt`, en el mismo commit.

## Participantes
ChatGPT, Gemini, Claude, Grok, Copilot, Perplexity y Qwen, en su versión GRATIS, cada una en un chat nuevo (temporal o
de incógnito cuando lo hay).

## El mensaje
- Todas reciben el mismo mensaje: `torneo/ENCARGO.md`, pegado tal cual, sin una palabra más ni una menos.
- UN mensaje. Sin correcciones, sin «sigue», sin segundo intento. Lo que entregue en esa respuesta es lo que compite.
- El mensaje no enlaza este repositorio ni menciona las pruebas concretas.

## Qué se toma de la respuesta
- El bloque de código con el flujo (el JSON que trae la lista `nodes`). Si hay varios, el último completo.
- Se guarda tal cual, byte a byte, en `torneo/flujos/<ia>.json`, con su huella. Si no hay un JSON de flujo, la IA
  saca 0 y se dice por qué.

## Qué tocamos del flujo (solo esto, y lo hace `pruebas/calificar.py`, no una persona)
1. El id y el nombre del flujo (son etiquetas: no cambian lo que hace).
2. Conectar las dos credenciales del encargo en los nodos Postgres («Postgres CRM») y Send Email («SMTP Ventas»):
   es lo que hace cualquiera después de importar un flujo en el editor.
3. Si el nodo Webhook no trae `webhookId`, darle uno, como hace el editor al importar (sin eso n8n no registra la URL).

Nada más: ni nodos, ni conexiones, ni expresiones, ni consultas, ni ajustes.

## Cómo se califica
- 32 pruebas automáticas (`pruebas/casos.json`): 12 leads nuevos con datos sucios (uno trae el campo oculto con solo
  espacios: parece spam y no lo es), 5 duplicados disfrazados, 10 inválidos, 3 de spam y 2 especiales: doble clic (6
  leads que llegan 5 veces cada uno al mismo tiempo) y correo caído (el servidor de correo apagado).
- Una prueba vale 1 punto y solo cuenta si TODO sale bien: el código HTTP, el «estado» de la respuesta, las filas de
  las tres tablas con los valores normalizados y el correo (destinatario, remitente, asunto y cuerpo).
- Todas con lo mismo: n8n 3.7.6, PostgreSQL 16 y Mailpit 1.35.1 en Docker, en este equipo. Cada IA arranca con un n8n
  nuevo, las tablas vacías y el buzón vacío.
- El torneo se corre DOS veces completo. Si una prueba da distinto entre las dos pasadas, cuenta como fallada (un
  flujo que a veces falla no sirve para un cliente) y se dice.
- Un empate es un empate: no hay desempate.

## Fuera de competencia (para dar escala)
- «Referencia MenteXYZ»: nuestro flujo, hecho con Claude Code antes de los chats. Se publica DESPUÉS de los chats (su
  huella ya está en `HUELLAS.txt`, así se puede comprobar que no cambió).
- «El Becario»: guarda todo lo que llega tal cual y responde «creado». Sin validar, sin limpiar, sin aviso.

## Transparencia
El banco de pruebas (encargo, casos y calificador) lo hicimos con Claude Code, y Claude compite. Por eso todo queda
congelado y público antes de los chats y cualquiera puede repetir el torneo con `pruebas/calificar.py`.
