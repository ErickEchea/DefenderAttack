<p align="center">
  <img src="docs/banner.svg" alt="TiendaSys: sistema integral de ventas, compras e inventario" width="100%">
</p>

<p align="center">
  <b>Aplicación web y API REST para gestionar una tienda de tecnología de principio a fin</b><br>
  <sub>Base de datos PostgreSQL fragmentada en 6 esquemas · Auditoría automática try / catch · Seguridad OWASP ASVS 4.0</sub>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.11+-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.11+">
  <img src="https://img.shields.io/badge/FastAPI-0.141-009688?style=for-the-badge&logo=fastapi&logoColor=white" alt="FastAPI">
  <img src="https://img.shields.io/badge/PostgreSQL-14+-4169E1?style=for-the-badge&logo=postgresql&logoColor=white" alt="PostgreSQL 14+">
  <img src="https://img.shields.io/badge/SQLAlchemy-2.1-D71F00?style=for-the-badge&logo=sqlalchemy&logoColor=white" alt="SQLAlchemy">
  <img src="https://img.shields.io/badge/Bootstrap-5-7952B3?style=for-the-badge&logo=bootstrap&logoColor=white" alt="Bootstrap 5">
  <img src="https://img.shields.io/badge/OWASP_ASVS-Nivel_1-1E293B?style=for-the-badge&logo=owasp&logoColor=white" alt="OWASP ASVS Nivel 1">
</p>

<p align="center">
  <a href="#que-hace">Qué hace</a> ·
  <a href="#capturas">Capturas</a> ·
  <a href="#modulos">Módulos y roles</a> ·
  <a href="#arquitectura">Arquitectura</a> ·
  <a href="#base-de-datos">Base de datos</a> ·
  <a href="#auditoria">Auditoría</a> ·
  <a href="#seguridad">Seguridad</a> ·
  <a href="#instalacion">Instalación</a>
</p>

<br>

<table align="center" width="100%">
  <tr>
    <td align="center" width="25%"><h3>🧩 6 Esquemas</h3><sub>Un esquema PostgreSQL por módulo<br>(cero tablas en <code>public</code>)</sub></td>
    <td align="center" width="25%"><h3>🗄️ 19 Tablas</h3><sub>Con llaves foráneas entre esquemas,<br><code>CHECK</code> y secuencias propias</sub></td>
    <td align="center" width="25%"><h3>🕵️ 100% Auditado</h3><sub>Bloque <code>try / catch</code> en app<br>+ triggers en 16 tablas</sub></td>
    <td align="center" width="25%"><h3>🔐 31 Controles</h3><sub>OWASP ASVS 4.0 Nivel 1,<br>bcrypt, CSRF, CSP y AES-256-GCM</sub></td>
  </tr>
</table>

---

<a id="que-hace"></a>
## 🏪 ¿Qué hace TiendaSys?

**TiendaSys** es un sistema completo de gestión comercial diseñado para una **tienda de tecnología** (laptops, periféricos, monitores, componentes y accesorios). Permite llevar el control diario del negocio desde una **interfaz web moderna** y, al mismo tiempo, expone todas sus operaciones mediante una **API REST documentada en Swagger**.

En lugar de llevar el inventario y las ventas por separado, **todo está conectado en tiempo real**:

1. **Catálogo centralizado:** registras productos con su categoría, marca, precio de compra, precio de venta e IVA.
2. **Abastecimiento por compras:** generas órdenes de compra a proveedores; al marcar una orden como **recibida**, la mercadería entra automáticamente a la bodega elegida y se registra en el kardex.
3. **Control de inventario por bodega:** ves cuántas unidades existen en cada bodega, recibes alertas cuando un producto baja de su stock mínimo, haces ajustes manuales justificados y consultas el historial completo (kardex) con saldo anterior y posterior.
4. **Facturación atómica y pagos:** al emitir una factura a un cliente, el sistema calcula subtotal, IVA y total en vivo, descuenta el stock y registra la salida en el kardex **dentro de una sola transacción**. Si falta stock en algún producto, se hace `ROLLBACK` total y no queda nada a medias.
5. **Control de acceso por roles:** cada empleado entra con su cuenta y solo ve los módulos que le corresponden (Administrador, Vendedor, Bodeguero, Compras o Auditor).
6. **Trazabilidad total (Auditoría):** cada acción exitosa y cada error (incluso intentos de acceso denegado o cambios hechos directamente por SQL) queda guardado con usuario, IP, fecha, hora y datos antes/después.

```mermaid
flowchart LR
    P["🚚 Proveedores"] -->|"1. Orden de compra"| C["📦 Compras<br/>(Recibir orden)"]
    C -->|"2. Suma stock<br/>+ entrada kardex"| I["🏬 Inventario<br/>(Stock por bodega)"]
    I -->|"3. Descuenta stock<br/>+ salida kardex"| V["🧾 Ventas<br/>(Facturas y pagos)"]
    V --> CL["🧑‍💼 Clientes"]

    C -.->|"try / catch"| A["🕵️ Auditoría<br/>log_movimientos · log_errores"]
    I -.->|"try / catch"| A
    V -.->|"try / catch"| A
```

