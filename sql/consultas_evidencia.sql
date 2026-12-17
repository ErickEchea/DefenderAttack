-- =====================================================================
-- TiendaSys - Consultas de evidencia para la actividad
-- "Fragmentación de base de datos en esquemas"
-- Ejecutar conectado a la base tiendasys (psql, pgAdmin, DBeaver...).
-- =====================================================================

-- 1. Esquemas del sistema y cantidad de tablas en cada uno
SELECT s.schema_name AS esquema,
       count(t.table_name) AS cantidad_tablas,
       obj_description(to_regnamespace(s.schema_name), 'pg_namespace') AS descripcion
FROM information_schema.schemata s
LEFT JOIN information_schema.tables t
       ON t.table_schema = s.schema_name AND t.table_type = 'BASE TABLE'
WHERE s.schema_name IN ('seguridad', 'catalogo', 'inventario', 'compras', 'ventas', 'auditoria')
GROUP BY s.schema_name
ORDER BY s.schema_name;

-- 2. Tablas de cada esquema con su número de columnas
SELECT t.table_schema AS esquema,
       t.table_name   AS tabla,
       (SELECT count(*) FROM information_schema.columns c
        WHERE c.table_schema = t.table_schema AND c.table_name = t.table_name) AS columnas
FROM information_schema.tables t
WHERE t.table_schema IN ('seguridad', 'catalogo', 'inventario', 'compras', 'ventas', 'auditoria')
  AND t.table_type = 'BASE TABLE'
ORDER BY t.table_schema, t.table_name;

-- 3. Comprobación: ninguna tabla del sistema quedó en el esquema public
SELECT count(*) AS tablas_en_public
FROM information_schema.tables
WHERE table_schema = 'public' AND table_type = 'BASE TABLE';

-- 4. Llaves foráneas que cruzan de un esquema a otro
SELECT tc.table_schema || '.' || tc.table_name   AS tabla_origen,
       kcu.column_name                            AS columna,
       ccu.table_schema || '.' || ccu.table_name AS tabla_referenciada,
       tc.constraint_name                         AS restriccion
FROM information_schema.table_constraints tc
JOIN information_schema.key_column_usage kcu
  ON kcu.constraint_name = tc.constraint_name AND kcu.constraint_schema = tc.constraint_schema
JOIN information_schema.constraint_column_usage ccu
  ON ccu.constraint_name = tc.constraint_name AND ccu.constraint_schema = tc.constraint_schema
WHERE tc.constraint_type = 'FOREIGN KEY'
  AND tc.table_schema <> ccu.table_schema
ORDER BY tabla_origen, columna;

-- 5. Columnas de las tablas de auditoría
SELECT table_name AS tabla, ordinal_position AS n, column_name AS columna, data_type AS tipo,
       is_nullable AS acepta_nulos, column_default AS valor_por_defecto
FROM information_schema.columns
WHERE table_schema = 'auditoria'
ORDER BY table_name, ordinal_position;

-- 6. Triggers de auditoría instalados
SELECT event_object_schema || '.' || event_object_table AS tabla,
       trigger_name,
       string_agg(event_manipulation, ', ' ORDER BY event_manipulation) AS eventos
FROM information_schema.triggers
WHERE trigger_name LIKE 'trg_auditoria_%'
GROUP BY event_object_schema, event_object_table, trigger_name
ORDER BY tabla;

-- 7. Últimos 20 movimientos (operaciones exitosas, bloque try)
SELECT id, fecha, hora, usuario, host(ip_origen) AS ip, origen, operacion,
       modulo, tabla_afectada, registro_id, accion_realizada, metodo_http, endpoint
FROM auditoria.log_movimientos
ORDER BY fecha_hora DESC, id DESC
LIMIT 20;

-- 8. Últimos 20 errores (operaciones fallidas, bloque catch)
SELECT id, fecha, hora, usuario, host(ip_origen) AS ip, operacion, modulo, tabla_afectada,
       codigo_error, codigo_http, tipo_excepcion, mensaje_error, detalle_error, accion_intentada
FROM auditoria.log_errores
ORDER BY fecha_hora DESC, id DESC
LIMIT 20;

-- 9. Conteo de operaciones por usuario (exitosas y fallidas)
SELECT usuario,
       count(*) FILTER (WHERE resultado = 'EXITO') AS exitosas,
       count(*) FILTER (WHERE resultado = 'ERROR') AS fallidas,
       count(*) AS total
FROM (SELECT usuario, resultado FROM auditoria.log_movimientos
      UNION ALL
      SELECT usuario, resultado FROM auditoria.log_errores) t
GROUP BY usuario
ORDER BY total DESC, usuario;

-- 10. Conteo de operaciones por módulo (exitosas y fallidas)
SELECT modulo,
       count(*) FILTER (WHERE resultado = 'EXITO') AS exitosas,
       count(*) FILTER (WHERE resultado = 'ERROR') AS fallidas,
       count(*) AS total
FROM (SELECT modulo, resultado FROM auditoria.log_movimientos
      UNION ALL
      SELECT modulo, resultado FROM auditoria.log_errores) t
GROUP BY modulo
ORDER BY total DESC, modulo;

-- 11. Conteo por módulo y tipo de operación (solo exitosas)
SELECT modulo, operacion, origen, count(*) AS cantidad
FROM auditoria.log_movimientos
GROUP BY modulo, operacion, origen
ORDER BY modulo, operacion, origen;

-- 12. Errores agrupados por código (SQLSTATE o regla de negocio)
SELECT codigo_error, tipo_excepcion, count(*) AS cantidad
FROM auditoria.log_errores
GROUP BY codigo_error, tipo_excepcion
ORDER BY cantidad DESC;

-- 13. Historial completo de un registro: cambios del producto con id 2
SELECT fecha, hora, usuario, origen, operacion,
       datos_anteriores ->> 'precio_venta' AS precio_antes,
       datos_nuevos ->> 'precio_venta'     AS precio_despues
FROM auditoria.log_movimientos
WHERE modulo = 'catalogo' AND tabla_afectada = 'productos' AND registro_id = '2'
  AND operacion IN ('INSERT', 'UPDATE', 'DELETE')
ORDER BY fecha_hora;
