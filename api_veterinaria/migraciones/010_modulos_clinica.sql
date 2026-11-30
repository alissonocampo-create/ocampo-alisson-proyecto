CREATE TABLE IF NOT EXISTS pruebas_laboratorio (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    mascota_id INTEGER NOT NULL,
    veterinario_id INTEGER NOT NULL,
    prueba TEXT NOT NULL CHECK (length(trim(prueba)) > 0),
    solicitada_en TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        CHECK (datetime(solicitada_en) IS NOT NULL),
    estado TEXT NOT NULL DEFAULT 'solicitado'
        CHECK (estado IN ('solicitado', 'en_proceso', 'listo', 'cancelado')),
    resultado TEXT,
    resultado_en TEXT CHECK (resultado_en IS NULL OR datetime(resultado_en) IS NOT NULL),
    creada_en TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (mascota_id) REFERENCES mascotas(id) ON DELETE RESTRICT,
    FOREIGN KEY (veterinario_id) REFERENCES veterinarios(id) ON DELETE RESTRICT,
    CHECK (
        (estado = 'listo' AND resultado IS NOT NULL AND length(trim(resultado)) > 0)
        OR estado != 'listo'
    )
);

CREATE INDEX IF NOT EXISTS idx_pruebas_laboratorio_mascota_fecha
    ON pruebas_laboratorio(mascota_id, solicitada_en DESC);

CREATE TABLE IF NOT EXISTS procedimientos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    mascota_id INTEGER NOT NULL,
    veterinario_id INTEGER NOT NULL,
    procedimiento TEXT NOT NULL CHECK (length(trim(procedimiento)) > 0),
    fecha_hora TEXT NOT NULL CHECK (datetime(fecha_hora) IS NOT NULL),
    estado TEXT NOT NULL DEFAULT 'programada'
        CHECK (estado IN ('programada', 'realizada', 'cancelada')),
    notas TEXT,
    creada_en TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (mascota_id) REFERENCES mascotas(id) ON DELETE RESTRICT,
    FOREIGN KEY (veterinario_id) REFERENCES veterinarios(id) ON DELETE RESTRICT
);

CREATE INDEX IF NOT EXISTS idx_procedimientos_fecha
    ON procedimientos(fecha_hora DESC, id DESC);

CREATE TABLE IF NOT EXISTS gastos_clinica (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    concepto TEXT NOT NULL CHECK (length(trim(concepto)) > 0),
    categoria TEXT NOT NULL CHECK (
        categoria IN ('insumos', 'servicios', 'salarios', 'mantenimiento', 'alquiler', 'otro')
    ),
    monto REAL NOT NULL CHECK (monto > 0),
    fecha DATE NOT NULL CHECK (date(fecha) IS NOT NULL),
    notas TEXT,
    usuario_id INTEGER,
    creado_en TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (usuario_id) REFERENCES usuarios(id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS idx_gastos_clinica_fecha
    ON gastos_clinica(fecha DESC, id DESC);

CREATE TABLE IF NOT EXISTS auditoria (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    usuario_id INTEGER,
    metodo TEXT NOT NULL,
    ruta TEXT NOT NULL,
    estado_http INTEGER NOT NULL CHECK (estado_http BETWEEN 200 AND 399),
    creada_en TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (usuario_id) REFERENCES usuarios(id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS idx_auditoria_fecha
    ON auditoria(creada_en DESC, id DESC);