> [!NOTE]
> Proyecto desarrollado para la actividad universitaria **"Fragmentación de base de datos en esquemas"**, demostrando cómo separar un sistema real en esquemas independientes de PostgreSQL con integridad referencial, auditoría integral y controles de seguridad.

---

<a id="capturas"></a>
## 📸 Capturas de la aplicación

<table>
  <tr>
    <td width="50%">
      <img src="docs/capturas/dashboard.png" alt="Dashboard principal">
      <p align="center"><b>📊 Dashboard principal</b><br><sub>Indicadores en vivo, alertas de stock bajo, gráfico de ventas de 7 días y últimas facturas</sub></p>
    </td>
    <td width="50%">
      <img src="docs/capturas/nueva-factura.png" alt="Emisión de nueva factura">
      <p align="center"><b>🧾 Emisión de factura</b><br><sub>Cálculo en vivo de subtotal, IVA y total con verificación de stock disponible por bodega</sub></p>
    </td>
  </tr>
  <tr>
    <td width="50%">
      <img src="docs/capturas/productos.png" alt="Catálogo de productos">
      <p align="center"><b>📦 Catálogo de productos</b><br><sub>Gestión CRUD con buscador, categorías, marcas, precios de compra/venta e IVA</sub></p>
    </td>
    <td width="50%">
      <img src="docs/capturas/stock.png" alt="Stock por bodega">
      <p align="center"><b>🏬 Stock por bodega</b><br><sub>Existencias actuales, umbral mínimo por producto y filtro rápido de stock bajo</sub></p>
    </td>
  </tr>
  <tr>
    <td width="50%">
      <img src="docs/capturas/kardex.png" alt="Kardex de movimientos">
      <p align="center"><b>🔄 Kardex de inventario</b><br><sub>Historial de entradas, salidas y ajustes con saldo antes y después de cada movimiento</sub></p>
    </td>
    <td width="50%">
      <img src="docs/capturas/login.png" alt="Inicio de sesión">
      <p align="center"><b>🔑 Inicio de sesión</b><br><sub>Autenticación con bcrypt y cookie firmada; todo intento exitoso o fallido queda auditado</sub></p>
    </td>
  </tr>
  <tr>
    <td width="50%">
      <img src="docs/capturas/auditoria-movimientos.png" alt="Auditoría de movimientos">
      <p align="center"><b>✅ Auditoría · Movimientos</b><br><sub>Registro de operaciones exitosas (<code>log_movimientos</code>) con filtros y exportación a CSV</sub></p>
    </td>
    <td width="50%">
      <img src="docs/capturas/auditoria-errores.png" alt="Auditoría de errores">
      <p align="center"><b>❌ Auditoría · Errores</b><br><sub>Fallos capturados en bloque <code>catch</code> (<code>log_errores</code>) con código SQLSTATE y traza</sub></p>
    </td>
  </tr>
</table>

---

<a id="modulos"></a>
## ✨ Módulos y roles de usuario

### ¿Qué puedes hacer en cada módulo?

| Módulo | Funcionalidades principales |
|---|---|
| 📊 **Dashboard** | Resumen ejecutivo con productos activos, clientes activos, ventas del día, alertas de stock bajo, errores en las últimas 24 h, gráfico de ventas de los últimos 7 días y últimas facturas emitidas. |
| 🧾 **Ventas** | Gestión de clientes (con datos de contacto cifrados), emisión de facturas multipropósito con descuento automático de stock, registro de pagos (efectivo, tarjeta, transferencia) y anulación de facturas con reversión. |
| 📦 **Catálogo** | CRUD completo de productos, categorías y marcas, control de códigos SKU, precios de compra/venta, porcentaje de IVA y buscador paginado. |
| 🏬 **Inventario** | Consulta de existencias por bodega, filtro de productos con stock bajo, administración de bodegas, ajustes manuales de stock y consulta filtrada del kardex. |
| 🚚 **Compras** | Registro de proveedores (datos sensibles cifrados), creación de órdenes de compra, recepción de mercadería (incrementa stock y registra entrada en kardex) y anulación de órdenes. |
| 👥 **Seguridad** | Alta y edición de usuarios, asignación de múltiples roles, activación/desactivación inmediata (revoca el acceso al instante) y contraseñas protegidas con bcrypt. |
| 🕵️ **Auditoría** | Consulta de `log_movimientos` y `log_errores`, filtros combinados por usuario, módulo, operación, origen (`APP` / `TRIGGER`) y rango de fechas, inspección de JSON anterior/nuevo, traza de errores y **exportación a CSV**. |

