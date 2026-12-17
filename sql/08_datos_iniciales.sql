-- =====================================================================
-- TiendaSys - 08. Datos iniciales de ejemplo
-- Idempotente: ON CONFLICT DO NOTHING en catálogos y bloques DO que solo
-- cargan inventario/facturas/órdenes si las tablas están vacías.
--
-- Contraseñas de prueba (hash bcrypt generado con pgcrypto):
--   admin -> Admin123!      demás usuarios -> Clave123!
-- =====================================================================

-- ---------------------------------------------------------------- seguridad
INSERT INTO seguridad.roles (nombre, descripcion) VALUES
    ('ADMINISTRADOR', 'Acceso total al sistema'),
    ('VENDEDOR',      'Registra clientes, facturas y pagos'),
    ('BODEGUERO',     'Gestiona bodegas, stock y ajustes de inventario'),
    ('COMPRAS',       'Gestiona proveedores y órdenes de compra'),
    ('AUDITOR',       'Consulta las bitácoras de auditoría')
ON CONFLICT (nombre) DO NOTHING;

INSERT INTO seguridad.usuarios (nombre_usuario, nombre_completo, correo, contrasena_hash) VALUES
    ('admin',   'Administrador del Sistema', 'admin@tiendasys.com',   seguridad.crypt('Admin123!', seguridad.gen_salt('bf', 10))),
    ('jperez',  'Juan Pérez Molina',         'jperez@tiendasys.com',  seguridad.crypt('Clave123!', seguridad.gen_salt('bf', 10))),
    ('mlopez',  'María López Andrade',       'mlopez@tiendasys.com',  seguridad.crypt('Clave123!', seguridad.gen_salt('bf', 10))),
    ('cgarcia', 'Carlos García Vera',        'cgarcia@tiendasys.com', seguridad.crypt('Clave123!', seguridad.gen_salt('bf', 10))),
    ('atorres', 'Ana Torres Salazar',        'atorres@tiendasys.com', seguridad.crypt('Clave123!', seguridad.gen_salt('bf', 10))),
    ('lruiz',   'Luis Ruiz Castillo',        'lruiz@tiendasys.com',   seguridad.crypt('Clave123!', seguridad.gen_salt('bf', 10)))
ON CONFLICT (nombre_usuario) DO NOTHING;

INSERT INTO seguridad.usuario_rol (usuario_id, rol_id)
SELECT u.id, r.id
FROM (VALUES ('admin', 'ADMINISTRADOR'), ('jperez', 'VENDEDOR'), ('mlopez', 'VENDEDOR'),
             ('cgarcia', 'BODEGUERO'), ('atorres', 'COMPRAS'), ('lruiz', 'AUDITOR')) AS x (usuario, rol)
JOIN seguridad.usuarios u ON u.nombre_usuario = x.usuario
JOIN seguridad.roles r    ON r.nombre = x.rol
ON CONFLICT DO NOTHING;

-- ---------------------------------------------------------------- catálogo
INSERT INTO catalogo.categorias (nombre, descripcion) VALUES
    ('Computadoras',   'Laptops y equipos de escritorio'),
    ('Periféricos',    'Teclados, mouse y monitores'),
    ('Almacenamiento', 'Discos y memorias'),
    ('Redes',          'Routers y equipos de conectividad'),
    ('Audio',          'Audífonos y parlantes'),
    ('Telefonía',      'Teléfonos inteligentes'),
    ('Impresión',      'Impresoras y suministros')
ON CONFLICT (nombre) DO NOTHING;

INSERT INTO catalogo.marcas (nombre, pais_origen) VALUES
    ('Lenovo', 'China'), ('Logitech', 'Suiza'), ('Samsung', 'Corea del Sur'),
    ('Sony', 'Japón'), ('Epson', 'Japón'), ('Kingston', 'Estados Unidos'),
    ('SanDisk', 'Estados Unidos'), ('TP-Link', 'China'), ('JBL', 'Estados Unidos')
