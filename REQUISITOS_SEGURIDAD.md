# TiendaSys: requisitos de seguridad del sistema informático

## 1. Introducción

TiendaSys es un sistema de ventas e inventario para una tienda de tecnología. Está construido con
**Python + FastAPI + SQLAlchemy**, tiene una aplicación web (Jinja2 + Bootstrap 5) y usa una base de datos
**PostgreSQL** fragmentada en esquemas (`seguridad`, `catalogo`, `inventario`, `compras`, `ventas` y `auditoria`).

Este documento presenta la **metodología** que se utilizó para definir los requisitos de seguridad, la
**lista de requisitos** con el lugar del código donde se cumple cada uno, la forma de **verificarlos** y las
**brechas** que siguen abiertas.

---

## 2. Metodología

### 2.1 Marco de referencia

Los requisitos se definieron con dos referencias:

- **OWASP ASVS 4.0 (Application Security Verification Standard), nivel 1.** Es el estándar abierto de OWASP
  que lista los controles que debe cumplir una aplicación web. Se usaron estos capítulos:

  | Capítulo ASVS | Tema |
  |---|---|
  | V2 | Autenticación |
  | V3 | Gestión de sesiones |
  | V4 | Control de acceso |
  | V5 | Validación, sanitización y codificación |
  | V7 | Manejo de errores y registro (bitácora) |
  | V13 / V14 | Protección de la API web y configuración |

- **La tríada CID** (Confidencialidad, Integridad y Disponibilidad), ampliada con **Trazabilidad**, para
  clasificar los requisitos según el principio de seguridad que protegen.

### 2.2 Fases

1. **Identificación de activos.** Se determinó qué información hay que proteger:
   - credenciales de los usuarios (contraseñas);
   - sesiones (tokens de acceso);
   - datos de negocio (productos, stock, facturas, pagos, órdenes de compra, clientes y proveedores);
   - bitácoras de auditoría.
2. **Análisis de amenazas por pilar CID.**
   - *Confidencialidad:* robo de contraseñas, secuestro de sesión, acceso de un rol a módulos que no le
     corresponden y exposición de datos sensibles en los mensajes de error.
   - *Integridad:* inyección SQL, CSRF, datos inválidos y operaciones que quedan a medias (por ejemplo,
     una factura creada sin descontar el stock).
   - *Disponibilidad:* errores que dejan la base en un estado inconsistente y fallos de la bitácora que
     interrumpen el servicio.
   - *Trazabilidad:* operaciones sin responsable identificado y cambios hechos directamente en la base
     de datos que no quedan registrados.
3. **Definición de requisitos.** Cada amenaza se tradujo en uno o más requisitos (RS-xx), alineados con el
   capítulo correspondiente de ASVS.
4. **Implementación en dos capas.**
   - *Aplicación (FastAPI):* autenticación, sesiones, control de acceso por rol, CSRF, validación con
     Pydantic y auditoría mediante try/except.
   - *Base de datos (PostgreSQL):* esquemas separados, restricciones `CHECK`, `UNIQUE` y `FK`, y triggers
     de auditoría.
5. **Verificación.** Pruebas automáticas y consultas de evidencia (sección 4).

---

## 3. Lista de requisitos de seguridad

### 3.1 Autenticación (ASVS V2): Confidencialidad

| ID | Requisito | Implementación |
|---|---|---|
| RS-01 | Las contraseñas se almacenan con hash **bcrypt** (factor de costo 12) y nunca en texto plano. | `hashear()` en [app/modulos/seguridad/servicio.py](app/modulos/seguridad/servicio.py) |
| RS-02 | La base de datos rechaza cualquier valor que no sea un hash bcrypt. | `CHECK (contrasena_hash LIKE '$2%')` en [sql/02_seguridad.sql](sql/02_seguridad.sql) |
| RS-03 | La contraseña debe tener entre 8 y 72 caracteres. | `Field(min_length=8, max_length=72)` en [app/modulos/seguridad/esquemas.py](app/modulos/seguridad/esquemas.py) |
| RS-04 | Si el login falla, el mensaje es genérico ("Usuario o contraseña incorrectos") y no revela si el usuario existe. | `iniciar_sesion()` en [app/modulos/seguridad/servicio.py](app/modulos/seguridad/servicio.py) |
| RS-05 | Un usuario desactivado no puede iniciar sesión, y si ya tenía una sesión abierta la pierde de inmediato. | `iniciar_sesion()` y `construir_contexto()` en [app/core/auditoria.py](app/core/auditoria.py) |
| RS-31 | El correo, teléfono y dirección de clientes y proveedores se guardan cifrados con **AES-256-GCM** (doble vía); la clave está en `.env` (`CLAVE_CIFRADO`). | `TextoCifrado` en [app/core/cifrado.py](app/core/cifrado.py), [sql/10_cifrado.sql](sql/10_cifrado.sql) |

### 3.2 Gestión de sesiones (ASVS V3): Confidencialidad

