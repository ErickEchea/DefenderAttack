-- =====================================================================
-- TiendaSys - 10. Columnas cifradas (AES-256-GCM)
--
-- Los campos correo, telefono y direccion de ventas.clientes y
-- compras.proveedores se guardan cifrados por la aplicación con AES-256-GCM
-- (app/core/cifrado.py). Formato: 'aes256gcm:<base64>'.
--
-- - Se cambian a text porque el texto cifrado es más largo que el original.
-- - Se eliminan los CHECK de formato de correo: la BD ya no ve el correo en
--   claro; el formato lo valida la aplicación (EmailStr de Pydantic).
-- - Los datos existentes se cifran con: python scripts/cifrar_datos.py
-- =====================================================================

ALTER TABLE ventas.clientes
    DROP CONSTRAINT IF EXISTS ck_clientes_correo,
    ALTER COLUMN correo    TYPE text,
    ALTER COLUMN telefono  TYPE text,
    ALTER COLUMN direccion TYPE text;

ALTER TABLE compras.proveedores
    DROP CONSTRAINT IF EXISTS ck_proveedores_correo,
    ALTER COLUMN correo    TYPE text,
    ALTER COLUMN telefono  TYPE text,
    ALTER COLUMN direccion TYPE text;

COMMENT ON COLUMN ventas.clientes.correo       IS 'Cifrado con AES-256-GCM';
COMMENT ON COLUMN ventas.clientes.telefono     IS 'Cifrado con AES-256-GCM';
COMMENT ON COLUMN ventas.clientes.direccion    IS 'Cifrado con AES-256-GCM';
COMMENT ON COLUMN compras.proveedores.correo    IS 'Cifrado con AES-256-GCM';
COMMENT ON COLUMN compras.proveedores.telefono  IS 'Cifrado con AES-256-GCM';
COMMENT ON COLUMN compras.proveedores.direccion IS 'Cifrado con AES-256-GCM';
