-- consultas_indicadores.sql · MetroBahía · Momento 2 (rol 3: desarrollador de la lógica)
-- Cada consulta calcula un indicador del Momento 1 sobre los datos ya cargados.
-- Decisiones: día hábil = lunes a viernes (no hay tabla de festivos);
-- franjas por hora: Pico mañana 5-8, Valle 8-17, Pico tarde 17-19, Noche 19-5.

-- 1. Cumplimiento de despachos (meta 97 %): verde >= 97, amarillo 94 a <97, rojo < 94
SELECT to_char(fecha, 'YYYY-MM') AS mes,
       SUM(despachos_realizados) AS realizados,
       SUM(despachos_programados) AS programados,
       ROUND(100.0 * SUM(despachos_realizados) / SUM(despachos_programados), 1) AS cumplimiento_pct,
       CASE WHEN 100.0 * SUM(despachos_realizados) / SUM(despachos_programados) >= 97 THEN 'Verde'
            WHEN 100.0 * SUM(despachos_realizados) / SUM(despachos_programados) >= 94 THEN 'Amarillo'
            ELSE 'Rojo' END AS semaforo
FROM despacho
GROUP BY 1 ORDER BY 1;

-- 2. Validaciones por día hábil (meta 200): verde >= 200, amarillo 170 a 199, rojo < 170
-- Fórmula del Momento 1: total de validaciones del mes / días hábiles del mes.
WITH habiles AS (
  SELECT to_char(d, 'YYYY-MM') AS mes, COUNT(*) AS dias_habiles
  FROM generate_series('2025-11-01'::date, '2026-10-31'::date, '1 day') AS d
  WHERE EXTRACT(ISODOW FROM d) BETWEEN 1 AND 5
  GROUP BY 1),
vals AS (
  SELECT to_char(fecha_hora, 'YYYY-MM') AS mes, COUNT(*) AS total
  FROM validacion GROUP BY 1)
SELECT v.mes, v.total AS validaciones, h.dias_habiles,
       ROUND(v.total::numeric / h.dias_habiles, 1) AS validaciones_por_dia_habil,
       CASE WHEN v.total::numeric / h.dias_habiles >= 200 THEN 'Verde'
            WHEN v.total::numeric / h.dias_habiles >= 170 THEN 'Amarillo'
            ELSE 'Rojo' END AS semaforo
FROM vals v JOIN habiles h USING (mes)
ORDER BY v.mes;

-- 3. Ingresos por pasajes (comparado con el mes anterior):
--    verde >= mes anterior, amarillo hasta 3 % menos, rojo más de 3 % menos
WITH ing AS (
  SELECT to_char(fecha_hora, 'YYYY-MM') AS mes, SUM(valor_pasaje) AS ingresos
  FROM validacion GROUP BY 1),
cmp AS (SELECT mes, ingresos, LAG(ingresos) OVER (ORDER BY mes) AS mes_anterior FROM ing)
SELECT mes, ingresos, mes_anterior,
       CASE WHEN mes_anterior IS NULL THEN 'Sin mes anterior'
            WHEN ingresos >= mes_anterior THEN 'Verde'
            WHEN ingresos >= mes_anterior * 0.97 THEN 'Amarillo'
            ELSE 'Rojo' END AS semaforo
FROM cmp ORDER BY mes;

-- 4. Despachos no realizados por ruta y franja (meta 0): verde <= 3 %, amarillo 3 a 6 %, rojo > 6 %
SELECT cod_ruta, franja,
       SUM(despachos_programados) - SUM(despachos_realizados) AS no_realizados,
       ROUND(100.0 * (SUM(despachos_programados) - SUM(despachos_realizados)) / SUM(despachos_programados), 1) AS pct_no_realizados,
       CASE WHEN 100.0 * (SUM(despachos_programados) - SUM(despachos_realizados)) / SUM(despachos_programados) <= 3 THEN 'Verde'
            WHEN 100.0 * (SUM(despachos_programados) - SUM(despachos_realizados)) / SUM(despachos_programados) <= 6 THEN 'Amarillo'
            ELSE 'Rojo' END AS semaforo
FROM despacho
GROUP BY cod_ruta, franja ORDER BY cod_ruta, franja;

-- 5. Variación mensual de ingresos: verde >= 0 %, amarillo -3 % a menos de 0, rojo < -3 %
WITH ing AS (
  SELECT to_char(fecha_hora, 'YYYY-MM') AS mes, SUM(valor_pasaje) AS ingresos
  FROM validacion GROUP BY 1),
cmp AS (SELECT mes, ingresos, LAG(ingresos) OVER (ORDER BY mes) AS mes_anterior FROM ing)
SELECT mes, ingresos, mes_anterior,
       ROUND(100.0 * (ingresos - mes_anterior) / mes_anterior, 1) AS variacion_pct,
       CASE WHEN mes_anterior IS NULL THEN 'Sin mes anterior'
            WHEN ingresos >= mes_anterior THEN 'Verde'
            WHEN 100.0 * (ingresos - mes_anterior) / mes_anterior >= -3 THEN 'Amarillo'
            ELSE 'Rojo' END AS semaforo
FROM cmp ORDER BY mes;

-- 6. Validaciones por despacho, por ruta y franja (meta <= 3): verde <= 3, amarillo 3 a 4,5, rojo > 4,5
-- La ruta de cada validación sale de su estación. R3 (expreso) no tiene estaciones, así que no aparece.
WITH val AS (
  SELECT e.cod_ruta,
         CASE WHEN EXTRACT(HOUR FROM v.fecha_hora) >= 5  AND EXTRACT(HOUR FROM v.fecha_hora) < 8  THEN 'Pico mañana'
              WHEN EXTRACT(HOUR FROM v.fecha_hora) >= 8  AND EXTRACT(HOUR FROM v.fecha_hora) < 17 THEN 'Valle'
              WHEN EXTRACT(HOUR FROM v.fecha_hora) >= 17 AND EXTRACT(HOUR FROM v.fecha_hora) < 19 THEN 'Pico tarde'
              ELSE 'Noche' END AS franja,
         COUNT(*) AS validaciones
  FROM validacion v JOIN estacion e USING (cod_estacion)
  GROUP BY 1, 2),
des AS (
  SELECT cod_ruta, franja, SUM(despachos_realizados) AS realizados
  FROM despacho GROUP BY 1, 2)
SELECT val.cod_ruta, val.franja, val.validaciones, des.realizados,
       ROUND(val.validaciones::numeric / NULLIF(des.realizados, 0), 2) AS validaciones_por_despacho,
       CASE WHEN val.validaciones::numeric / NULLIF(des.realizados, 0) <= 3 THEN 'Verde'
            WHEN val.validaciones::numeric / NULLIF(des.realizados, 0) <= 4.5 THEN 'Amarillo'
            ELSE 'Rojo' END AS semaforo
FROM val JOIN des USING (cod_ruta, franja)
ORDER BY val.cod_ruta, val.franja;