ON CONFLICT (nombre) DO NOTHING;

INSERT INTO catalogo.productos (codigo, nombre, descripcion, categoria_id, marca_id, precio_compra, precio_venta, porcentaje_iva, stock_minimo)
SELECT x.codigo, x.nombre, x.descripcion, c.id, m.id, x.compra, x.venta, 15, x.minimo
FROM (VALUES
    ('PRD-0001', 'Laptop Lenovo IdeaPad 3 15"',       'Core i5, 8 GB RAM, SSD 512 GB',    'Computadoras',   'Lenovo',   520.00, 689.00, 3),
    ('PRD-0002', 'Mouse inalámbrico Logitech M170',   'Receptor USB nano',                'Periféricos',    'Logitech',   9.50,  15.90, 10),
    ('PRD-0003', 'Teclado USB Logitech K120',         'Distribución en español',          'Periféricos',    'Logitech',   8.00,  13.50, 10),
    ('PRD-0004', 'Monitor Samsung 24" FHD',           'Panel IPS 75 Hz',                  'Periféricos',    'Samsung',  105.00, 149.00, 4),
    ('PRD-0005', 'Audífonos Sony WH-CH520',           'Bluetooth, 50 h de batería',       'Audio',          'Sony',      38.00,  59.99, 5),
    ('PRD-0006', 'Impresora Epson EcoTank L3250',     'Multifunción Wi-Fi',               'Impresión',      'Epson',    165.00, 219.00, 2),
    ('PRD-0007', 'SSD Kingston A400 480 GB',          'SATA III 2.5"',                    'Almacenamiento', 'Kingston',  26.00,  39.90, 8),
    ('PRD-0008', 'Memoria USB SanDisk 64 GB',         'USB 3.0',                          'Almacenamiento', 'SanDisk',    5.20,   9.75, 15),
    ('PRD-0009', 'Router TP-Link Archer C6',          'AC1200 doble banda',               'Redes',          'TP-Link',   32.00,  49.90, 4),
    ('PRD-0010', 'Smartphone Samsung Galaxy A15',     '128 GB, 4 GB RAM',                 'Telefonía',      'Samsung',  140.00, 199.00, 3),
    ('PRD-0011', 'Parlante JBL Go 3',                 'Bluetooth, resistente al agua',    'Audio',          'JBL',       24.00,  39.00, 6),
    ('PRD-0012', 'Botella de tinta Epson T544 negro', 'Tinta original 65 ml',             'Impresión',      'Epson',      7.00,  11.50, 12)
) AS x (codigo, nombre, descripcion, categoria, marca, compra, venta, minimo)
JOIN catalogo.categorias c ON c.nombre = x.categoria
JOIN catalogo.marcas m     ON m.nombre = x.marca
ORDER BY x.codigo
ON CONFLICT (codigo) DO NOTHING;

-- -------------------------------------------------------------- inventario
INSERT INTO inventario.bodegas (codigo, nombre, direccion) VALUES
    ('BOD-01', 'Bodega Matriz',         'Av. Principal 123 y Calle 10'),
    ('BOD-02', 'Bodega Sucursal Norte', 'Av. Norte 456, Centro Comercial Plaza')
ON CONFLICT (codigo) DO NOTHING;

-- ------------------------------------------------------------- compras
INSERT INTO compras.proveedores (ruc, razon_social, contacto, telefono, correo, direccion) VALUES
    ('1790012345001', 'Distribuidora TecnoMayor S.A.', 'Patricia Salinas', '022345678', 'ventas@tecnomayor.com',   'Parque Industrial Norte, Galpón 4'),
    ('0991234567001', 'Importadora Digital del Pacífico', 'Roberto Andrade', '042567890', 'pedidos@digitalpacifico.com', 'Av. de las Américas 890'),
    ('0190098765001', 'Suministros de Oficina Austral Cía. Ltda.', 'Gabriela Vintimilla', '072889900', 'info@australsuministros.com', 'Calle Larga 7-45')