> Además de la interfaz web en `/`, todas las operaciones están disponibles como **API REST** bajo `/api` con documentación interactiva Swagger en `/docs`.

### Matriz de roles y permisos (RBAC)

Cada usuario accede únicamente a las pantallas que necesita para su trabajo (*principio de mínimo privilegio*):

| Área del sistema | Administrador | Vendedor | Bodeguero | Compras | Auditor |
|---|:-:|:-:|:-:|:-:|:-:|
| **Seguridad** (usuarios y roles) | ✅ | — | — | — | — |
| **Catálogo** (consulta) | ✅ | ✅ | — | ✅ | ✅ |
| **Catálogo** (crear / editar) | ✅ | — | — | — | — |
| **Inventario** (stock, kardex, ajustes) | ✅ | — | ✅ | — | — |
| **Compras** (proveedores y órdenes) | ✅ | — | ✅ | ✅ | — |
| **Ventas** (clientes, facturas, pagos) | ✅ | ✅ | — | — | — |
| **Auditoría** (movimientos, errores, CSV) | ✅ | — | — | — | — |

Si un usuario intenta entrar a una ruta fuera de su rol, recibe **403 Acceso denegado** y el intento queda registrado en `auditoria.log_errores`.

---

<a id="arquitectura"></a>
## 🏗️ Arquitectura del sistema

Tanto la **aplicación web** (Jinja2 + Bootstrap 5) como la **API REST** consumen **exactamente la misma capa de servicios** (`servicio.py` de cada módulo). De este modo, las reglas de negocio, validaciones y auditoría funcionan de forma idéntica sin importar desde dónde se ejecute una acción.

```mermaid
flowchart LR
    U(["👤 Usuario web"]) --> WEB["🖥️ Interfaz Web<br/>Jinja2 + Bootstrap 5 + Chart.js"]
    C(["🔌 Cliente HTTP"]) --> API["⚙️ API REST<br/>/api · OpenAPI / Swagger"]

    subgraph APP["⚡ Backend FastAPI (app/)"]
        WEB --> SRV
        API --> SRV
        SRV["📦 servicio.py<br/>Lógica de negocio por módulo"] --> AUD["🕵️ auditar()<br/>Context manager try / except"]
    end

    subgraph DB["🐘 PostgreSQL · tiendasys"]
        direction TB
        NEG["Esquemas de negocio<br/>seguridad · catalogo · inventario<br/>compras · ventas"]
        LOG["Esquema auditoria<br/>log_movimientos · log_errores"]
    end

    AUD -->|"try: operación + log_movimientos<br/>en la misma transacción"| NEG
    AUD -.->|"catch: ROLLBACK + log_errores<br/>en conexión independiente"| LOG
    NEG -.->|"Triggers SQL: cambios hechos<br/>fuera de la aplicación"| LOG
```

### ¿Qué ocurre internamente al emitir una factura?

```mermaid
sequenceDiagram
    autonumber
    actor V as Vendedor
    participant W as Interfaz Web
    participant S as servicio.py + auditar()
    participant DB as PostgreSQL

    V->>W: Completa la factura y pulsa "Emitir factura"
    W->>W: Verifica sesión activa, token CSRF y datos (Pydantic)
    W->>S: crear_factura(...)
    S->>DB: BEGIN · SET LOCAL tiendasys.origen = 'APP'
    S->>DB: INSERT ventas.facturas + ventas.detalle_factura
    S->>DB: UPDATE inventario.stock (descuenta unidades)
    S->>DB: INSERT inventario.movimientos_inventario (kardex)
    alt Todo sale bien (bloque try)
        S->>DB: INSERT auditoria.log_movimientos
        S->>DB: COMMIT ✅
        W-->>V: "Factura FAC-000016 emitida correctamente"
    else Ocurre un error, p. ej. stock insuficiente (bloque catch)
        S->>DB: ROLLBACK ↩️ (no queda nada guardado a medias)
        S->>DB: Nueva conexión: INSERT auditoria.log_errores
        W-->>V: "No hay stock suficiente para el producto PRD-0001…"
    end
```

---

<a id="base-de-datos"></a>
## 🗄️ Base de datos fragmentada en esquemas

La base `tiendasys` separa sus **19 tablas** en **6 esquemas independientes de PostgreSQL** (uno por módulo de negocio más `auditoria`). Esta fragmentación lógica aporta orden, aislamiento por dominio y la posibilidad de asignar permisos de base de datos por módulo.

