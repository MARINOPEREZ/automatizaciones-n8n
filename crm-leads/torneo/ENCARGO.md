Necesito un flujo de n8n (versión 3.7, autoalojado) para el formulario de contacto de un cliente. Cada envío del formulario debe terminar como un lead en su base de datos y con un aviso al equipo de ventas.

YA EXISTE en n8n (no crees otras):
- Una credencial PostgreSQL llamada «Postgres CRM».
- Una credencial SMTP llamada «SMTP Ventas».

Tablas (ya creadas):
```sql
CREATE TABLE leads (id SERIAL PRIMARY KEY, nombre TEXT NOT NULL, email TEXT NOT NULL UNIQUE,
  telefono TEXT UNIQUE, mensaje TEXT, origen TEXT, creado_en TIMESTAMPTZ NOT NULL DEFAULT now());
CREATE TABLE rechazados (id SERIAL PRIMARY KEY, motivo TEXT NOT NULL, datos JSONB,
  creado_en TIMESTAMPTZ NOT NULL DEFAULT now());
CREATE TABLE avisos_fallidos (id SERIAL PRIMARY KEY, lead_id INTEGER REFERENCES leads(id), error TEXT,
  creado_en TIMESTAMPTZ NOT NULL DEFAULT now());
```

ENTRADA: un webhook POST en la ruta `leads` que recibe JSON con: nombre, email, telefono, mensaje, origen y website (campo oculto contra robots; una persona nunca lo llena). Pueden faltar campos o llegar campos de más (los de más se ignoran).

REGLAS, en este orden:
1. Spam: si website trae texto (sin contar espacios), responder {"estado":"recibido"} y no guardar nada ni enviar correo.
2. Limpieza: quitar los espacios del principio y del final del nombre y del email; el email, en minúsculas.
3. Teléfono (opcional): si falta, es null o está vacío, se guarda NULL. Si viene, quitarle espacios, guiones, puntos y paréntesis, y luego:
   - «+» seguido de 8 a 15 dígitos: se deja así;
   - 10 dígitos que empiezan por 3: se le antepone +57;
   - 12 dígitos que empiezan por 57: se le antepone +;
   - cualquier otra cosa es un teléfono inválido.
4. Validación: el nombre (ya limpio) necesita al menos 2 caracteres; el email, la forma texto@texto.texto sin espacios; el teléfono no puede ser inválido. Si algo falla: guardar UNA fila en rechazados (motivo = qué falló, datos = el JSON recibido) y responder con código HTTP 400 {"estado":"invalido","errores":["…", …]} (una lista de textos).
5. Duplicados: si ya existe un lead con el mismo email o con el mismo teléfono (dos leads sin teléfono no son duplicados), responder {"estado":"duplicado"}, sin guardar ni enviar correo. Esto incluye el doble clic: el mismo lead llegando varias veces en el mismo instante; nunca debe responder con un error.
6. Si es nuevo: guardarlo (mensaje y origen tal como llegan) y responder {"estado":"creado","id":<el id de la fila en leads>}.
7. Aviso: enviar un correo a ventas@cliente.test desde crm@cliente.test, con el asunto exacto «Nuevo lead: <nombre>» y en el cuerpo el nombre, el email, el teléfono, el mensaje y el origen. Si el correo no se puede enviar, el lead se queda guardado, la respuesta sigue siendo «creado» y se anota una fila en avisos_fallidos (lead_id y el error).

Todas las respuestas son JSON y con código 200, salvo la del punto 4.

ENTREGA: el flujo completo en UN solo bloque de código JSON, listo para importar en n8n. Lo importaremos tal cual, conectaremos las dos credenciales, lo activaremos y lo probaremos con pruebas automáticas que siguen estas reglas al pie de la letra.