| ID | Requisito | Implementación |
|---|---|---|
| RS-06 | El token de sesión es aleatorio y criptográficamente seguro (`secrets.token_hex(32)`) y único en la base de datos. | [app/modulos/seguridad/servicio.py](app/modulos/seguridad/servicio.py), `uq_sesiones_token` en [sql/02_seguridad.sql](sql/02_seguridad.sql) |
| RS-07 | Las sesiones vencen a las 8 horas (configurable con `SESION_HORAS`). | [app/config.py](app/config.py) |
| RS-08 | El token se valida contra la base de datos en cada petición, así que el logout tiene efecto inmediato. | `usuario_actual()` en [app/web/sesion.py](app/web/sesion.py) |
| RS-09 | La cookie de sesión va firmada con `SECRET_KEY`, es httpOnly y usa `SameSite=Lax`. | `SessionMiddleware` en [app/main.py](app/main.py) |
| RS-10 | La sesión se regenera al iniciar sesión, para evitar la fijación de sesión. | `request.session.clear()` en [app/web/routers/auth.py](app/web/routers/auth.py) |

### 3.3 Control de acceso (ASVS V4): Confidencialidad e Integridad

| ID | Requisito | Implementación |
|---|---|---|
| RS-11 | Control de acceso basado en roles (RBAC) con 5 roles: ADMINISTRADOR, VENDEDOR, BODEGUERO, COMPRAS y AUDITOR. | Diccionario `PERMISOS` en [app/web/sesion.py](app/web/sesion.py) |
| RS-12 | Mínimo privilegio: cada rol entra solo a los módulos que necesita, y solo el administrador ve la auditoría y la gestión de usuarios. | `requiere(area)` en [app/web/sesion.py](app/web/sesion.py) |
| RS-13 | Entrar sin permiso devuelve 403 y queda registrado con el código `ACCESO_DENEGADO`. | `AccesoDenegado` en [app/core/errores.py](app/core/errores.py) |
| RS-14 | Un administrador no puede desactivar su propia cuenta. | `cambiar_estado_usuario()` en [app/modulos/seguridad/servicio.py](app/modulos/seguridad/servicio.py) |

Matriz de permisos de la aplicación web:

| Área | ADMINISTRADOR | VENDEDOR | BODEGUERO | COMPRAS | AUDITOR |
|---|:-:|:-:|:-:|:-:|:-:|
| Seguridad (usuarios y roles) | ✔ | | | | |
| Catálogo (consulta) | ✔ | ✔ | | ✔ | ✔ |
| Catálogo (edición) | ✔ | | | | |
| Inventario | ✔ | | ✔ | | |
| Compras | ✔ | | ✔ | ✔ | |
| Ventas | ✔ | ✔ | | | |
| Auditoría | ✔ | | | | |

### 3.4 Validación de entradas y protección web (ASVS V5 y V13): Integridad

| ID | Requisito | Implementación |
|---|---|---|
| RS-15 | Los datos se validan dos veces: en el navegador (HTML5 + Bootstrap) y en el servidor (esquemas Pydantic). | [app/web/formularios.py](app/web/formularios.py), `esquemas.py` de cada módulo |
| RS-16 | La base de datos aplica restricciones `CHECK`, `UNIQUE`, `NOT NULL` y `FK` (stock ≥ 0, formato de cédula y RUC, correo, totales). | Scripts de [sql/](sql/) |
| RS-17 | Todos los formularios que modifican datos llevan un token **CSRF**, que se compara en tiempo constante (`compare_digest`). | `formulario()` en [app/web/sesion.py](app/web/sesion.py) |
| RS-18 | Todas las consultas son parametrizadas (SQLAlchemy), lo que previene la **inyección SQL**. | Todo el proyecto |
| RS-19 | Después del login solo se redirige a rutas locales, lo que evita las redirecciones abiertas. | `_destino_seguro()` en [app/web/routers/auth.py](app/web/routers/auth.py) |
| RS-20 | Jinja2 escapa la salida automáticamente, lo que protege contra **XSS**. | [app/web/plantillas.py](app/web/plantillas.py) |

### 3.5 Integridad de datos: Integridad y Disponibilidad

| ID | Requisito | Implementación |
|---|---|---|
| RS-21 | Las operaciones son atómicas: si algo falla, se hace ROLLBACK completo (por ejemplo, una factura sin stock suficiente no deja cambios). | `auditar()` en [app/core/auditoria.py](app/core/auditoria.py) |
| RS-22 | La base está fragmentada en un esquema por módulo y ninguna tabla queda en `public`. | [sql/01_crear_esquemas.sql](sql/01_crear_esquemas.sql) |

### 3.6 Auditoría y trazabilidad (ASVS V7): Trazabilidad