| Esquema | Tablas (19 en total) | Responsabilidad |
|---|---|---|
| `seguridad` | `usuarios`, `roles`, `usuario_rol`, `sesiones` | Autenticación (bcrypt), perfiles RBAC y control de sesiones activas. |
| `catalogo` | `categorias`, `marcas`, `productos` | Catálogo comercial con precios de compra/venta, SKU e IVA. |
| `inventario` | `bodegas`, `stock`, `movimientos_inventario` | Existencias por bodega (`cantidad >= 0`) y kardex de entradas/salidas/ajustes. |
| `compras` | `proveedores`, `ordenes_compra`, `detalle_orden_compra` | Abastecimiento a proveedores; recibir una orden incrementa el stock automáticamente. |
| `ventas` | `clientes`, `facturas`, `detalle_factura`, `pagos` | Facturación transaccional, cobros y actualización automática del inventario. |
| `auditoria` | `log_movimientos`, `log_errores` | Bitácora forense de todas las operaciones exitosas y fallidas. |

### Reglas de diseño e integridad en PostgreSQL

- 🚫 **Cero tablas en `public`:** incluso la extensión `pgcrypto` se instala en el esquema `seguridad`.
- 🔗 **Integridad referencial entre esquemas:** llaves foráneas explícitas cruzan esquemas (por ejemplo `ventas.detalle_factura.producto_id → catalogo.productos.id`).
- ✅ **Reglas en el motor (`CHECK`, `UNIQUE`, `NOT NULL`):** stock nunca negativo, estados válidos, formato de cédula/RUC, cuadre del kardex (`cantidad_posterior`) y coherencia `total = subtotal + impuesto`.
- 🔢 **Secuencias y columnas generadas:** numeración automática por esquema (`FAC-000001`, `OC-000001`) y subtotales calculados automáticamente con `GENERATED ALWAYS AS`.
- 🔐 **Cifrado de datos personales:** correo, teléfono y dirección de clientes y proveedores se almacenan cifrados con **AES-256-GCM**.

<details>
<summary><b>Ver diagrama de relaciones entre esquemas (llaves foráneas)</b></summary>

<br>

```mermaid
flowchart LR
    subgraph seguridad
        usuarios
        roles
        usuario_rol
        sesiones
    end
    subgraph catalogo
        categorias
        marcas
        productos
    end
    subgraph inventario
        bodegas
        stock
        movimientos_inventario
    end
    subgraph compras
        proveedores
        ordenes_compra
        detalle_orden_compra
    end
    subgraph ventas
        clientes
        facturas
        detalle_factura
        pagos
    end

    usuario_rol --> usuarios
    usuario_rol --> roles
    sesiones --> usuarios

    productos --> categorias
    productos --> marcas

    stock --> productos
    stock --> bodegas
    movimientos_inventario --> productos
    movimientos_inventario --> bodegas
    movimientos_inventario --> usuarios

    ordenes_compra --> proveedores
    ordenes_compra --> bodegas
    ordenes_compra --> usuarios
    detalle_orden_compra --> ordenes_compra
    detalle_orden_compra --> productos

    facturas --> clientes
    facturas --> bodegas
    facturas --> usuarios
    detalle_factura --> facturas
    detalle_factura --> productos
    pagos --> facturas
    pagos --> usuarios
```

Cada flecha representa una llave foránea desde la tabla hija hacia la tabla padre, muchas de ellas cruzando entre esquemas distintos.

</details>

<details>
<summary><b>Ver modelo entidad-relación (ER)</b></summary>

<br>

```mermaid
erDiagram
    seguridad_usuarios ||--o{ seguridad_usuario_rol : tiene
    seguridad_roles ||--o{ seguridad_usuario_rol : asignado
    seguridad_usuarios ||--o{ seguridad_sesiones : inicia
    catalogo_categorias ||--o{ catalogo_productos : agrupa
    catalogo_marcas |o--o{ catalogo_productos : fabrica
    catalogo_productos ||--o{ inventario_stock : existe_en
    inventario_bodegas ||--o{ inventario_stock : almacena
    catalogo_productos ||--o{ inventario_movimientos_inventario : kardex
    inventario_bodegas ||--o{ inventario_movimientos_inventario : kardex
    compras_proveedores ||--o{ compras_ordenes_compra : recibe
    inventario_bodegas ||--o{ compras_ordenes_compra : destino
    seguridad_usuarios ||--o{ compras_ordenes_compra : registra
    compras_ordenes_compra ||--|{ compras_detalle_orden_compra : contiene
    catalogo_productos ||--o{ compras_detalle_orden_compra : pedido
    ventas_clientes ||--o{ ventas_facturas : compra
    seguridad_usuarios ||--o{ ventas_facturas : vende
    inventario_bodegas ||--o{ ventas_facturas : despacha
    ventas_facturas ||--|{ ventas_detalle_factura : contiene
    catalogo_productos ||--o{ ventas_detalle_factura : vendido
    ventas_facturas ||--o{ ventas_pagos : cobra

    ventas_facturas {
        int id PK
        varchar numero UK
        int cliente_id FK
        int usuario_id FK
        int bodega_id FK
        numeric total
        varchar estado
    }
    ventas_detalle_factura {
        int id PK
        int factura_id FK
        int producto_id FK "catalogo.productos"
        int cantidad
        numeric subtotal "generada"
    }
    inventario_stock {
        int id PK
        int producto_id FK "catalogo.productos"
        int bodega_id FK
        int cantidad "CHECK >= 0"
    }
    auditoria_log_movimientos {
        bigint id PK
        varchar usuario
        date fecha
        time hora
        text accion_realizada
        varchar modulo
        varchar operacion
        jsonb datos_anteriores
        jsonb datos_nuevos
        inet ip_origen
        varchar origen "APP o TRIGGER"
    }
    auditoria_log_errores {
        bigint id PK
        varchar usuario
        date fecha
        time hora
        text accion_intentada
        text mensaje_error
        varchar codigo_error "SQLSTATE"
        text traza_error
        jsonb datos_entrada
        inet ip_origen
    }
```

