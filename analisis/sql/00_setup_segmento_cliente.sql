-- =====================================================================
-- 00_setup_segmento_cliente.sql   (SICAR · MySQL 5.6+ / 8.0 / MariaDB)
-- Crea una tabla TEMPORAL de sesión con el segmento de cada cliente.
-- No modifica la base: TEMPORARY TABLE se borra al cerrar la conexión.
-- Ejecutar ANTES de 01/02/03 en la MISMA sesión.
-- =====================================================================

-- Parámetros (cámbialos por tienda / periodo)
SET @tienda := IFNULL(@tienda, 'TIJ');          -- TIJ, OTAY, RTO, TKT, REDES, MXL, CUES
SET @desde  := IFNULL(@desde,  '2023-01-01');   -- inclusive  (≥ 24 meses para estacionalidad)
SET @hasta  := IFNULL(@hasta,  '2027-01-01');   -- exclusivo

DROP TEMPORARY TABLE IF EXISTS tmp_cli_seg;
CREATE TEMPORARY TABLE tmp_cli_seg (
  cli_id   INT PRIMARY KEY,
  nombre   VARCHAR(255),
  rfc      VARCHAR(45),
  grupo    VARCHAR(255),
  segmento VARCHAR(30)
) ENGINE = MEMORY;

INSERT INTO tmp_cli_seg
SELECT
  cl.cli_id,
  LEFT(cl.nombre, 255),
  TRIM(cl.rfc),
  IFNULL(g.descripcion, ''),
  CASE
    -- 1) Venta de mostrador sin cliente identificado
    WHEN cl.cli_id = 1
      OR UPPER(cl.nombre) REGEXP 'P.BLICO EN GENERAL|MOSTRADOR|SIN FACTURA'
      OR UPPER(TRIM(cl.rfc)) IN ('XAXX010101000', 'XEXX010101000')
      THEN 'MOSTRADOR'
    -- 2) Estudiante: grupo de cliente escolar (UABC, Xochicalco, Durango, UNUS, diplomados…)
    WHEN UPPER(IFNULL(g.descripcion, '')) REGEXP
         'ESTUDIANTE|UABC|XOCHICALCO|DURANGO|UNIVERSIDAD|UNUS|ROSARITENSE|INSTITUT|PREPARATORIA|CINEO|DIPLOMADO|DENTOMED|CUT|UNIVER'
      OR UPPER(cl.nombre) REGEXP 'ESTUDIANTE|ALUMNO'
      OR IFNULL(cl.eduNivel, '') <> ''
      THEN 'ESTUDIANTE'
    -- 3) Clínica: persona moral (RFC de 12) o razón social / palabras de institución
    WHEN CHAR_LENGTH(TRIM(IFNULL(cl.rfc, ''))) = 12
      OR UPPER(cl.nombre) REGEXP
         'CL.NICA|CONSULTORIO|HOSPITAL|CENTRO |SERVICIOS|DENTAL|ODONTO|ORTHO|ORTODON|S\\.? ?A\\.? DE C|S\\.? DE R\\.? ?L|SAPI| S\\.? ?C\\.?$|ASOCIADOS|GRUPO |LABORATORIO'
      THEN 'CLINICA'
    -- 4) Resto: persona física registrada → doctor / odontólogo independiente
    ELSE 'DOCTOR'
  END
FROM cliente cl
LEFT JOIN grupocliente g ON g.grc_id = cl.grc_id;
