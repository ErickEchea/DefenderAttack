-- =====================================================================
-- TiendaSys - Evidencia del cifrado en la base de datos
-- (ejecutar en pgAdmin o psql después de registrar datos desde el formulario)
-- =====================================================================

-- 1) Tabla 1: ventas.clientes  -> correo, telefono y direccion cifrados (AES-256-GCM)
SELECT id, identificacion, nombres, apellidos, correo, telefono, direccion
FROM ventas.clientes
ORDER BY id DESC
LIMIT 5;

-- 2) Tabla 2: compras.proveedores -> correo, telefono y direccion cifrados (AES-256-GCM)
SELECT id, ruc, razon_social, correo, telefono, direccion
FROM compras.proveedores
ORDER BY id DESC
LIMIT 5;

-- 3) Cifrado de una vía (hash): contraseñas de usuarios con bcrypt
SELECT id, nombre_usuario, contrasena_hash
FROM seguridad.usuarios
ORDER BY id;

-- 4) La bitácora de auditoría también guarda esos campos cifrados
SELECT id, fecha_hora, tabla_afectada, operacion,
       datos_nuevos ->> 'correo'   AS correo,
       datos_nuevos ->> 'telefono' AS telefono
FROM auditoria.log_movimientos
WHERE tabla_afectada IN ('clientes', 'proveedores')
  AND operacion IN ('INSERT', 'UPDATE')
ORDER BY id DESC
LIMIT 5;