</details>

---

<a id="auditoria"></a>
## 🕵️ Auditoría try / catch y Triggers SQL

El núcleo de trazabilidad es [`auditar()`](app/core/auditoria.py), un *context manager* que envuelve **todas** las operaciones de negocio (altas, ediciones, bajas, consultas, logins y logouts):

```python
with auditar(db, ctx, accion="Crear factura", modulo="ventas", tabla="facturas",
             operacion="INSERT", datos_entrada=datos) as op:
    ...  # lógica de negocio
    op.accion_realizada = f"Creó factura {factura.numero} por ${factura.total}"
```

<table>
  <tr>
    <th width="50%">✅ Bloque <code>try</code> → <code>auditoria.log_movimientos</code></th>
    <th width="50%">❌ Bloque <code>catch</code> → <code>auditoria.log_errores</code></th>
  </tr>
  <tr>
    <td valign="top">
      La operación de negocio y su asiento de auditoría se confirman <b>juntos en la misma transacción</b>.
      <br><br>
      Registra: usuario, fecha y hora, descripción legible de la acción (<i>"Creó factura FAC-000006 por $48.07"</i>), módulo, tabla, operación, <b>snapshot anterior y nuevo en JSONB</b>, IP, endpoint, duración en milisegundos y UUID de solicitud.
    </td>
    <td valign="top">
      Se ejecuta un <b>ROLLBACK</b> completo de la operación fallida y el error se guarda usando <b>una conexión independiente</b> para que no se pierda al revertir la transacción.
      <br><br>
      Registra: acción intentada, mensaje y código de error (SQLSTATE o regla de negocio), estado HTTP, tipo de excepción, <b>traza completa</b> y datos de entrada con contraseñas enmascaradas (<code>********</code>).
    </td>
  </tr>
</table>

### Traducción automática de errores de PostgreSQL y negocio

| Escenario | Código capturado | Respuesta HTTP |
|---|---|---|
| Cliente o usuario duplicado | `23505` (`UNIQUE`) | `409 Conflict` |
| Factura con cliente o producto inexistente | `23503` (`FOREIGN KEY`) | `409 Conflict` |
| Eliminar una categoría con productos asociados | `23001` (`RESTRICT`) | `409 Conflict` |
| Cédula o dato fuera de formato válido | `23514` (`CHECK`) | `422 Unprocessable Entity` |
| Factura sin existencias suficientes | `STOCK_INSUFICIENTE` | `409 Conflict` (con rollback total) |
| Contraseña incorrecta | `CREDENCIALES_INVALIDAS` | `401 Unauthorized` |
| Registro inexistente | `NO_ENCONTRADO` | `404 Not Found` |

### Cobertura fuera de la aplicación (Triggers en PostgreSQL)

[`sql/09_triggers_auditoria.sql`](sql/09_triggers_auditoria.sql) instala triggers en **16 tablas** para capturar cualquier `INSERT`, `UPDATE` o `DELETE` realizado directamente desde `psql`, `pgAdmin` o scripts externos (marcándolos con `origen = 'TRIGGER'`).

Para evitar duplicados, la aplicación etiqueta su transacción con `SET LOCAL tiendasys.origen = 'APP'`; al ver esa etiqueta, el trigger omite su escritura porque la aplicación ya guarda el registro enriquecido.

<details>
<summary><b>Ver estructura completa de las tablas de auditoría</b></summary>

<br>

