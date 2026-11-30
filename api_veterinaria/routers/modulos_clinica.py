import sqlite3
from datetime import date, datetime, timedelta
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status

from database import get_db
from esquemas import (
    GastoClinicaEntrada,
    ProcedimientoEntrada,
    PruebaLaboratorioEntrada,
    ResultadoLaboratorioEntrada,
)

router = APIRouter(tags=["Operaciones clínicas"])


@router.get("/laboratorio/")
def listar_pruebas_laboratorio(
    connection: sqlite3.Connection = Depends(get_db),
) -> list[dict[str, object]]:
    rows = connection.execute(
        """
        SELECT l.*, m.nombre AS mascota, m.especie, v.nombre AS veterinario
        FROM pruebas_laboratorio l
        JOIN mascotas m ON m.id = l.mascota_id
        JOIN veterinarios v ON v.id = l.veterinario_id
        ORDER BY l.solicitada_en DESC, l.id DESC
        """
    ).fetchall()
    return [dict(row) for row in rows]


@router.post("/laboratorio/", status_code=status.HTTP_201_CREATED)
def crear_prueba_laboratorio(
    datos: PruebaLaboratorioEntrada,
    connection: sqlite3.Connection = Depends(get_db),
) -> dict[str, object]:
    if connection.execute(
        "SELECT 1 FROM mascotas WHERE id = ?", (datos.mascota_id,)
    ).fetchone() is None:
        raise HTTPException(status_code=404, detail="No se encontró la mascota.")
    if connection.execute(
        "SELECT 1 FROM veterinarios WHERE id = ? AND activo = 1",
        (datos.veterinario_id,),
    ).fetchone() is None:
        raise HTTPException(status_code=404, detail="No se encontró el veterinario.")
    cursor = connection.execute(
        """
        INSERT INTO pruebas_laboratorio (mascota_id, veterinario_id, prueba)
        VALUES (?, ?, ?)
        """,
        (datos.mascota_id, datos.veterinario_id, datos.prueba),
    )
    connection.commit()
    row = connection.execute(
        """
        SELECT l.*, m.nombre AS mascota, m.especie, v.nombre AS veterinario
        FROM pruebas_laboratorio l
        JOIN mascotas m ON m.id = l.mascota_id
        JOIN veterinarios v ON v.id = l.veterinario_id
        WHERE l.id = ?
        """,
        (cursor.lastrowid,),
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=500, detail="No se pudo consultar el análisis.")
    return dict(row)


@router.put("/laboratorio/{prueba_id}")
def actualizar_resultado_laboratorio(
    prueba_id: int,
    datos: ResultadoLaboratorioEntrada,
    connection: sqlite3.Connection = Depends(get_db),
) -> dict[str, object]:
    existing = connection.execute(
        "SELECT id FROM pruebas_laboratorio WHERE id = ?", (prueba_id,)
    ).fetchone()
    if existing is None:
        raise HTTPException(status_code=404, detail="No se encontró el análisis.")
    completed_at = (
        datetime.now().isoformat(sep=" ", timespec="seconds")
        if datos.estado == "listo"
        else None
    )
    connection.execute(
        """
        UPDATE pruebas_laboratorio
        SET estado = ?, resultado = ?, resultado_en = ?
        WHERE id = ?
        """,
        (datos.estado, datos.resultado, completed_at, prueba_id),
    )
    connection.commit()
    row = connection.execute(
        """
        SELECT l.*, m.nombre AS mascota, m.especie, v.nombre AS veterinario
        FROM pruebas_laboratorio l
        JOIN mascotas m ON m.id = l.mascota_id
        JOIN veterinarios v ON v.id = l.veterinario_id
        WHERE l.id = ?
        """,
        (prueba_id,),
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=500, detail="No se pudo consultar el análisis.")
    return dict(row)


@router.get("/procedimientos/")
def listar_procedimientos(
    connection: sqlite3.Connection = Depends(get_db),
) -> list[dict[str, object]]:
    rows = connection.execute(
        """
        SELECT p.*, m.nombre AS mascota, m.especie, v.nombre AS veterinario
        FROM procedimientos p
        JOIN mascotas m ON m.id = p.mascota_id
        JOIN veterinarios v ON v.id = p.veterinario_id
        ORDER BY p.fecha_hora DESC, p.id DESC
        """
    ).fetchall()
    return [dict(row) for row in rows]


