CREATE TABLE IF NOT EXISTS consultas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    mascota_id INTEGER NOT NULL,
    veterinario_id INTEGER NOT NULL,
    cita_id INTEGER UNIQUE,
    fecha_hora TEXT NOT NULL CHECK (datetime(fecha_hora) IS NOT NULL),
    peso_kg REAL CHECK (peso_kg IS NULL OR peso_kg > 0),
    temperatura_c REAL CHECK (temperatura_c IS NULL OR temperatura_c > 0),
    motivo TEXT NOT NULL CHECK (length(trim(motivo)) > 0),
    hallazgos TEXT,
    diagnostico TEXT,
    indicaciones TEXT,
    proxima_revision TEXT CHECK (
        proxima_revision IS NULL OR date(proxima_revision) IS NOT NULL
    ),
    creado_en TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (mascota_id) REFERENCES mascotas(id) ON DELETE RESTRICT,
    FOREIGN KEY (veterinario_id) REFERENCES veterinarios(id) ON DELETE RESTRICT,
    FOREIGN KEY (cita_id) REFERENCES citas(id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS idx_consultas_mascota_fecha
    ON consultas(mascota_id, fecha_hora DESC);

CREATE TABLE IF NOT EXISTS facturas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    folio TEXT UNIQUE,
    dueno_id INTEGER NOT NULL,
    mascota_id INTEGER,
    producto_id INTEGER,
    producto_nombre TEXT,
    concepto TEXT NOT NULL CHECK (length(trim(concepto)) > 0),
    cantidad INTEGER NOT NULL DEFAULT 1 CHECK (cantidad > 0),
    total REAL NOT NULL CHECK (total >= 0),
    creada_en TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (dueno_id) REFERENCES duenos(id) ON DELETE RESTRICT,
    FOREIGN KEY (mascota_id) REFERENCES mascotas(id) ON DELETE SET NULL,
    FOREIGN KEY (producto_id) REFERENCES productos_veterinarios(id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS idx_facturas_dueno_fecha
    ON facturas(dueno_id, creada_en DESC);

CREATE TABLE IF NOT EXISTS pagos_factura (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    factura_id INTEGER NOT NULL,
    monto REAL NOT NULL CHECK (monto > 0),
    metodo TEXT NOT NULL CHECK (metodo IN ('efectivo', 'tarjeta', 'transferencia')),
    pagado_en TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (factura_id) REFERENCES facturas(id) ON DELETE RESTRICT
);

CREATE INDEX IF NOT EXISTS idx_pagos_factura_fecha
    ON pagos_factura(factura_id, pagado_en);
