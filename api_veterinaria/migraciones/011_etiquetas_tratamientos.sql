UPDATE tratamientos
SET nombre = replace(nombre, ' (DEMO)', ''),
    indicaciones = CASE
        WHEN indicaciones = 'Ejemplo de demostración, no es una receta real. Sustituir por el plan emitido por el médico veterinario.'
        THEN 'Completar con las indicaciones emitidas por el médico veterinario.'
        ELSE indicaciones
    END
WHERE nombre IN (
    'Revisión general (DEMO)',
    'Seguimiento de bienestar (DEMO)',
    'Cuidados preventivos (DEMO)'
)
OR indicaciones = 'Ejemplo de demostración, no es una receta real. Sustituir por el plan emitido por el médico veterinario.';
