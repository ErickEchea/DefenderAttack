-- =====================================================================
-- TiendaSys - 07. Esquema AUDITORIA
--   log_movimientos: operaciones que SÍ se ejecutaron (bloque try)
--   log_errores:     operaciones que FALLARON          (bloque catch)
-- Nota: usuario_id NO tiene llave foránea a propósito: la bitácora debe
-- conservarse aunque el usuario se elimine, y también registrar intentos
-- hechos con usuarios inexistentes.
-- =====================================================================

CREATE TABLE IF NOT EXISTS auditoria.log_movimientos (
    id                bigserial    PRIMARY KEY,
    usuario           varchar(100) NOT NULL DEFAULT 'anonimo',
    usuario_id        integer,
    fecha             date         NOT NULL DEFAULT current_date,
    hora              time(0)      NOT NULL DEFAULT localtime(0),
    fecha_hora        timestamptz  NOT NULL DEFAULT now(),
    accion_realizada  text         NOT NULL,
    modulo            varchar(30)  NOT NULL,
    tabla_afectada    varchar(60),
    operacion         varchar(10)  NOT NULL,
    registro_id       varchar(100),
    datos_anteriores  jsonb,
    datos_nuevos      jsonb,
    ip_origen         inet,
    user_agent        varchar(500),
    endpoint          varchar(255),
    metodo_http       varchar(10),
    resultado         varchar(20)  NOT NULL DEFAULT 'EXITO',
    origen            varchar(10)  NOT NULL DEFAULT 'APP',
    id_solicitud      uuid,
    duracion_ms       integer,
    usuario_bd        varchar(63)  NOT NULL DEFAULT current_user,
    aplicacion        varchar(100) DEFAULT current_setting('application_name', true),
    CONSTRAINT ck_log_mov_operacion CHECK (operacion IN ('INSERT', 'UPDATE', 'DELETE', 'SELECT', 'LOGIN', 'LOGOUT')),
    CONSTRAINT ck_log_mov_origen CHECK (origen IN ('APP', 'TRIGGER')),
    CONSTRAINT ck_log_mov_metodo CHECK (metodo_http IS NULL OR metodo_http IN ('GET', 'POST', 'PUT', 'PATCH', 'DELETE')),
    CONSTRAINT ck_log_mov_duracion CHECK (duracion_ms IS NULL OR duracion_ms >= 0)
);
COMMENT ON TABLE auditoria.log_movimientos IS 'Bitácora de operaciones exitosas (try). origen=APP desde la API, TRIGGER desde la BD';
COMMENT ON COLUMN auditoria.log_movimientos.origen IS 'APP: registrado por la aplicación; TRIGGER: cambio hecho directamente en la base de datos';
COMMENT ON COLUMN auditoria.log_movimientos.id_solicitud IS 'Identificador del request HTTP (permite correlacionar con log_errores)';

CREATE TABLE IF NOT EXISTS auditoria.log_errores (
    id                bigserial    PRIMARY KEY,
    usuario           varchar(100) NOT NULL DEFAULT 'anonimo',
    usuario_id        integer,
    fecha             date         NOT NULL DEFAULT current_date,
    hora              time(0)      NOT NULL DEFAULT localtime(0),
    fecha_hora        timestamptz  NOT NULL DEFAULT now(),
    accion_intentada  text         NOT NULL,
    modulo            varchar(30)  NOT NULL,
    tabla_afectada    varchar(60),
    operacion         varchar(10)  NOT NULL,
    registro_id       varchar(100),
    mensaje_error     text         NOT NULL,
    detalle_error     text,
    codigo_error      varchar(30),
    codigo_http       smallint,
    tipo_excepcion    varchar(150),
    traza_error       text,
    datos_entrada     jsonb,
    ip_origen         inet,
    user_agent        varchar(500),
    endpoint          varchar(255),
    metodo_http       varchar(10),
    resultado         varchar(20)  NOT NULL DEFAULT 'ERROR',
    id_solicitud      uuid,
    duracion_ms       integer,
    usuario_bd        varchar(63)  NOT NULL DEFAULT current_user,
    aplicacion        varchar(100) DEFAULT current_setting('application_name', true),
    CONSTRAINT ck_log_err_operacion CHECK (operacion IN ('INSERT', 'UPDATE', 'DELETE', 'SELECT', 'LOGIN', 'LOGOUT')),
    CONSTRAINT ck_log_err_metodo CHECK (metodo_http IS NULL OR metodo_http IN ('GET', 'POST', 'PUT', 'PATCH', 'DELETE')),
    CONSTRAINT ck_log_err_codigo_http CHECK (codigo_http IS NULL OR codigo_http BETWEEN 100 AND 599)
);
COMMENT ON TABLE auditoria.log_errores IS 'Bitácora de operaciones fallidas (catch). Se escribe en una transacción independiente';
COMMENT ON COLUMN auditoria.log_errores.codigo_error IS 'SQLSTATE de PostgreSQL (ej. 23505) o código de la regla de negocio';
COMMENT ON COLUMN auditoria.log_errores.datos_entrada IS 'Datos enviados en la operación; las contraseñas y tokens se enmascaran';

-- Índices solicitados: fecha_hora, usuario y módulo (más algunos de apoyo)
CREATE INDEX IF NOT EXISTS ix_log_mov_fecha_hora ON auditoria.log_movimientos (fecha_hora DESC);
CREATE INDEX IF NOT EXISTS ix_log_mov_usuario    ON auditoria.log_movimientos (usuario);
CREATE INDEX IF NOT EXISTS ix_log_mov_modulo     ON auditoria.log_movimientos (modulo);
CREATE INDEX IF NOT EXISTS ix_log_mov_registro   ON auditoria.log_movimientos (modulo, tabla_afectada, registro_id);
CREATE INDEX IF NOT EXISTS ix_log_mov_origen     ON auditoria.log_movimientos (origen);

CREATE INDEX IF NOT EXISTS ix_log_err_fecha_hora ON auditoria.log_errores (fecha_hora DESC);
CREATE INDEX IF NOT EXISTS ix_log_err_usuario    ON auditoria.log_errores (usuario);
CREATE INDEX IF NOT EXISTS ix_log_err_modulo     ON auditoria.log_errores (modulo);
CREATE INDEX IF NOT EXISTS ix_log_err_codigo     ON auditoria.log_errores (codigo_error);
