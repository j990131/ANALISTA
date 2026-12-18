-- =====================================================================
-- 01_venta_mensual_sku_segmento.sql   (requiere 00_setup en la misma sesión)
-- Granularidad: tienda × año × mes × SKU × segmento de cliente × grupo.
-- Base para: estacionalidad real por SKU/familia, mix por segmento y tienda.
-- Excluye ventas canceladas (status = -1) y ventas por ajuste de inventario.
-- Nota: devoluciones vía nota de crédito NO se restan (ver ventanotacredito).
-- =====================================================================
SELECT
  @tienda                                   AS tienda,
  YEAR(v.fecha)                             AS anio,
  MONTH(v.fecha)                            AS mes,
  dv.clave                                  AS clave,
  a.descripcion                             AS descripcion,
  IFNULL(d.nombre, '')                      AS departamento,
  IFNULL(c.nombre, '')                      AS categoria,
  IFNULL(s.segmento, 'MOSTRADOR')           AS segmento_cliente,
  IFNULL(s.grupo, '')                       AS grupo_cliente,
  ROUND(SUM(dv.cantidad), 2)                AS uds,
  ROUND(SUM(dv.importeSin), 2)              AS importe_sin_iva,
  ROUND(SUM(dv.importeCompra), 2)           AS costo,
  ROUND(SUM(dv.importeSin - dv.importeCompra), 2) AS utilidad,
  COUNT(DISTINCT v.ven_id)                  AS tickets,
  COUNT(DISTINCT s.cli_id)                  AS clientes
FROM venta v
JOIN detallev     dv ON dv.ven_id = v.ven_id
JOIN articulo     a  ON a.art_id  = dv.art_id
LEFT JOIN categoria    c  ON c.cat_id  = a.cat_id
LEFT JOIN departamento d  ON d.dep_id  = c.dep_id
LEFT JOIN ticket       tk ON tk.tic_id = v.tic_id
LEFT JOIN nota         nt ON nt.not_id = v.not_id
LEFT JOIN remision     rm ON rm.rem_id = v.rem_id
LEFT JOIN tmp_cli_seg  s  ON s.cli_id  = COALESCE(tk.cli_id, nt.cli_id, rm.cli_id, 1)
WHERE v.status = 1
  AND v.ventaPorAjuste = 0
  AND v.fecha >= @desde
  AND v.fecha <  @hasta
GROUP BY anio, mes, dv.clave, a.descripcion, departamento, categoria, segmento_cliente, grupo_cliente
ORDER BY anio, mes, segmento_cliente, uds DESC;
