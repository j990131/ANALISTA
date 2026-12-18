-- =====================================================================
-- 02_clientes_segmentados.sql   (requiere 00_setup en la misma sesión)
-- Lista de clientes con segmento asignado + su venta en el periodo.
-- Úsala para AUDITAR las reglas (revisa top 100 de DOCTOR y CLINICA)
-- y para corregir con grupocliente en SICAR los mal clasificados.
-- =====================================================================
SELECT
  @tienda                         AS tienda,
  s.cli_id,
  s.nombre,
  s.rfc,
  s.grupo                         AS grupo_cliente,
  s.segmento                      AS segmento_cliente,
  COUNT(DISTINCT v.ven_id)        AS tickets,
  ROUND(SUM(v.subtotal), 2)       AS venta_sin_iva,
  ROUND(SUM(v.subtotal) / NULLIF(COUNT(DISTINCT v.ven_id), 0), 2) AS ticket_promedio,
  COUNT(DISTINCT DATE_FORMAT(v.fecha, '%Y-%m')) AS meses_con_compra,
  MIN(v.fecha)                    AS primera_compra,
  MAX(v.fecha)                    AS ultima_compra
FROM venta v
LEFT JOIN ticket   tk ON tk.tic_id = v.tic_id
LEFT JOIN nota     nt ON nt.not_id = v.not_id
LEFT JOIN remision rm ON rm.rem_id = v.rem_id
JOIN tmp_cli_seg   s  ON s.cli_id  = COALESCE(tk.cli_id, nt.cli_id, rm.cli_id, 1)
WHERE v.status = 1
  AND v.ventaPorAjuste = 0
  AND v.fecha >= @desde
  AND v.fecha <  @hasta
GROUP BY s.cli_id, s.nombre, s.rfc, s.grupo, s.segmento
ORDER BY venta_sin_iva DESC;
