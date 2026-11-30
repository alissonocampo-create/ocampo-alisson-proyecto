"""Schema and academic sample-data migration for clinic expenses."""

from __future__ import annotations

import sqlite3
from datetime import date, timedelta


VERSION = "013_gastos_clinica"


def migrar_gastos_clinica(connection: sqlite3.Connection) -> None:
    """Extend expense fields/categories while preserving existing records."""
    connection.execute(
        "CREATE TABLE IF NOT EXISTS migraciones_esquema (version TEXT PRIMARY KEY)"
    )
    applied = connection.execute(
        "SELECT 1 FROM migraciones_esquema WHERE version = ?", (VERSION,)
    ).fetchone()
    if applied:
        return

    connection.execute("PRAGMA foreign_keys = OFF")
    try:
        connection.execute("BEGIN IMMEDIATE")
        connection.execute("DROP TABLE IF EXISTS gastos_clinica_nueva")
        connection.execute(
            """
            CREATE TABLE gastos_clinica_nueva (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                concepto TEXT NOT NULL CHECK (length(trim(concepto)) > 0),
                categoria TEXT NOT NULL CHECK (
                    categoria IN (
                        'insumos', 'medicamentos', 'servicios', 'salarios',
                        'mantenimiento', 'alquiler', 'transporte', 'otro'
                    )
                ),
                monto REAL NOT NULL CHECK (monto > 0),
                fecha DATE NOT NULL CHECK (date(fecha) IS NOT NULL),
                notas TEXT,
                usuario_id INTEGER,
                creado_en TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                proveedor TEXT CHECK (
                    proveedor IS NULL OR length(trim(proveedor)) BETWEEN 1 AND 160
                ),
                metodo_pago TEXT CHECK (
                    metodo_pago IS NULL OR metodo_pago IN (
                        'efectivo', 'tarjeta', 'transferencia'
                    )
                ),
                FOREIGN KEY (usuario_id) REFERENCES usuarios(id) ON DELETE SET NULL
            )
            """
        )
        connection.execute(
            """
            INSERT INTO gastos_clinica_nueva (
                id, concepto, categoria, monto, fecha, notas, usuario_id, creado_en
            )
            SELECT id, concepto, categoria, monto, fecha, notas, usuario_id, creado_en
            FROM gastos_clinica
            """
        )
        connection.execute("DROP TABLE gastos_clinica")
        connection.execute(
            "ALTER TABLE gastos_clinica_nueva RENAME TO gastos_clinica"
        )
        connection.execute(
            "CREATE INDEX idx_gastos_clinica_fecha "
            "ON gastos_clinica(fecha DESC, id DESC)"
        )

        today = date.today()
        examples = [
            (
                "Material de curacion (ejemplo)",
                "insumos",
                850.00,
                (today - timedelta(days=2)).isoformat(),
                "DATO DE EJEMPLO - Punto 9: registro academico.",
                "Suministros veterinarios de ejemplo",
                "efectivo",
            ),
            (
                "Medicamentos para farmacia (ejemplo)",
                "medicamentos",
                1240.00,
                (today - timedelta(days=14)).isoformat(),
                "DATO DE EJEMPLO - Punto 9: registro academico.",
                "Distribuidora veterinaria de ejemplo",
                "transferencia",
            ),
            (
                "Pago de servicio de internet (ejemplo)",
                "servicios",
                720.00,
                (today - timedelta(days=38)).isoformat(),
                "DATO DE EJEMPLO - Punto 9: registro academico.",
                "Proveedor de servicios de ejemplo",
                "tarjeta",
            ),
            (
                "Mantenimiento de equipo (ejemplo)",
                "mantenimiento",
                1650.00,
                (today - timedelta(days=76)).isoformat(),
                "DATO DE EJEMPLO - Punto 9: registro academico.",
                "Taller de ejemplo",
                "efectivo",
            ),
            (
                "Traslado de suministros (ejemplo)",
                "transporte",
                430.00,
                (today - timedelta(days=125)).isoformat(),
                "DATO DE EJEMPLO - Punto 9: registro academico.",
                "Servicio de transporte de ejemplo",
                "transferencia",
            ),
        ]
        connection.executemany(
            """
            INSERT INTO gastos_clinica (
                concepto, categoria, monto, fecha, notas, proveedor, metodo_pago
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            examples,
        )
        connection.execute(
            "INSERT INTO migraciones_esquema (version) VALUES (?)", (VERSION,)
        )
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.execute("PRAGMA foreign_keys = ON")
