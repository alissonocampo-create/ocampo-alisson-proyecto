import sqlite3
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, status

from database import get_db
from esquemas import ConsultaEntrada

router = APIRouter(prefix="/consultas", tags=["Historial clínico"])


def _consulta_por_id(
    connection: sqlite3.Connection, consulta_id: int
) -> dict[str, object] | None:
    row = connection.execute(
        """
        SELECT c.*, m.nombre AS mascota, v.nombre AS veterinario
        FROM consultas c
        JOIN mascotas m ON m.id = c.mascota_id
        JOIN veterinarios v ON v.id = c.veterinario_id
        WHERE c.id = ?
        """,
        (consulta_id,),
    ).fetchone()
    return dict(row) if row is not None else None


@router.get("/")
def listar_consultas(
    mascota_id: int | None = None,
    desde: date | None = None,
    hasta: date | None = None,
    connection: sqlite3.Connection = Depends(get_db),
) -> list[dict[str, object]]:
    conditions: list[str] = []
    values: list[int | str] = []
    if mascota_id is not None:
        conditions.append("c.mascota_id = ?")
        values.append(mascota_id)
    if desde is not None:
        conditions.append("date(c.fecha_hora) >= ?")
        values.append(desde.isoformat())
    if hasta is not None:
        conditions.append("date(c.fecha_hora) <= ?")
        values.append(hasta.isoformat())
    where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    rows = connection.execute(
        f"""
        SELECT c.*, m.nombre AS mascota, v.nombre AS veterinario
        FROM consultas c
        JOIN mascotas m ON m.id = c.mascota_id
        JOIN veterinarios v ON v.id = c.veterinario_id
        {where}
        ORDER BY c.fecha_hora DESC, c.id DESC
        """,
        values,
    ).fetchall()
    return [dict(row) for row in rows]


@router.post("/", status_code=status.HTTP_201_CREATED)
def crear_consulta(
    datos: ConsultaEntrada,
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
    if datos.cita_id is not None:
        appointment = connection.execute(
            "SELECT mascota_id FROM citas WHERE id = ?", (datos.cita_id,)
        ).fetchone()
        if appointment is None or appointment["mascota_id"] != datos.mascota_id:
            raise HTTPException(
                status_code=404,
                detail="La cita no existe o no corresponde a esta mascota.",
            )

    cursor = connection.execute(
        """
        INSERT INTO consultas (
            mascota_id, veterinario_id, cita_id, fecha_hora, peso_kg,
            temperatura_c, motivo, hallazgos, diagnostico, indicaciones,
            proxima_revision
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            datos.mascota_id,
            datos.veterinario_id,
            datos.cita_id,
            datos.fecha_hora.isoformat(sep=" ", timespec="minutes"),
            datos.peso_kg,
            datos.temperatura_c,
            datos.motivo,
            datos.hallazgos,
            datos.diagnostico,
            datos.indicaciones,
            datos.proxima_revision.isoformat() if datos.proxima_revision else None,
        ),
    )
    connection.commit()
    consulta = _consulta_por_id(connection, cursor.lastrowid)
    if consulta is None:
        raise HTTPException(status_code=500, detail="No se pudo consultar el registro.")
    return consulta