ON CONFLICT (ruc) DO NOTHING;

-- -------------------------------------------------------------- ventas
INSERT INTO ventas.clientes (tipo_identificacion, identificacion, nombres, apellidos, correo, telefono, direccion) VALUES
    ('RUC',    '9999999999999', 'CONSUMIDOR',  'FINAL',          NULL,                       NULL,         NULL),
    ('CEDULA', '1712345678',    'Andrea',      'Mendoza Ríos',   'andrea.mendoza@correo.com', '0991112233', 'Calle Los Pinos 12'),
    ('CEDULA', '0923456781',    'José Luis',   'Cevallos Paz',   'jl.cevallos@correo.com',    '0982223344', 'Cdla. Kennedy, Mz 5'),
    ('CEDULA', '0104567892',    'Valeria',     'Ordóñez León',   'valeria.ordonez@correo.com','0973334455', 'Av. Solano 3-21'),
    ('RUC',    '1791234567001', 'Soluciones Contables Andinas S.A.', NULL, 'compras@contablesandinas.com', '022998877', 'Av. Amazonas N34-120'),
    ('CEDULA', '1309876543',    'Miguel',      'Zambrano Loor',  'miguel.zambrano@correo.com','0964445566', 'Calle 13 y Av. 24')
ON CONFLICT (identificacion) DO NOTHING;

-- ---------------------------------------------------------------------------
-- Función temporal (solo existe durante esta sesión) que actualiza el stock y
-- registra el movimiento de kardex, igual que lo hace la aplicación.
-- ---------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION pg_temp.mover_stock(
    p_codigo text, p_bodega text, p_cantidad integer, p_tipo text,
    p_ref_tipo text, p_ref_id bigint, p_obs text, p_usuario text
) RETURNS void LANGUAGE plpgsql AS $$
DECLARE
    v_producto integer;
    v_bodega   integer;
    v_usuario  integer;
    v_anterior integer;
BEGIN
    SELECT id INTO v_producto FROM catalogo.productos WHERE codigo = p_codigo;
    SELECT id INTO v_bodega   FROM inventario.bodegas WHERE codigo = p_bodega;
    SELECT id INTO v_usuario  FROM seguridad.usuarios WHERE nombre_usuario = p_usuario;

    INSERT INTO inventario.stock (producto_id, bodega_id, cantidad)
    VALUES (v_producto, v_bodega, 0)
    ON CONFLICT (producto_id, bodega_id) DO NOTHING;

    SELECT cantidad INTO v_anterior FROM inventario.stock
    WHERE producto_id = v_producto AND bodega_id = v_bodega FOR UPDATE;

    UPDATE inventario.stock
    SET cantidad = v_anterior + p_cantidad, actualizado_en = now()
    WHERE producto_id = v_producto AND bodega_id = v_bodega;

    INSERT INTO inventario.movimientos_inventario
        (producto_id, bodega_id, tipo, cantidad, stock_anterior, stock_resultante,
         referencia_tipo, referencia_id, observacion, usuario_id)
    VALUES (v_producto, v_bodega, p_tipo, abs(p_cantidad), v_anterior, v_anterior + p_cantidad,
            p_ref_tipo, p_ref_id, p_obs, v_usuario);
END $$;