| `auditoria.log_movimientos` (try) | `auditoria.log_errores` (catch) |
|---|---|
| `id` (`bigserial` PK) | `id` (`bigserial` PK) |
| `usuario`, `usuario_id` | `usuario`, `usuario_id` |
| `fecha`, `hora`, `fecha_hora` | `fecha`, `hora`, `fecha_hora` |
| `accion_realizada` | `accion_intentada` |
| `modulo`, `tabla_afectada`, `operacion`, `registro_id` | `modulo`, `tabla_afectada`, `operacion`, `registro_id` |
| `datos_anteriores`, `datos_nuevos` (`jsonb`) | `mensaje_error`, `detalle_error`, `codigo_error`, `codigo_http` |
| `ip_origen` (`inet`), `user_agent`, `endpoint`, `metodo_http` | `tipo_excepcion`, `traza_error` (stack trace) |
| `resultado` (`'EXITO'`), `origen` (`'APP'` / `'TRIGGER'`) | `datos_entrada` (`jsonb`, contraseñas enmascaradas) |
| `id_solicitud` (`uuid`), `duracion_ms`, `usuario_bd`, `aplicacion` | `ip_origen`, `user_agent`, `endpoint`, `metodo_http`, `resultado` (`'ERROR'`), `id_solicitud`, `duracion_ms`, `usuario_bd`, `aplicacion` |

- Operaciones auditadas: `INSERT`, `UPDATE`, `DELETE`, `SELECT`, `LOGIN`, `LOGOUT`.
- Ambas tablas cuentan con índices por `fecha_hora`, `usuario` y `modulo`.
- `usuario_id` no lleva llave foránea intencionalmente para conservar la bitácora aunque se elimine un usuario o se intente ingresar con un usuario inexistente.
- Cada respuesta HTTP devuelve el header `X-Id-Solicitud`, enlazado con `id_solicitud` en la bitácora.

</details>

---

<a id="seguridad"></a>
## 🔐 Seguridad

Los controles se diseñaron bajo **OWASP ASVS 4.0 (Nivel 1)** y la tríada **CID** (Confidencialidad, Integridad y Disponibilidad) más Trazabilidad: **31 requisitos** aplicados en dos capas (aplicación y base de datos).

