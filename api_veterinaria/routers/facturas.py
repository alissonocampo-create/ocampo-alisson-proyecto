from datetime import date
from decimal import Decimal
import sqlite3

from fastapi import APIRouter, Depends, HTTPException, status

from database import get_db
from esquemas import FacturaEntrada, PagoFacturaEntrada

router = APIRouter(prefix="/facturas", tags=["Cobros y facturación"])


def _factura_por_id(
    connection: sqlite3.Connection, factura_id: int
) -> dict[str, object] | None:
    row = connection.execute(
        """
        SELECT f.*, d.nombre AS dueno, d.telefono,
               m.nombre AS mascota,
               ROUND(COALESCE(SUM(p.monto), 0), 2) AS pagado
        FROM facturas f
        JOIN duenos d ON d.id = f.dueno_id
        LEFT JOIN mascotas m ON m.id = f.mascota_id
        LEFT JOIN pagos_factura p ON p.factura_id = f.id
        WHERE f.id = ?
        GROUP BY f.id
        """,
        (factura_id,),
    ).fetchone()
    if row is None:
        return None
    factura = dict(row)
    factura["saldo"] = round(float(factura["total"]) - float(factura["pagado"]), 2)
    factura["estado_pago"] = (
        "pagada" if factura["saldo"] <= 0 else "parcial" if factura["pagado"] else "pendiente"
    )
    factura["pagos"] = [
        dict(payment)
        for payment in connection.execute(
            """
            SELECT id, monto, metodo, pagado_en
            FROM pagos_factura
            WHERE factura_id = ?
            ORDER BY pagado_en, id
            """,
            (factura_id,),
        ).fetchall()
    ]
    return factura


@router.get("/")
def listar_facturas(
    connection: sqlite3.Connection = Depends(get_db),
) -> list[dict[str, object]]:
    rows = connection.execute(
        """
        SELECT f.id
        FROM facturas f
        ORDER BY f.creada_en DESC, f.id DESC
        """
    ).fetchall()
    return [
        factura
        for row in rows
        if (factura := _factura_por_id(connection, row["id"])) is not None
    ]


@router.get("/{factura_id}")
def obtener_factura(
    factura_id: int,
    connection: sqlite3.Connection = Depends(get_db),
) -> dict[str, object]:
    factura = _factura_por_id(connection, factura_id)
    if factura is None:
        raise HTTPException(status_code=404, detail="No se encontró la factura.")
    return factura


@router.post("/", status_code=status.HTTP_201_CREATED)
def crear_factura(
    datos: FacturaEntrada,
    connection: sqlite3.Connection = Depends(get_db),
) -> dict[str, object]:
    connection.execute("BEGIN IMMEDIATE")
    owner = connection.execute(
        "SELECT 1 FROM duenos WHERE id = ?", (datos.dueno_id,)
    ).fetchone()
    if owner is None:
        raise HTTPException(status_code=404, detail="No se encontró el dueño.")
    if datos.mascota_id is not None and connection.execute(
        "SELECT 1 FROM mascotas WHERE id = ? AND dueno_id = ?",
        (datos.mascota_id, datos.dueno_id),
    ).fetchone() is None:
        raise HTTPException(
            status_code=404,
            detail="La mascota no existe o no pertenece a este dueño.",
        )

    product_name: str | None = None
    if datos.producto_id is not None:
        product = connection.execute(
            """
            SELECT nombre, precio, stock, activo
            FROM productos_veterinarios WHERE id = ?
            """,
            (datos.producto_id,),
        ).fetchone()
        if product is None or not product["activo"]:
            raise HTTPException(status_code=404, detail="No se encontró el producto activo.")
        if product["stock"] < datos.cantidad:
            raise HTTPException(status_code=409, detail="No hay existencias suficientes.")
        product_name = product["nombre"]
        total = (Decimal(str(product["precio"])) * datos.cantidad).quantize(
            Decimal("0.01")
        )
        concepto = product_name
    else:
        if datos.precio_servicio is None:
            raise HTTPException(
                status_code=422,
                detail="Indica el precio del servicio o selecciona un producto.",
            )
        total = datos.precio_servicio.quantize(Decimal("0.01"))
        concepto = datos.concepto

    pago_inicial = datos.pago_inicial.quantize(Decimal("0.01"))
    if pago_inicial > total:
        raise HTTPException(
            status_code=422,
            detail="El pago inicial no puede superar el total de la factura.",
        )
    if datos.producto_id is not None:
        updated = connection.execute(
            """
            UPDATE productos_veterinarios
            SET stock = stock - ?
            WHERE id = ? AND activo = 1 AND stock >= ?
            """,
            (datos.cantidad, datos.producto_id, datos.cantidad),
        )
        if updated.rowcount != 1:
            raise HTTPException(status_code=409, detail="No hay existencias suficientes.")

    cursor = connection.execute(
        """
        INSERT INTO facturas (
            dueno_id, mascota_id, producto_id, producto_nombre, concepto,
            cantidad, total
        ) VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            datos.dueno_id,
            datos.mascota_id,
            datos.producto_id,
            product_name,
            concepto,
            datos.cantidad if datos.producto_id is not None else 1,
            float(total),
        ),
    )
    factura_id = cursor.lastrowid
    folio = f"ZV-{date.today():%Y%m%d}-{factura_id:06d}"
    connection.execute(
        "UPDATE facturas SET folio = ? WHERE id = ?", (folio, factura_id)
    )
    if pago_inicial > 0:
        connection.execute(
            """
            INSERT INTO pagos_factura (factura_id, monto, metodo)
            VALUES (?, ?, ?)
            """,
            (factura_id, float(pago_inicial), datos.metodo_pago),
        )
    connection.commit()
    factura = _factura_por_id(connection, factura_id)
    if factura is None:
        raise HTTPException(status_code=500, detail="No se pudo consultar la factura.")
    return factura


@router.post("/{factura_id}/pagos", status_code=status.HTTP_201_CREATED)
def registrar_pago(
    factura_id: int,
    datos: PagoFacturaEntrada,
    connection: sqlite3.Connection = Depends(get_db),
) -> dict[str, object]:
    connection.execute("BEGIN IMMEDIATE")
    invoice = connection.execute(
        """
        SELECT f.total, ROUND(COALESCE(SUM(p.monto), 0), 2) AS pagado
        FROM facturas f
        LEFT JOIN pagos_factura p ON p.factura_id = f.id
        WHERE f.id = ?
        GROUP BY f.id
        """,
        (factura_id,),
    ).fetchone()
    if invoice is None:
        raise HTTPException(status_code=404, detail="No se encontró la factura.")
    balance = Decimal(str(invoice["total"])) - Decimal(str(invoice["pagado"]))
    amount = datos.monto.quantize(Decimal("0.01"))
    if amount > balance:
        raise HTTPException(
            status_code=422,
            detail=f"El pago no puede superar el saldo pendiente de L {balance:.2f}.",
        )
    connection.execute(
        """
        INSERT INTO pagos_factura (factura_id, monto, metodo)
        VALUES (?, ?, ?)
        """,
        (factura_id, float(amount), datos.metodo),
    )
    connection.commit()
    factura = _factura_por_id(connection, factura_id)
    if factura is None:
        raise HTTPException(status_code=500, detail="No se pudo consultar la factura.")
    return factura
