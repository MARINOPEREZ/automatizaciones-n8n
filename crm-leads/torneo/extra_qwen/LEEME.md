# Extra fuera del puntaje: el flujo de Qwen con arreglos nuestros

**El puntaje oficial de Qwen es 0 de 32** (su flujo, tal cual, está en `../flujos/qwen.json`). Las reglas dicen que
nada se corrige; esto es solo una curiosidad, hecha después del torneo, para ver qué tan lejos estaba.

| Archivo | Qué cambiamos | Resultado |
|---|---|---|
| `qwen_extra_2arreglos.json` | 1) el nodo «Procesar» lee `$json.body.…` en vez de `$json.…` (el Webhook v2 entrega los campos dentro de `body`); 2) en los 4 nodos Postgres, `queryParams` (solo existe en la versión 1 del nodo) → `options.queryReplacement` (versión 2) | 18 de 32 (`resultado_2arreglos.json`) |
| `qwen_extra_3arreglos.json` | lo anterior y 3) «Code Duplicado» cuenta solo elementos con `id` (el nodo Postgres v2 anterior a la 2.3 devuelve `{success: true}` cuando la consulta no trae filas, y el flujo creía que todo era duplicado) | 18 de 32 (`resultado_3arreglos.json`) |

Con 3 arreglos aparecen otros fallos (la respuesta «creado» sin id, el correo sin los datos del lead, el fallo del
correo sin anotar) y cae en el doble clic: consulta y luego inserta, así que de 5 envíos simultáneos del mismo lead
algunos chocan con la restricción UNIQUE y responden HTTP 500. Ahí paramos: ya no era el flujo de Qwen.

Calificados con el mismo `pruebas/calificar.py`:

```
cd crm-leads
python pruebas/calificar.py torneo/extra_qwen/qwen_extra_2arreglos.json --nombre qwen_extra
```