@router.post("/procedimientos/", status_code=status.HTTP_201_CREATED)
def crear_procedimiento(
    datos: ProcedimientoEntrada,
    connection: sqlite3.Connection = Depends(get_db),
) -> dict[str, object]:
    if connection.execute(
        "SELECT 1 FROM mascotas WHERE id = ?", (datos.mascota_id,)
    ).fetchone() is None:
        raise HTTPException(status_code=404, detail="No se encontró la mascota.")
    if connection.execute(
        "SELECT 1 FROM veterinarios WHERE id = ? AND activo = 1",
        (datos.veterinario_id,),
    ).fetchone() is None:
        raise HTTPException(status_code=404, detail="No se encontró el veterinario.")
    cursor = connection.execute(
        """
        INSERT INTO procedimientos (
            mascota_id, veterinario_id, procedimiento, fecha_hora,
            tipo_anestesia, duracion_minutos, estado, notas
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            datos.mascota_id,
            datos.veterinario_id,
            datos.procedimiento,
            datos.fecha_hora.isoformat(sep=" ", timespec="minutes"),
            datos.tipo_anestesia,
            datos.duracion_minutos,
            datos.estado,
            datos.notas,
        ),
    )
    connection.commit()
    return _procedimiento_por_id(connection, cursor.lastrowid)


@router.put("/procedimientos/{procedimiento_id}")
def actualizar_procedimiento(
    procedimiento_id: int,
    datos: ProcedimientoEntrada,
    connection: sqlite3.Connection = Depends(get_db),
) -> dict[str, object]:
    if connection.execute(
        "SELECT 1 FROM mascotas WHERE id = ?", (datos.mascota_id,)
    ).fetchone() is None:
        raise HTTPException(status_code=404, detail="No se encontró la mascota.")
    if connection.execute(
        "SELECT 1 FROM veterinarios WHERE id = ? AND activo = 1",
        (datos.veterinario_id,),
    ).fetchone() is None:
        raise HTTPException(status_code=404, detail="No se encontró el veterinario.")
    cursor = connection.execute(
        """
        UPDATE procedimientos
        SET mascota_id = ?, veterinario_id = ?, procedimiento = ?,
            fecha_hora = ?, tipo_anestesia = ?, duracion_minutos = ?,
            estado = ?, notas = ?
        WHERE id = ?
        """,
        (
            datos.mascota_id,
            datos.veterinario_id,
            datos.procedimiento,
            datos.fecha_hora.isoformat(sep=" ", timespec="minutes"),
            datos.tipo_anestesia,
            datos.duracion_minutos,
            datos.estado,
            datos.notas,
            procedimiento_id,
        ),
    )
    if cursor.rowcount == 0:
        raise HTTPException(status_code=404, detail="No se encontró el procedimiento.")
    connection.commit()
    return _procedimiento_por_id(connection, procedimiento_id)


def _procedimiento_por_id(
    connection: sqlite3.Connection, procedimiento_id: int
) -> dict[str, object]:
    row = connection.execute(
        """
        SELECT p.*, m.nombre AS mascota, m.especie, v.nombre AS veterinario
        FROM procedimientos p
        JOIN mascotas m ON m.id = p.mascota_id
        JOIN veterinarios v ON v.id = p.veterinario_id
        WHERE p.id = ?
        """,
        (procedimiento_id,),
    ).fetchone()
    if row is None:
        raise HTTPException(
            status_code=500, detail="No se pudo consultar el procedimiento."
        )
    return dict(row)


@router.get("/gastos-clinica/")
def listar_gastos_clinica(
    desde: date | None = None,
    hasta: date | None = None,
    connection: sqlite3.Connection = Depends(get_db),
) -> list[dict[str, object]]:
    conditions: list[str] = []
    values: list[str] = []
    if desde is not None:
        conditions.append("g.fecha >= ?")
        values.append(desde.isoformat())
    if hasta is not None:
        conditions.append("g.fecha <= ?")
        values.append(hasta.isoformat())
    where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    rows = connection.execute(
        f"""
        SELECT g.*, u.nombre_usuario AS usuario
        FROM gastos_clinica g
        LEFT JOIN usuarios u ON u.id = g.usuario_id
        {where}
        ORDER BY g.fecha DESC, g.id DESC
        """,
        values,
    ).fetchall()
    return [dict(row) for row in rows]


@router.post("/gastos-clinica/", status_code=status.HTTP_201_CREATED)
def crear_gasto_clinica(
    datos: GastoClinicaEntrada,
    request: Request,
    connection: sqlite3.Connection = Depends(get_db),
) -> dict[str, object]:
    usuario_id = request.state.user["id"]
    cursor = connection.execute(
        """
        INSERT INTO gastos_clinica (
            concepto, categoria, monto, fecha, notas, usuario_id, proveedor, metodo_pago
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            datos.concepto,
            datos.categoria,
            float(datos.monto.quantize(Decimal("0.01"))),
            datos.fecha.isoformat(),
            datos.notas,
            usuario_id,
            datos.proveedor,
            datos.metodo_pago,
        ),
    )
    connection.commit()
    row = connection.execute(
        "SELECT * FROM gastos_clinica WHERE id = ?", (cursor.lastrowid,)
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=500, detail="No se pudo consultar el gasto.")
    return dict(row)