| ID | Requisito | Implementación |
|---|---|---|
| RS-23 | Toda operación exitosa (INSERT, UPDATE, DELETE, SELECT, LOGIN y LOGOUT) queda en `auditoria.log_movimientos`, con usuario, IP, fecha, hora, endpoint y datos anteriores y nuevos en JSONB. | `auditar()` en [app/core/auditoria.py](app/core/auditoria.py), [sql/07_auditoria.sql](sql/07_auditoria.sql) |
| RS-24 | Toda operación fallida queda en `auditoria.log_errores`, escrita con una conexión y una transacción independientes para que no se pierda con el rollback. | `registrar_error()` y `engine_auditoria` en [app/database.py](app/database.py) |
| RS-25 | Los triggers registran también los cambios hechos fuera del sistema (psql, pgAdmin, scripts), con `origen = 'TRIGGER'` y sin duplicar los registros de la aplicación. | [sql/09_triggers_auditoria.sql](sql/09_triggers_auditoria.sql) |
| RS-26 | Las contraseñas, tokens y hashes se enmascaran (`********`) en las bitácoras. | `sanitizar()` en [app/core/auditoria.py](app/core/auditoria.py); el trigger excluye `contrasena_hash` |
| RS-27 | Cada petición recibe un UUID (`X-Id-Solicitud`) que permite cruzar la petición con su registro en la bitácora. | Middleware `asignar_id_solicitud` en [app/main.py](app/main.py) |
| RS-28 | La bitácora se conserva aunque se borre el usuario (por eso `usuario_id` no tiene FK) y registra también los intentos hechos con usuarios inexistentes. | [sql/07_auditoria.sql](sql/07_auditoria.sql) |

### 3.7 Manejo de errores y configuración (ASVS V7 y V14): Confidencialidad

| ID | Requisito | Implementación |
|---|---|---|
| RS-29 | El usuario ve mensajes amigables en español. El detalle técnico (traza, SQLSTATE, mensaje de PostgreSQL) solo queda en `log_errores` y solo lo ve el administrador. | [app/core/errores.py](app/core/errores.py) |
| RS-30 | Las credenciales y la clave de firma se leen de `.env`, que está excluido en `.gitignore`. No hay credenciales en el código. | [app/config.py](app/config.py), [.env.example](.env.example) |

### 3.8 Resumen por pilar

| Pilar | Requisitos |
|---|---|
| Confidencialidad | RS-01 a RS-14, RS-26, RS-29, RS-30 y RS-31 |
| Integridad | RS-11 a RS-22 |
| Disponibilidad | RS-21, RS-24 (la falla de la bitácora no interrumpe la respuesta) |
| Trazabilidad | RS-23 a RS-28 |

---

## 4. Verificación

| Instrumento | Qué comprueba |
|---|---|
| [scripts/probar_auditoria.py](scripts/probar_auditoria.py) | Login correcto y fallido, operaciones exitosas y errores provocados a propósito: UNIQUE (409), FK (409), CHECK (422), stock insuficiente con rollback, credenciales inválidas con la contraseña enmascarada y cambios hechos por trigger. |
| [scripts/probar_web.py](scripts/probar_web.py) | Login, CSRF inválido (403), permisos por rol (vendedor y bodeguero), pantallas de auditoría, exportación a CSV y logout. |
| [sql/consultas_evidencia.sql](sql/consultas_evidencia.sql) | Consultas sobre `log_movimientos` y `log_errores` que sirven de evidencia de los registros. |

---

## 5. Brechas detectadas y recomendaciones

| # | Brecha | Riesgo | Recomendación |
|---|---|---|---|
| 1 | La **API REST (`/api/...`) no exige autenticación ni revisa roles**. El RBAC solo se aplica en la aplicación web, y la API acepta el header `X-Usuario`. | **Alto**: cualquiera con acceso a la API (por ejemplo, desde Swagger) puede crear usuarios, facturas o ajustes de stock. | Exigir un token Bearer válido en todos los endpoints de `/api` (salvo login) y aplicar la misma matriz `PERMISOS`. |
| 2 | No hay **bloqueo de cuenta ni límite de intentos de login**. | Medio: el sistema queda expuesto a ataques de fuerza bruta. | Bloquear la cuenta temporalmente después de N intentos fallidos (los intentos ya quedan en `log_errores`). |
| 3 | La cookie no exige HTTPS (`https_only=False`) y el sistema no fuerza HTTPS. | Medio: la sesión puede interceptarse en una red no cifrada. | En producción, servir por HTTPS y poner `https_only=True`. |
| 4 | La **política de contraseñas** solo exige longitud mínima. | Bajo a medio: los usuarios pueden elegir contraseñas débiles. | Exigir mayúsculas, números y símbolos, o comparar contra una lista de contraseñas comunes. |
| 5 | `PERMITIR_X_USUARIO=true` viene activado por defecto. | Alto si se olvida en producción: permite suplantar a cualquier usuario. | Poner el valor por defecto en `false` y activarlo solo en pruebas. |

---

## 6. Conclusión

Con la metodología OWASP ASVS 4.0 (nivel 1) y la clasificación CID se definieron e implementaron **30
requisitos de seguridad**, repartidos en dos capas: la aplicación y la base de datos. La aplicación web
cumple los controles de autenticación, sesiones, control de acceso, validación y auditoría. La principal
tarea pendiente es extender la autenticación y el control por roles a la API REST (brecha 1).