-- Inventario inicial (solo si todavía no hay movimientos)
DO $$
DECLARE r record;
BEGIN
    IF EXISTS (SELECT 1 FROM inventario.movimientos_inventario) THEN
        RETURN;
    END IF;
    FOR r IN SELECT * FROM (VALUES
        ('PRD-0001', 'BOD-01', 12), ('PRD-0002', 'BOD-01', 60), ('PRD-0003', 'BOD-01', 45),
        ('PRD-0004', 'BOD-01', 15), ('PRD-0005', 'BOD-01', 20), ('PRD-0006', 'BOD-01', 8),
        ('PRD-0007', 'BOD-01', 30), ('PRD-0008', 'BOD-01', 80), ('PRD-0009', 'BOD-01', 14),
        ('PRD-0010', 'BOD-01', 10), ('PRD-0011', 'BOD-01', 18), ('PRD-0012', 'BOD-01', 40),
        ('PRD-0001', 'BOD-02', 4),  ('PRD-0002', 'BOD-02', 25), ('PRD-0005', 'BOD-02', 6),
        ('PRD-0008', 'BOD-02', 30), ('PRD-0010', 'BOD-02', 5)
    ) AS t (codigo, bodega, cantidad)
    LOOP
        PERFORM pg_temp.mover_stock(r.codigo, r.bodega, r.cantidad, 'ENTRADA',
                                    'INVENTARIO_INICIAL', NULL, 'Inventario inicial', 'cgarcia');
    END LOOP;
END $$;

-- Órdenes de compra de ejemplo: una RECIBIDA (sube el stock) y una PENDIENTE
DO $$
DECLARE
    v_orden integer;
    r record;
BEGIN
    IF EXISTS (SELECT 1 FROM compras.ordenes_compra) THEN
        RETURN;
    END IF;

    -- OC 1: recibida
    INSERT INTO compras.ordenes_compra (proveedor_id, bodega_id, usuario_id, observacion)
    SELECT p.id, b.id, u.id, 'Reposición mensual de periféricos'
    FROM compras.proveedores p, inventario.bodegas b, seguridad.usuarios u
    WHERE p.ruc = '1790012345001' AND b.codigo = 'BOD-01' AND u.nombre_usuario = 'atorres'
    RETURNING id INTO v_orden;

    INSERT INTO compras.detalle_orden_compra (orden_compra_id, producto_id, cantidad, costo_unitario, porcentaje_iva)
    SELECT v_orden, p.id, x.cantidad, x.costo, p.porcentaje_iva
    FROM (VALUES ('PRD-0002', 20, 9.50), ('PRD-0003', 15, 8.00), ('PRD-0004', 5, 105.00)) AS x (codigo, cantidad, costo)
    JOIN catalogo.productos p ON p.codigo = x.codigo;

    FOR r IN SELECT p.codigo, d.cantidad
             FROM compras.detalle_orden_compra d JOIN catalogo.productos p ON p.id = d.producto_id
             WHERE d.orden_compra_id = v_orden
    LOOP
        PERFORM pg_temp.mover_stock(r.codigo, 'BOD-01', r.cantidad, 'ENTRADA', 'ORDEN_COMPRA', v_orden,
                                    'Recepción de orden de compra', 'cgarcia');
    END LOOP;
    UPDATE compras.ordenes_compra SET estado = 'RECIBIDA', fecha_recepcion = now() WHERE id = v_orden;

    -- OC 2: pendiente
    INSERT INTO compras.ordenes_compra (proveedor_id, bodega_id, usuario_id, observacion)
    SELECT p.id, b.id, u.id, 'Pedido de equipos de red y almacenamiento'
    FROM compras.proveedores p, inventario.bodegas b, seguridad.usuarios u
    WHERE p.ruc = '0991234567001' AND b.codigo = 'BOD-01' AND u.nombre_usuario = 'atorres'
    RETURNING id INTO v_orden;

    INSERT INTO compras.detalle_orden_compra (orden_compra_id, producto_id, cantidad, costo_unitario, porcentaje_iva)
    SELECT v_orden, p.id, x.cantidad, x.costo, p.porcentaje_iva
    FROM (VALUES ('PRD-0009', 10, 31.50), ('PRD-0007', 25, 25.80)) AS x (codigo, cantidad, costo)
    JOIN catalogo.productos p ON p.codigo = x.codigo;

    -- Totales de las órdenes a partir de su detalle
    UPDATE compras.ordenes_compra o
    SET subtotal = s.subtotal, impuesto = s.impuesto, total = s.subtotal + s.impuesto
    FROM (SELECT orden_compra_id, sum(subtotal) AS subtotal, sum(impuesto) AS impuesto
          FROM compras.detalle_orden_compra GROUP BY orden_compra_id) s
    WHERE s.orden_compra_id = o.id;
