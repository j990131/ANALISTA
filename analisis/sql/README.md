# Export SICAR: venta mensual por SKU × segmento de cliente × tienda

Objetivo: medir **estacionalidad real** y **segmento real de cliente** (estudiante / clínica / doctor / mostrador),
para reemplazar los supuestos de `../clasificacion_productos_segmento_tienda_temporada.xlsx`.

## Archivos
| Archivo | Qué hace | Granularidad |
|---|---|---|
| `00_setup_segmento_cliente.sql` | Parámetros + tabla **TEMPORAL** `tmp_cli_seg` con el segmento de cada cliente (no modifica la BD) | cliente |
| `01_venta_mensual_sku_segmento.sql` | Base de estacionalidad y mix | tienda × año × mes × SKU × segmento × grupo |
| `02_clientes_segmentados.sql` | Auditoría de reglas + top clientes | cliente |
| `03_resumen_mensual_segmento.sql` | Curva estacional rápida | tienda × año-mes × segmento × departamento |
| `exportar_sicar.ps1` | Corre 01–03 en las 7 tiendas → `export\*.tsv` | — |
| `tiendas.example.csv` | Plantilla de conexiones (copiar a `tiendas.csv`, ignorado por git) | — |

## Cómo se liga el cliente a la venta (esquema SICAR)
`venta` **no tiene** `cli_id`. Se resuelve: `venta.tic_id → ticket.cli_id`, `venta.not_id → nota.cli_id`,
`venta.rem_id → remision.cli_id`; si no hay ninguno → cliente 1 (Público en general).

## Reglas de segmento (en orden)
1. **MOSTRADOR**: cli_id = 1, "PÚBLICO EN GENERAL", "SIN FACTURA", RFC genérico `XAXX010101000` / `XEXX010101000`.
2. **ESTUDIANTE**: `grupocliente` escolar (UABC Otay/Valle/Mexicali, Xochicalco, Durango, UNUS, Rosaritense, Univ. de Mexicali, institutos, diplomados) o nombre con "ESTUDIANTE/ALUMNO" o `eduNivel` lleno.
3. **CLINICA**: RFC de 12 caracteres (persona moral) o razón social / palabras: CLÍNICA, CONSULTORIO, HOSPITAL, SERVICIOS, DENTAL, ODONTO, ORTHO, SA DE CV, S DE RL, SC…
4. **DOCTOR**: el resto (persona física registrada).

Probado con MariaDB sobre los dumps de muestra (ALM, MXL, REDES, TIJ) y con 11 clientes sintéticos.

## Ejecutar
**PowerShell (las 7 tiendas):**
```powershell
Copy-Item tiendas.example.csv tiendas.csv   # llenar host / usuario
.\exportar_sicar.ps1 -Desde 2023-01-01 -Hasta 2027-01-01
```
**MySQL Workbench (una tienda):** abre una pestaña nueva, pega `00_setup…` y luego `01_…` en la **misma pestaña**, ejecuta todo (⚡), y exporta la rejilla a CSV.

## Notas
- Excluye canceladas (`venta.status = -1`) y ventas por ajuste (`ventaPorAjuste = 1`).
- **No** descuenta devoluciones por nota de crédito (`ventanotacredito`).
- **Ventas de mostrador:** si "MOSTRADOR" pesa mucho (> 40 %), el segmento solo es confiable para los clientes registrados. Lo que lo arregla de raíz es capturar al cliente o asignarle un `grupocliente` en caja.
- "CINEO Diplomado ENDO" (TIJ) cae en ESTUDIANTE (es posgrado). Si lo quieres como DOCTOR, quita `CINEO|DIPLOMADO` de la regla 2.
- Usa un usuario MySQL de **solo lectura**. Las queries solo crean una tabla `TEMPORARY`, que necesita el permiso `CREATE TEMPORARY TABLES`.
