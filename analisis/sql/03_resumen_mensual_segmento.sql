-- =====================================================================
-- 03_resumen_mensual_segmento.sql   (requiere 00_setup en la misma sesión)
-- Vista rápida: tienda × año-mes × segmento × departamento.
-- Sirve para ver la curva estacional sin bajar el detalle por SKU.
-- =====================================================================
SELECT
  @tienda                          AS tienda,
  DATE_FORMAT(v.fecha, '%Y-%m')    AS anio_mes,
  IFNULL(s.segmento, 'MOSTRADOR')  AS segmento_cliente,
  IFNULL(d.nombre, '')             AS departamento,
  ROUND(SUM(dv.cantidad), 2)       AS uds,
  ROUND(SUM(dv.importeSin), 2)     AS importe_sin_iva,
  ROUND(SUM(dv.importeSin - dv.importeCompra), 2) AS utilidad,
  COUNT(DISTINCT v.ven_id)         AS tickets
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
GROUP BY anio_mes, segmento_cliente, departamento
ORDER BY anio_mes, segmento_cliente, importe_sin_iva DESC;
