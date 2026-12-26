-- Tablas del CRM de leads (las mismas que se describen en el encargo).
DROP TABLE IF EXISTS avisos_fallidos;
DROP TABLE IF EXISTS rechazados;
DROP TABLE IF EXISTS leads;

CREATE TABLE leads (
  id         SERIAL PRIMARY KEY,
  nombre     TEXT NOT NULL,
  email      TEXT NOT NULL UNIQUE,
  telefono   TEXT UNIQUE,
  mensaje    TEXT,
  origen     TEXT,
  creado_en  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE rechazados (
  id         SERIAL PRIMARY KEY,
  motivo     TEXT NOT NULL,
  datos      JSONB,
  creado_en  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE avisos_fallidos (
  id         SERIAL PRIMARY KEY,
  lead_id    INTEGER REFERENCES leads(id),
  error      TEXT,
  creado_en  TIMESTAMPTZ NOT NULL DEFAULT now()
);
