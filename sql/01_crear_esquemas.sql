-- =====================================================================
-- TiendaSys - 01. Creación de esquemas (uno por módulo del software)
-- Idempotente: puede ejecutarse varias veces sin error.
-- =====================================================================

CREATE SCHEMA IF NOT EXISTS seguridad;
CREATE SCHEMA IF NOT EXISTS catalogo;
CREATE SCHEMA IF NOT EXISTS inventario;
CREATE SCHEMA IF NOT EXISTS compras;
CREATE SCHEMA IF NOT EXISTS ventas;
CREATE SCHEMA IF NOT EXISTS auditoria;

COMMENT ON SCHEMA seguridad  IS 'Módulo de seguridad: usuarios, roles y sesiones';
COMMENT ON SCHEMA catalogo   IS 'Módulo de catálogo: categorías, marcas y productos';
COMMENT ON SCHEMA inventario IS 'Módulo de inventario: bodegas, existencias y movimientos';
COMMENT ON SCHEMA compras    IS 'Módulo de compras: proveedores y órdenes de compra';
COMMENT ON SCHEMA ventas     IS 'Módulo de ventas: clientes, facturas y pagos';
COMMENT ON SCHEMA auditoria  IS 'Módulo de auditoría: bitácora de operaciones exitosas y fallidas';

-- pgcrypto se instala dentro de "seguridad" (no en public); se usa para
-- generar los hash bcrypt de las contraseñas de los datos iniciales.
CREATE EXTENSION IF NOT EXISTS pgcrypto WITH SCHEMA seguridad;
