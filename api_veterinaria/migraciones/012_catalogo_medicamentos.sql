WITH medicamentos(nombre, categoria, descripcion, precio, stock, uso) AS (
    VALUES
        ('Amoxicilina veterinaria', 'medicamento', 'Producto académico de farmacia veterinaria; presentación de ejemplo.', 220.00, 20, 'Uso solo según etiqueta y bajo indicación veterinaria.'),
        ('Amoxicilina + ácido clavulánico veterinaria', 'pastilla', 'Producto académico de farmacia veterinaria; presentación de ejemplo.', 360.00, 20, 'Uso solo según etiqueta y bajo indicación veterinaria.'),
        ('Cefalexina veterinaria', 'pastilla', 'Producto académico de farmacia veterinaria; presentación de ejemplo.', 190.00, 22, 'Uso solo según etiqueta y bajo indicación veterinaria.'),
        ('Doxiciclina veterinaria', 'pastilla', 'Producto académico de farmacia veterinaria; presentación de ejemplo.', 240.00, 18, 'Uso solo según etiqueta y bajo indicación veterinaria.'),
        ('Metronidazol veterinario', 'pastilla', 'Producto académico de farmacia veterinaria; presentación de ejemplo.', 180.00, 20, 'Uso solo según etiqueta y bajo indicación veterinaria.'),
        ('Fenbendazol veterinario', 'pastilla', 'Producto académico de farmacia veterinaria; presentación de ejemplo.', 210.00, 25, 'Uso solo según etiqueta y bajo indicación veterinaria.'),
        ('Praziquantel veterinario', 'pastilla', 'Producto académico de farmacia veterinaria; presentación de ejemplo.', 160.00, 18, 'Uso solo según etiqueta y bajo indicación veterinaria.'),
        ('Pamoato de pirantel veterinario', 'pastilla', 'Producto académico de farmacia veterinaria; presentación de ejemplo.', 150.00, 24, 'Uso solo según etiqueta y bajo indicación veterinaria.'),
        ('Ivermectina veterinaria', 'medicamento', 'Producto académico de farmacia veterinaria; presentación de ejemplo.', 230.00, 22, 'Uso solo según etiqueta y bajo indicación veterinaria.'),
        ('Selamectina veterinaria', 'medicamento', 'Producto académico de farmacia veterinaria; presentación de ejemplo.', 420.00, 16, 'Uso solo según etiqueta y bajo indicación veterinaria.'),
        ('Carprofeno veterinario', 'pastilla', 'Producto académico de farmacia veterinaria; presentación de ejemplo.', 280.00, 18, 'Uso solo según etiqueta y bajo indicación veterinaria.'),
        ('Meloxicam veterinario', 'medicamento', 'Producto académico de farmacia veterinaria; presentación de ejemplo.', 195.00, 20, 'Uso solo según etiqueta y bajo indicación veterinaria.'),
        ('Firocoxib veterinario', 'pastilla', 'Producto académico de farmacia veterinaria; presentación de ejemplo.', 390.00, 16, 'Uso solo según etiqueta y bajo indicación veterinaria.'),
        ('Gabapentina veterinaria', 'pastilla', 'Producto académico de farmacia veterinaria; presentación de ejemplo.', 240.00, 20, 'Uso solo según etiqueta y bajo indicación veterinaria.'),
        ('Complejo B veterinario', 'medicamento', 'Suplemento vitamínico veterinario de ejemplo.', 135.00, 24, 'Suplemento de ejemplo; seguir la etiqueta y la valoración veterinaria.'),
        ('Cianocobalamina (vitamina B12) veterinaria', 'medicamento', 'Suplemento vitamínico veterinario de ejemplo.', 180.00, 20, 'Suplemento de ejemplo; seguir la etiqueta y la valoración veterinaria.'),
        ('Multivitamínico veterinario para perros y gatos', 'medicamento', 'Suplemento vitamínico veterinario de ejemplo.', 260.00, 22, 'Suplemento de ejemplo; seguir la etiqueta y la valoración veterinaria.'),
        ('Vitamina E veterinaria', 'medicamento', 'Suplemento vitamínico veterinario de ejemplo.', 190.00, 18, 'Suplemento de ejemplo; seguir la etiqueta y la valoración veterinaria.')
)
INSERT INTO productos_veterinarios (
    nombre, categoria, descripcion, precio, stock, activo, uso, imagen_url
)
SELECT m.nombre, m.categoria, m.descripcion, m.precio, m.stock, 1, m.uso, NULL
FROM medicamentos AS m
WHERE NOT EXISTS (
    SELECT 1
    FROM productos_veterinarios AS p
    WHERE p.nombre COLLATE NOCASE = m.nombre COLLATE NOCASE
);

WITH lotes_demo(nombre, numero_lote, proveedor, dias_vencimiento, stock) AS (
    VALUES
        ('Amoxicilina + ácido clavulánico veterinaria', 'DEMO-P2-AMCL-01', 'Proveedor de ejemplo', 20, 12),
        ('Amoxicilina + ácido clavulánico veterinaria', 'DEMO-P2-AMCL-02', 'Proveedor de ejemplo', 120, 8),
        ('Fenbendazol veterinario', 'DEMO-P2-FEN-01', 'Proveedor de ejemplo', 60, 10),
        ('Fenbendazol veterinario', 'DEMO-P2-FEN-02', 'Proveedor de ejemplo', 150, 15),
        ('Ivermectina veterinaria', 'DEMO-P2-IVE-01', 'Proveedor de ejemplo', 80, 22),
        ('Carprofeno veterinario', 'DEMO-P2-CAR-01', 'Proveedor de ejemplo', 180, 18),
        ('Complejo B veterinario', 'DEMO-P2-CB-01', 'Proveedor de ejemplo', 240, 24)
)
INSERT INTO lotes_farmacia (
    producto_id, numero_lote, proveedor, vencimiento, stock
)
SELECT p.id, l.numero_lote, l.proveedor,
       date('now', printf('+%d days', l.dias_vencimiento)), l.stock
FROM lotes_demo AS l
JOIN productos_veterinarios AS p
  ON p.nombre COLLATE NOCASE = l.nombre COLLATE NOCASE
WHERE NOT EXISTS (
    SELECT 1
    FROM lotes_farmacia AS existing
    WHERE existing.producto_id = p.id
      AND existing.numero_lote = l.numero_lote
);