@router.get("/recordatorios/")
def listar_recordatorios(
    dias: int = Query(default=30, ge=1, le=365),
    connection: sqlite3.Connection = Depends(get_db),
) -> list[dict[str, object]]:
    today = date.today()
    appointment_limit = datetime.combine(today + timedelta(days=14), datetime.max.time())
    vaccine_limit = (today + timedelta(days=dias)).isoformat()
    reminders: list[dict[str, object]] = []

    appointments = connection.execute(
        """
        SELECT c.fecha_hora AS fecha, m.nombre AS mascota, c.motivo AS detalle,
               'cita' AS tipo
        FROM citas c
        JOIN mascotas m ON m.id = c.mascota_id
        WHERE c.estado = 'programada'
          AND datetime(c.fecha_hora) BETWEEN datetime('now') AND ?
        """,
        (appointment_limit.isoformat(sep=" "),),
    ).fetchall()
    for row in appointments:
        reminder = dict(row)
        reminder["titulo"] = f"Cita · {reminder['mascota']}"
        reminder["estado"] = "hoy" if str(reminder["fecha"])[:10] == today.isoformat() else "pendiente"
        reminders.append(reminder)

    vaccines = connection.execute(
        """
        SELECT va.proxima_dosis AS fecha, m.nombre AS mascota,
               va.vacuna AS detalle, 'vacuna' AS tipo
        FROM vacunas_aplicadas va
        JOIN mascotas m ON m.id = va.mascota_id
        WHERE va.proxima_dosis IS NOT NULL
          AND va.proxima_dosis = (
              SELECT MAX(ultima.proxima_dosis)
              FROM vacunas_aplicadas ultima
              WHERE ultima.mascota_id = va.mascota_id
                AND ultima.vacuna = va.vacuna
                AND ultima.proxima_dosis IS NOT NULL
          )
          AND va.proxima_dosis <= ?
        """,
        (vaccine_limit,),
    ).fetchall()
    for row in vaccines:
        reminder = dict(row)
        reminder["titulo"] = f"Vacuna · {reminder['mascota']}"
        reminder["estado"] = "vencido" if reminder["fecha"] < today.isoformat() else "pendiente"
        reminders.append(reminder)

    followups = connection.execute(
        """
        SELECT c.proxima_revision AS fecha, m.nombre AS mascota,
               c.motivo AS detalle, 'revision' AS tipo
        FROM consultas c
        JOIN mascotas m ON m.id = c.mascota_id
        WHERE c.proxima_revision IS NOT NULL
          AND c.proxima_revision <= ?
          AND c.id = (
              SELECT MAX(ultima.id)
              FROM consultas ultima
              WHERE ultima.mascota_id = c.mascota_id
                AND ultima.proxima_revision IS NOT NULL
          )
        """,
        (vaccine_limit,),
    ).fetchall()
    for row in followups:
        reminder = dict(row)
        reminder["titulo"] = f"Revisión clínica · {reminder['mascota']}"
        reminder["estado"] = "vencido" if reminder["fecha"] < today.isoformat() else "pendiente"
        reminders.append(reminder)

    return sorted(reminders, key=lambda reminder: (reminder["fecha"], reminder["tipo"]))


@router.get("/gastos-clinica/resumen")
def resumen_gastos_clinica(
    desde: date | None = None,
    hasta: date | None = None,
    connection: sqlite3.Connection = Depends(get_db),
) -> dict[str, object]:
    conditions: list[str] = []
    values: list[str] = []
    if desde is not None:
        conditions.append("fecha >= ?")
        values.append(desde.isoformat())
    if hasta is not None:
        conditions.append("fecha <= ?")
        values.append(hasta.isoformat())
    where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    total = connection.execute(
        f"SELECT COUNT(*) AS cantidad, ROUND(COALESCE(SUM(monto), 0), 2) AS monto "
        f"FROM gastos_clinica {where}",
        values,
    ).fetchone()
    categories = connection.execute(
        f"""
        SELECT categoria, ROUND(SUM(monto), 2) AS monto
        FROM gastos_clinica {where}
        GROUP BY categoria ORDER BY monto DESC
        """,
        values,
    ).fetchall()
    return {
        "cantidad": total["cantidad"],
        "monto": total["monto"],
        "por_categoria": [dict(row) for row in categories],
    }


@router.get("/auditoria/")
def listar_auditoria(
    limite: int = Query(default=100, ge=1, le=500),
    connection: sqlite3.Connection = Depends(get_db),
) -> list[dict[str, object]]:
    rows = connection.execute(
        """
        SELECT a.*, COALESCE(u.nombre_usuario, 'Usuario eliminado') AS usuario
        FROM auditoria a
        LEFT JOIN usuarios u ON u.id = a.usuario_id
        ORDER BY a.creada_en DESC, a.id DESC
        LIMIT ?
        """,
        (limite,),
    ).fetchall()
    return [dict(row) for row in rows]
