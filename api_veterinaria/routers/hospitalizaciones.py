import sqlite3
from datetime import date, datetime, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, status

from database import get_db
from esquemas import (
    AltaHospitalizacionEntrada,
    FacturarHospitalizacionEntrada,
    HospitalizacionEntrada,
    NotaHospitalizacionEntrada,
)

router = APIRouter(prefix="/hospitalizaciones", tags=["Hospitalización"])


def _hospitalizacion_por_id(
    connection: sqlite3.Connection, hospitalizacion_id: int
) -> dict[str, object] | None:
    row = connection.execute(
        """
        SELECT h.*, m.nombre AS mascota, m.especie, v.nombre AS veterinario,
               (SELECT f.id FROM facturas f WHERE f.hospitalizacion_id = h.id)
                   AS factura_id
        FROM hospitalizaciones h
        JOIN mascotas m ON m.id = h.mascota_id
        JOIN veterinarios v ON v.id = h.veterinario_id
        WHERE h.id = ?
        """,
        (hospitalizacion_id,),
    ).fetchone()
    if row is None:
        return None
    hospitalization = dict(row)
    hospitalization["notas"] = [
        dict(note)
        for note in connection.execute(
            """
            SELECT n.*, v.nombre AS veterinario
            FROM notas_hospitalizacion n
            JOIN veterinarios v ON v.id = n.veterinario_id
            WHERE n.hospitalizacion_id = ?
            ORDER BY n.registrada_en DESC, n.id DESC
            """,
            (hospitalizacion_id,),
        ).fetchall()
    ]
    return hospitalization


@router.get("/")
def listar_hospitalizaciones(
    activas: bool = False,
    connection: sqlite3.Connection = Depends(get_db),
) -> list[dict[str, object]]:
    where = "WHERE alta_en IS NULL" if activas else ""
    rows = connection.execute(
        f"""
        SELECT id FROM hospitalizaciones
        {where}
        ORDER BY (alta_en IS NULL) DESC, ingresada_en DESC, id DESC
        """
    ).fetchall()
    return [
        hospitalization
        for row in rows
        if (
            hospitalization := _hospitalizacion_por_id(connection, row["id"])
        ) is not None
    ]


