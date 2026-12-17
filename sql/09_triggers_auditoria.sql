-- =====================================================================
-- TiendaSys - 09. Triggers de auditoría (complemento de la aplicación)
--
-- Registran en auditoria.log_movimientos (origen = 'TRIGGER') los INSERT,
-- UPDATE y DELETE de las tablas principales, con datos anteriores y nuevos
-- en JSONB.
--
-- ¿Cómo se evitan duplicados con el registro de la aplicación?
--   La API, dentro de la misma transacción de negocio, ejecuta
--       set_config('tiendasys.origen', 'APP', true)
--   (variable local a la transacción). Si el trigger ve origen = 'APP' no
--   escribe nada, porque la aplicación ya registra la operación completa
--   (origen = 'APP'). Así, el trigger solo captura cambios hechos por fuera
--   del software: psql, pgAdmin, scripts, otra aplicación, etc.
-- =====================================================================

CREATE OR REPLACE FUNCTION auditoria.fn_registrar_cambio()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, auditoria
AS $$
DECLARE
    v_anteriores jsonb;
    v_nuevos     jsonb;
    v_id         text;
BEGIN
    -- La aplicación ya audita esta transacción: no duplicar
    IF current_setting('tiendasys.origen', true) = 'APP' THEN
        RETURN NULL;
    END IF;

    IF TG_OP IN ('UPDATE', 'DELETE') THEN
        v_anteriores := to_jsonb(OLD) - 'contrasena_hash';   -- nunca guardar hashes
    END IF;
    IF TG_OP IN ('INSERT', 'UPDATE') THEN
        v_nuevos := to_jsonb(NEW) - 'contrasena_hash';
    END IF;

    -- UPDATE que no cambió nada: no se registra
    IF TG_OP = 'UPDATE' AND v_anteriores IS NOT DISTINCT FROM v_nuevos THEN
        RETURN NULL;
    END IF;

    v_id := COALESCE(v_nuevos ->> 'id', v_anteriores ->> 'id',
                     concat_ws('-', COALESCE(v_nuevos, v_anteriores) ->> 'usuario_id',
                                    COALESCE(v_nuevos, v_anteriores) ->> 'rol_id'));

    INSERT INTO auditoria.log_movimientos (
        usuario, usuario_id, accion_realizada, modulo, tabla_afectada, operacion,
        registro_id, datos_anteriores, datos_nuevos, ip_origen, user_agent,
        endpoint, metodo_http, origen)
    VALUES (
        COALESCE(NULLIF(current_setting('tiendasys.usuario', true), ''), session_user),
        NULLIF(current_setting('tiendasys.usuario_id', true), '')::integer,
        format('%s directo en %I.%I (id=%s) desde %s',
               TG_OP, TG_TABLE_SCHEMA, TG_TABLE_NAME, v_id,
               COALESCE(NULLIF(current_setting('application_name', true), ''), 'cliente SQL')),
        TG_TABLE_SCHEMA, TG_TABLE_NAME, TG_OP,
        v_id, v_anteriores, v_nuevos, inet_client_addr(), NULL,
        NULL, NULL, 'TRIGGER');

    RETURN NULL;   -- trigger AFTER: el valor devuelto se ignora
END $$;

COMMENT ON FUNCTION auditoria.fn_registrar_cambio() IS
    'Audita INSERT/UPDATE/DELETE hechos fuera de la aplicación (origen=TRIGGER)';

-- Crear (o reemplazar) el trigger en cada tabla principal de cada módulo
DO $$
DECLARE
    t text;
BEGIN
    FOREACH t IN ARRAY ARRAY[
        'seguridad.usuarios', 'seguridad.roles', 'seguridad.usuario_rol',
        'catalogo.categorias', 'catalogo.marcas', 'catalogo.productos',
        'inventario.bodegas', 'inventario.stock', 'inventario.movimientos_inventario',
        'compras.proveedores', 'compras.ordenes_compra', 'compras.detalle_orden_compra',
        'ventas.clientes', 'ventas.facturas', 'ventas.detalle_factura', 'ventas.pagos'
    ]
    LOOP
        EXECUTE format(
            'CREATE OR REPLACE TRIGGER trg_auditoria_%s
                 AFTER INSERT OR UPDATE OR DELETE ON %s
                 FOR EACH ROW EXECUTE FUNCTION auditoria.fn_registrar_cambio()',
            split_part(t, '.', 2), t);
    END LOOP;
END $$;
