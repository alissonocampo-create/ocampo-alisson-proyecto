CREATE TABLE IF NOT EXISTS hospitalizaciones (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    mascota_id INTEGER NOT NULL,
    veterinario_id INTEGER NOT NULL,
    motivo TEXT NOT NULL CHECK (length(trim(motivo)) > 0),
    espacio TEXT NOT NULL CHECK (length(trim(espacio)) > 0),
    ingresada_en TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        CHECK (datetime(ingresada_en) IS NOT NULL),
    alta_en TEXT CHECK (alta_en IS NULL OR datetime(alta_en) IS NOT NULL),
    resumen_alta TEXT,
    FOREIGN KEY (mascota_id) REFERENCES mascotas(id) ON DELETE RESTRICT,
    FOREIGN KEY (veterinario_id) REFERENCES veterinarios(id) ON DELETE RESTRICT,
    CHECK (alta_en IS NULL OR alta_en >= ingresada_en)
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_hospitalizacion_paciente_activo
    ON hospitalizaciones(mascota_id)
    WHERE alta_en IS NULL;

CREATE INDEX IF NOT EXISTS idx_hospitalizacion_estado_fecha
    ON hospitalizaciones(alta_en, ingresada_en DESC);

CREATE TABLE IF NOT EXISTS notas_hospitalizacion (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    hospitalizacion_id INTEGER NOT NULL,
    veterinario_id INTEGER NOT NULL,
    registrada_en TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    temperatura_c REAL CHECK (temperatura_c IS NULL OR temperatura_c > 0),
    peso_kg REAL CHECK (peso_kg IS NULL OR peso_kg > 0),
    nota TEXT NOT NULL CHECK (length(trim(nota)) > 0),
    FOREIGN KEY (hospitalizacion_id)
        REFERENCES hospitalizaciones(id) ON DELETE CASCADE,
    FOREIGN KEY (veterinario_id) REFERENCES veterinarios(id) ON DELETE RESTRICT
);

CREATE INDEX IF NOT EXISTS idx_notas_hospitalizacion_fecha
    ON notas_hospitalizacion(hospitalizacion_id, registrada_en DESC);