@router.post("/", status_code=status.HTTP_201_CREATED)
def crear_hospitalizacion(
    datos: HospitalizacionEntrada,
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
        INSERT INTO hospitalizaciones (mascota_id, veterinario_id, motivo, espacio)
        VALUES (?, ?, ?, ?)
        """,
        (datos.mascota_id, datos.veterinario_id, datos.motivo, datos.espacio),
    )
    connection.commit()
    hospitalization = _hospitalizacion_por_id(connection, cursor.lastrowid)
    if hospitalization is None:
        raise HTTPException(
            status_code=500, detail="No se pudo consultar la hospitalización."
        )
    return hospitalization


@router.post("/{hospitalizacion_id}/notas", status_code=status.HTTP_201_CREATED)
def agregar_nota_seguimiento(
    hospitalizacion_id: int,
    datos: NotaHospitalizacionEntrada,
    connection: sqlite3.Connection = Depends(get_db),
) -> dict[str, object]:
    hospitalization = connection.execute(
        "SELECT alta_en FROM hospitalizaciones WHERE id = ?",
        (hospitalizacion_id,),
    ).fetchone()
    if hospitalization is None:
        raise HTTPException(status_code=404, detail="No se encontró la hospitalización.")
    if hospitalization["alta_en"] is not None:
        raise HTTPException(
            status_code=409,
            detail="No se pueden agregar notas a un paciente dado de alta.",
        )
    if connection.execute(
        "SELECT 1 FROM veterinarios WHERE id = ? AND activo = 1",
        (datos.veterinario_id,),
    ).fetchone() is None:
        raise HTTPException(status_code=404, detail="No se encontró el veterinario.")
    connection.execute(
        """
        INSERT INTO notas_hospitalizacion (
            hospitalizacion_id, veterinario_id, temperatura_c, peso_kg, nota
        ) VALUES (?, ?, ?, ?, ?)
        """,
        (
            hospitalizacion_id,
            datos.veterinario_id,
            datos.temperatura_c,
            datos.peso_kg,
            datos.nota,
        ),
    )
    connection.commit()
    updated = _hospitalizacion_por_id(connection, hospitalizacion_id)
    if updated is None:
        raise HTTPException(
            status_code=500, detail="No se pudo consultar la hospitalización."
        )
    return updated


@router.post("/{hospitalizacion_id}/alta")
def dar_alta_hospitalizacion(
    hospitalizacion_id: int,
    datos: AltaHospitalizacionEntrada,
    connection: sqlite3.Connection = Depends(get_db),
) -> dict[str, object]:
    connection.execute("BEGIN IMMEDIATE")
    try:
        stay = connection.execute(
            """
            SELECT h.alta_en, h.mascota_id, m.dueno_id, m.nombre AS mascota,
                   (SELECT f.id FROM facturas f WHERE f.hospitalizacion_id = h.id)
                       AS factura_id
            FROM hospitalizaciones h
            JOIN mascotas m ON m.id = h.mascota_id
            WHERE h.id = ?
            """,
            (hospitalizacion_id,),
        ).fetchone()
        if stay is None:
            raise HTTPException(
                status_code=404, detail="No se encontró la hospitalización."
            )

        if stay["factura_id"] is not None:
            if stay["alta_en"] is None:
                raise HTTPException(
                    status_code=409,
                    detail="La hospitalización tiene una factura pero no el alta.",
                )
            connection.commit()
        else:
            if stay["alta_en"] is None:
                now = datetime.now(timezone.utc).replace(
                    tzinfo=None, microsecond=0
                ).isoformat(sep=" ")
                updated = connection.execute(
                    """
                    UPDATE hospitalizaciones
                    SET alta_en = ?, resumen_alta = ?
                    WHERE id = ? AND alta_en IS NULL
                    """,
                    (now, datos.resumen_alta, hospitalizacion_id),
                )
                if updated.rowcount != 1:
                    raise HTTPException(
                        status_code=409,
                        detail="Este paciente ya tiene el alta registrada.",
                    )

            total = datos.precio_servicio.quantize(Decimal("0.01"))
            cursor = connection.execute(
                """
                INSERT INTO facturas (
                    dueno_id, mascota_id, concepto, cantidad, total,
                    hospitalizacion_id
                ) VALUES (?, ?, ?, 1, ?, ?)
                """,
                (
                    stay["dueno_id"],
                    stay["mascota_id"],
                    f"Hospitalización de {stay['mascota']}",
                    float(total),
                    hospitalizacion_id,
                ),
            )
            factura_id = cursor.lastrowid
            folio = f"ZV-{date.today():%Y%m%d}-{factura_id:06d}"
            connection.execute(
                "UPDATE facturas SET folio = ? WHERE id = ?",
                (folio, factura_id),
            )
            connection.commit()
    except Exception:
        connection.rollback()
        raise

    hospitalization = _hospitalizacion_por_id(connection, hospitalizacion_id)
    if hospitalization is None:
        raise HTTPException(
            status_code=500, detail="No se pudo consultar la hospitalización."
        )
    return hospitalization


@router.post("/{hospitalizacion_id}/facturar", status_code=status.HTTP_201_CREATED)
def facturar_hospitalizacion(
    hospitalizacion_id: int,
    datos: FacturarHospitalizacionEntrada,
    connection: sqlite3.Connection = Depends(get_db),
) -> dict[str, object]:
    connection.execute("BEGIN IMMEDIATE")
    stay = connection.execute(
        """
        SELECT h.alta_en, h.mascota_id, m.dueno_id, m.nombre AS mascota,
               (SELECT f.id FROM facturas f WHERE f.hospitalizacion_id = h.id)
                   AS factura_id
        FROM hospitalizaciones h
        JOIN mascotas m ON m.id = h.mascota_id
        WHERE h.id = ?
        """,
        (hospitalizacion_id,),
    ).fetchone()
    if stay is None:
        raise HTTPException(status_code=404, detail="No se encontró la hospitalización.")
    if stay["alta_en"] is None:
        raise HTTPException(
            status_code=409,
            detail="Registra el alta antes de facturar la hospitalización.",
        )
    if stay["factura_id"] is not None:
        raise HTTPException(
            status_code=409, detail="Esta hospitalización ya tiene una factura."
        )
    total = datos.precio_servicio.quantize(Decimal("0.01"))
    pago_inicial = datos.pago_inicial.quantize(Decimal("0.01"))
    if pago_inicial > total:
        raise HTTPException(
            status_code=422,
            detail="El abono inicial no puede superar el total de la factura.",
        )
    cursor = connection.execute(
        """
        INSERT INTO facturas (
            dueno_id, mascota_id, concepto, cantidad, total, hospitalizacion_id
        ) VALUES (?, ?, ?, 1, ?, ?)
        """,
        (
            stay["dueno_id"],
            stay["mascota_id"],
            f"Hospitalización de {stay['mascota']}",
            float(total),
            hospitalizacion_id,
        ),
    )
    factura_id = cursor.lastrowid
    folio = f"ZV-{date.today():%Y%m%d}-{factura_id:06d}"
    connection.execute("UPDATE facturas SET folio = ? WHERE id = ?", (folio, factura_id))
    if pago_inicial > 0:
        connection.execute(
            """
            INSERT INTO pagos_factura (factura_id, monto, metodo)
            VALUES (?, ?, ?)
            """,
            (factura_id, float(pago_inicial), datos.metodo_pago),
        )
    connection.commit()
    return {
        "id": factura_id,
        "folio": folio,
        "hospitalizacion_id": hospitalizacion_id,
        "total": float(total),
        "pagado": float(pago_inicial),
    }