END $$;

-- Facturas de ejemplo (descuentan stock y registran el kardex)
DO $$
DECLARE
    v_factura integer;
    f record;
    r record;
BEGIN
    IF EXISTS (SELECT 1 FROM ventas.facturas) THEN
        RETURN;
    END IF;

    FOR f IN SELECT * FROM (VALUES
        (1, '1712345678',    'jperez', 'BOD-01', 'PRD-0001:1,PRD-0002:1'),
        (2, '0923456781',    'mlopez', 'BOD-01', 'PRD-0005:2,PRD-0008:3'),
        (3, '1791234567001', 'jperez', 'BOD-01', 'PRD-0004:2,PRD-0003:2,PRD-0002:2'),
        (4, '9999999999999', 'mlopez', 'BOD-02', 'PRD-0010:1'),
        (5, '0104567892',    'jperez', 'BOD-01', 'PRD-0006:1,PRD-0012:4')
    ) AS t (orden, cliente, vendedor, bodega, items) ORDER BY orden
    LOOP
        -- Fechas repartidas en los últimos días para que el dashboard muestre la tendencia
        INSERT INTO ventas.facturas (cliente_id, usuario_id, bodega_id, fecha_emision)
        SELECT c.id, u.id, b.id, now() - make_interval(days => 5 - f.orden)
        FROM ventas.clientes c, seguridad.usuarios u, inventario.bodegas b
        WHERE c.identificacion = f.cliente AND u.nombre_usuario = f.vendedor AND b.codigo = f.bodega
        RETURNING id INTO v_factura;

        INSERT INTO ventas.detalle_factura (factura_id, producto_id, cantidad, precio_unitario, porcentaje_iva)
        SELECT v_factura, p.id, split_part(item, ':', 2)::integer, p.precio_venta, p.porcentaje_iva
        FROM unnest(string_to_array(f.items, ',')) AS item
        JOIN catalogo.productos p ON p.codigo = split_part(item, ':', 1);

        FOR r IN SELECT p.codigo, d.cantidad
                 FROM ventas.detalle_factura d JOIN catalogo.productos p ON p.id = d.producto_id
                 WHERE d.factura_id = v_factura
        LOOP
            PERFORM pg_temp.mover_stock(r.codigo, f.bodega, -r.cantidad, 'SALIDA', 'FACTURA', v_factura,
                                        'Venta', f.vendedor);
        END LOOP;
    END LOOP;

    UPDATE ventas.facturas fa
    SET subtotal = s.subtotal, impuesto = s.impuesto, total = s.subtotal + s.impuesto
    FROM (SELECT factura_id, sum(subtotal) AS subtotal, sum(impuesto) AS impuesto
          FROM ventas.detalle_factura GROUP BY factura_id) s
    WHERE s.factura_id = fa.id;

    -- Pagos: las tres primeras facturas quedan pagadas; la cuarta con abono parcial
    INSERT INTO ventas.pagos (factura_id, metodo, monto, referencia, usuario_id)
    SELECT fa.id, x.metodo, CASE WHEN x.parcial THEN round(fa.total / 2, 2) ELSE fa.total END, x.referencia, fa.usuario_id
    FROM (VALUES ('FAC-000001', 'TARJETA', 'VOUCHER-88213', false),
                 ('FAC-000002', 'EFECTIVO', NULL, false),
                 ('FAC-000003', 'TRANSFERENCIA', 'TRF-0045521', false),
                 ('FAC-000004', 'EFECTIVO', NULL, true)) AS x (numero, metodo, referencia, parcial)
    JOIN ventas.facturas fa ON fa.numero = x.numero;

    UPDATE ventas.facturas SET estado = 'PAGADA'
    WHERE numero IN ('FAC-000001', 'FAC-000002', 'FAC-000003');
END $$;