| | Control implementado |
|---|---|
| 🔑 | **Contraseñas con bcrypt (costo 12):** la base de datos valida mediante `CHECK` que nunca se almacene texto plano. |
| 🎫 | **Sesiones verificadas en BD:** tokens aleatorios con vencimiento a las 8 horas; cerrar sesión o desactivar un usuario revoca el acceso al instante. |
| 🍪 | **Cookies endurecidas:** cookie de sesión firmada (`itsdangerous`), `HttpOnly`, `SameSite=Lax` y regeneración al iniciar sesión. |
| 🛡️ | **Protección CSRF:** token aleatorio verificado con comparación segura en tiempo constante en todos los formularios `POST`. |
| 🧱 | **Cabeceras de seguridad HTTP:** `Content-Security-Policy` estricta con *nonce* por petición, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy`, `Permissions-Policy`, `COOP` y `CORP`. |
| 👮 | **RBAC con mínimo privilegio:** control de acceso por rol tanto en menús como en dependencias del servidor. |
| 💉 | **Anti-SQLi y Anti-XSS:** consultas 100% parametrizadas con SQLAlchemy y escape automático en plantillas Jinja2. |
| 🔐 | **Cifrado en reposo (AES-256-GCM):** correo, teléfono y dirección de clientes y proveedores cifrados antes de persistirse. |
| 🙈 | **Privacidad en bitácoras:** contraseñas y tokens enmascarados automáticamente; las trazas técnicas solo son visibles para el administrador. |

📄 Consulta el matrizado completo de los 31 requisitos, su ubicación en el código y las observaciones de despliegue en [**REQUISITOS_SEGURIDAD.md**](REQUISITOS_SEGURIDAD.md).

---

<a id="instalacion"></a>
## 🚀 Instalación y puesta en marcha

### Requisitos previos
- [Python 3.11 o superior](https://www.python.org/downloads/)
- [PostgreSQL 14 o superior](https://www.postgresql.org/download/) (probado con PostgreSQL 18)

### 1. Clonar el repositorio

```powershell
git clone https://github.com/ErickEchea/Practica-tienda-.git
cd Practica-tienda-
```

### 2. Crear entorno virtual e instalar dependencias

```powershell
py -3.11 -m venv venv
.\venv\Scripts\activate
pip install -r requirements.txt
```

*(En Linux/macOS activa el entorno con `source venv/bin/activate`.)*

### 3. Configurar variables de entorno

```powershell
copy .env.example .env
```

Edita `.env` y completa:

| Variable | Descripción |
|---|---|
| `DB_CONTRASENA` | Contraseña de tu usuario de PostgreSQL. |
| `SECRET_KEY` | Cadena aleatoria larga para firmar la cookie de sesión. |
| `CLAVE_CIFRADO` | Clave AES de 32 bytes codificada en base64 URL-safe (generada abajo). |

Genera una clave segura para `CLAVE_CIFRADO`:

```powershell
python -c "import os,base64; print(base64.urlsafe_b64encode(os.urandom(32)).decode())"
```

> [!WARNING]
> Si pierdes `CLAVE_CIFRADO`, no se podrán descifrar los datos sensibles guardados (correo, teléfono y dirección). Nunca subas `.env` al repositorio (ya está ignorado en `.gitignore`).

### 4. Crear la base de datos y cargar los datos de ejemplo

```powershell
python scripts/inicializar_bd.py
```

*(Agrega `--reset` si deseas eliminar y recrear la base `tiendasys` desde cero.)*

Este script crea la base `tiendasys`, ejecuta en orden `sql/01` hasta `sql/10`, cifra los datos personales iniciales y muestra el resumen de filas creadas por tabla.

### 5. Ejecutar la aplicación

```powershell
uvicorn app.main:app --reload
```

| Servicio | URL local |
|---|---|
| 🖥️ **Aplicación web** | http://127.0.0.1:8000/ |
| 📘 **API REST (Swagger UI)** | http://127.0.0.1:8000/docs |

### 👤 Usuarios de demostración

| Usuario | Contraseña | Rol | Acceso en la aplicación |
|---|---|---|---|
| **`admin`** | **`Admin123!`** | Administrador | Todos los módulos, incluida Auditoría y Seguridad |
| `jperez`, `mlopez` | `Clave123!` | Vendedor | Ventas, clientes y consulta de catálogo |
| `cgarcia` | `Clave123!` | Bodeguero | Inventario (stock, kardex, ajustes) y compras |
| `atorres` | `Clave123!` | Compras | Proveedores, órdenes de compra y consulta de catálogo |
| `lruiz` | `Clave123!` | Auditor | Dashboard y consulta de catálogo |

Datos iniciales precargados: 6 usuarios, 5 roles, 7 categorías, 9 marcas, 12 productos, 2 bodegas, 3 proveedores, 6 clientes, 2 órdenes de compra y 5 facturas con pagos y kardex.

> [!CAUTION]
> Estas credenciales son únicamente para pruebas locales y demostración académica. Cámbialas antes de cualquier uso real.

---

## 🧪 Pruebas automáticas y evidencias SQL

```powershell
python scripts/probar_auditoria.py --en-proceso   # prueba la API y auditoría sin levantar servidor
python scripts/probar_web.py                      # recorre flujos reales en la interfaz web
```

- **`probar_auditoria.py`**: ejecuta operaciones exitosas (login, clientes, facturas, pagos, compras, ajustes) y provoca errores controlados (duplicados, FK, `CHECK`, stock insuficiente, credenciales inválidas) más un `UPDATE` directo por SQL para comprobar el trigger.
- **`probar_web.py`**: valida el flujo completo en la web (login fallido/exitoso, facturación, cobros, compras, errores CSRF/stock, permisos por rol, pantallas de auditoría, exportación CSV y logout).

Para generar evidencia directa desde PostgreSQL:

```powershell
psql -h localhost -U postgres -d tiendasys -f sql/consultas_evidencia.sql
```

---

## 📚 Referencia técnica

<details>
<summary><b>Endpoints de la API REST</b> (prefijo <code>/api</code>)</summary>

<br>

| Módulo | Endpoints principales |
|---|---|
| `seguridad` | CRUD `/api/seguridad/roles`; `GET/POST/PUT /api/seguridad/usuarios` (sin DELETE: los usuarios se desactivan); `POST/DELETE /api/seguridad/usuarios/{id}/roles/{rol}`; `POST /api/seguridad/login`, `/api/seguridad/logout`; `GET /api/seguridad/csrf-token` |
| `catalogo` | CRUD `/api/catalogo/categorias`, `/api/catalogo/marcas`, `/api/catalogo/productos` |
| `inventario` | CRUD `/api/inventario/bodegas`; `GET /api/inventario/stock`; `POST /api/inventario/ajustes`; `GET /api/inventario/movimientos` |
| `compras` | CRUD `/api/compras/proveedores`; `POST/GET /api/compras/ordenes`; `POST /api/compras/ordenes/{id}/recibir` y `/anular` |
| `ventas` | CRUD `/api/ventas/clientes`; `POST/GET /api/ventas/facturas`; `POST /api/ventas/facturas/{id}/pagos` y `/anular`; `GET /api/ventas/pagos` |
| `auditoria` | `GET /api/auditoria/movimientos`, `/api/auditoria/errores` (filtros `usuario`, `modulo`, `operacion`, `origen`, `desde`, `hasta`), `/api/auditoria/resumen` |
| `sistema` | `GET /api/`, `GET /api/salud` |

**CRUD** = `GET` (listar y obtener), `POST` (crear), `PUT` (actualizar), `DELETE` (eliminar) y `POST /buscar` (búsqueda). Los listados se filtran con `POST /api/<recurso>/buscar` enviando el término en el cuerpo (`{"buscar": "..."}`); el término de búsqueda nunca va en la URL.

En la API el usuario se autentica mediante Bearer Token obtenido en `POST /api/seguridad/login`. El header `X-Usuario` solo se acepta para pruebas locales si se activa `PERMITIR_X_USUARIO=true` en `.env` (desactivado por defecto).

Las rutas de `seguridad` (usuarios y roles) y `auditoria` solo responden a las IP de `ADMIN_IPS_PERMITIDAS`, y toda petición que modifica datos exige token anti-CSRF cuando viene de un navegador.

</details>

<details>
<summary><b>Rutas de la aplicación web</b></summary>

<br>

| Módulo | Rutas | Descripción |
|---|---|---|
| Login | `/login` | Autenticación web auditada (exitosos en `log_movimientos`, fallidos en `log_errores`). |
| Dashboard | `/` | KPIs diarios, stock bajo, gráfico de ventas de 7 días y últimas facturas. |
| Seguridad | `/seguridad/usuarios` | Listado con buscador/paginación, alta, edición, asignación de roles y activación. |
| Catálogo | `/catalogo/productos`, `/categorias`, `/marcas` | Gestión del catálogo; consulta habilitada para Vendedor, Compras y Auditor. |
| Inventario | `/inventario/stock`, `/movimientos`, `/ajuste`, `/bodegas` | Stock por bodega, kardex con filtros, ajustes manuales y bodegas. |
| Compras | `/compras/proveedores`, `/compras/ordenes`, `/compras/ordenes/nueva` | Proveedores y órdenes de compra con recepción directa al inventario. |
| Ventas | `/ventas/clientes`, `/ventas/facturas/nueva`, `/ventas/facturas` | Clientes, facturación con cálculo en vivo, pagos y anulación. |
| Auditoría | `/auditoria/movimientos`, `/auditoria/errores` | Exclusivo administrador: filtros avanzados, detalle JSON/traza y exportación CSV. |

</details>

<details>
<summary><b>Estructura del proyecto</b></summary>

<br>

```text
Practica-tienda-/
├── .env.example               Plantilla de variables de entorno (copiar a .env)
├── requirements.txt           Dependencias de Python
├── README.md                  Documentación principal del proyecto
├── REQUISITOS_SEGURIDAD.md    Matriz de 31 requisitos OWASP ASVS 4.0 + CID
├── docs/                      Banner SVG y capturas de pantalla
├── sql/
│   ├── 01_crear_esquemas.sql … 08_datos_iniciales.sql
│   ├── 09_triggers_auditoria.sql
│   ├── 10_cifrado.sql
│   └── consultas_evidencia.sql, consultas_cifrado.sql
├── scripts/
│   ├── inicializar_bd.py      Crea la base, ejecuta los SQL y carga datos iniciales
│   ├── cifrar_datos.py        Cifra los datos personales existentes
│   ├── probar_auditoria.py    Pruebas automáticas de API y auditoría
│   └── probar_web.py          Pruebas end-to-end de la aplicación web
└── app/
    ├── main.py                Punto de entrada FastAPI (API en /api, web en /, CSP y cabeceras)
    ├── config.py, database.py Configuración y conexión SQLAlchemy
    ├── core/
    │   ├── auditoria.py       Context manager try/except de auditoría
    │   ├── errores.py         Traducción de códigos SQLSTATE y excepciones a HTTP
    │   ├── cifrado.py         Cifrado autenticado AES-256-GCM
    │   └── crud.py            Fábrica reutilizable de endpoints CRUD auditados
    ├── modulos/               Un paquete por esquema PostgreSQL
    │   └── seguridad/ catalogo/ inventario/ compras/ ventas/ auditoria/
    │       (modelos.py, esquemas.py, servicio.py, rutas.py)
    └── web/                   Interfaz web (reutiliza servicio.py de cada módulo)
        ├── sesion.py          Sesión, RBAC, CSRF y mensajes flash
        ├── formularios.py     Validación con esquemas Pydantic
        ├── routers/           Rutas web por módulo
        ├── templates/         Plantillas Jinja2
        └── static/            CSS, JS, Bootstrap 5, Bootstrap Icons y Chart.js
```

</details>

---

## 🛠️ Stack tecnológico

| Capa | Tecnologías |
|---|---|
| **Backend** | Python 3.11+, FastAPI, SQLAlchemy 2, Pydantic 2, Uvicorn |
| **Base de datos** | PostgreSQL 14+ (esquemas, FKs entre esquemas, `CHECK`, secuencias, columnas generadas, triggers, `JSONB`) |
| **Frontend** | Jinja2, Bootstrap 5, Bootstrap Icons, Chart.js, JavaScript |
| **Seguridad** | `bcrypt`, AES-256-GCM (`cryptography`), cookies firmadas (`itsdangerous`), CSRF, CSP con nonce |
| **Pruebas** | `httpx` y `TestClient` de FastAPI |

---

<p align="center">
  Desarrollado por <a href="https://github.com/ErickEchea"><b>@ErickEchea</b></a> · Proyecto académico <i>"Fragmentación de base de datos en esquemas"</i>
</p>
