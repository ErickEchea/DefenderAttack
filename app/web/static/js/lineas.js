/* Tabla de líneas de detalle (factura u orden de compra) con totales en vivo.
 * Los cálculos replican las columnas generadas de PostgreSQL:
 *   subtotal = round(cantidad * precio - descuento, 2)
 *   impuesto = round(subtotal * iva / 100, 2)
 * El servidor recalcula todo; esto es solo una vista previa para el usuario. */
(function () {
  'use strict';

  const redondear = (n) => Math.round((n + Number.EPSILON) * 100) / 100;
  const dinero = (n) => '$ ' + redondear(n).toLocaleString('es-EC', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  const escapar = (s) => String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

  window.iniciarLineas = function (cfg) {
    // cfg: { modo: 'venta' | 'compra', productos, filas, cuerpo, bodega, botonAgregar, totales: {subtotal, iva, total} }
    const cuerpo = document.querySelector(cfg.cuerpo);
    const bodega = document.querySelector(cfg.bodega);
    const esVenta = cfg.modo === 'venta';
    const porId = new Map(cfg.productos.map((p) => [String(p.id), p]));
    const opciones = '<option value="">— Seleccione un producto —</option>' + cfg.productos
      .map((p) => `<option value="${p.id}">${escapar(p.codigo)} - ${escapar(p.nombre)}</option>`).join('');

    function crearFila(inicial) {
      const tr = document.createElement('tr');
      tr.innerHTML = `
        <td class="col-producto">
          <select name="producto_id" class="form-select form-select-sm" required>${opciones}</select>
          <div class="form-text info-stock"></div>
        </td>
        <td class="col-cantidad"><input type="number" name="cantidad" class="form-control form-control-sm text-end" min="1" step="1" value="1" required></td>
        ${esVenta
          ? `<td class="text-end precio text-nowrap">—</td>
             <td class="col-monto"><input type="number" name="descuento" class="form-control form-control-sm text-end" min="0" step="0.01" value="0"></td>`
          : `<td class="col-monto"><input type="number" name="costo_unitario" class="form-control form-control-sm text-end" min="0" step="0.01" required></td>`}
        <td class="text-end iva text-nowrap">—</td>
        <td class="text-end subtotal text-nowrap">—</td>
        <td class="text-end total fw-semibold text-nowrap">—</td>
        <td class="text-end"><button type="button" class="btn btn-sm btn-outline-danger quitar" title="Quitar línea"><i class="bi bi-x-lg"></i></button></td>`;
      cuerpo.appendChild(tr);
      if (inicial) {
        tr.querySelector('[name=producto_id]').value = inicial.producto_id || '';
        if (inicial.cantidad) tr.querySelector('[name=cantidad]').value = inicial.cantidad;
        const monto = tr.querySelector(esVenta ? '[name=descuento]' : '[name=costo_unitario]');
        const valor = esVenta ? inicial.descuento : inicial.costo_unitario;
        if (valor !== undefined && valor !== null && valor !== '') monto.value = valor;
      }
      return tr;
    }

    function recalcular() {
      let sub = 0, iva = 0;
      cuerpo.querySelectorAll('tr').forEach((tr) => {
        const p = porId.get(tr.querySelector('[name=producto_id]').value);
        const cantidad = parseInt(tr.querySelector('[name=cantidad]').value, 10) || 0;
        const info = tr.querySelector('.info-stock');
        if (!p) {
          ['.iva', '.subtotal', '.total'].forEach((s) => (tr.querySelector(s).textContent = '—'));
          if (esVenta) tr.querySelector('.precio').textContent = '—';
          info.textContent = '';
          return;
        }
        let precio;
        if (esVenta) {
          precio = p.precio_venta;
          tr.querySelector('.precio').textContent = dinero(precio);
        } else {
          const costo = tr.querySelector('[name=costo_unitario]');
          if (costo.value === '') costo.value = p.precio_compra.toFixed(2);
          precio = parseFloat(costo.value) || 0;
        }
        const descuento = esVenta ? parseFloat(tr.querySelector('[name=descuento]').value) || 0 : 0;
        const subtotal = redondear(cantidad * precio - descuento);
        const impuesto = redondear(subtotal * p.porcentaje_iva / 100);
        tr.querySelector('.iva').textContent = p.porcentaje_iva + ' %';
        tr.querySelector('.subtotal').textContent = dinero(subtotal);
        tr.querySelector('.total').textContent = dinero(subtotal + impuesto);
        sub += subtotal; iva += impuesto;

        const disponible = (p.stock && p.stock[bodega.value]) || 0;
        if (esVenta) {
          const excede = cantidad > disponible;
          info.textContent = `Disponible en bodega: ${disponible}` + (excede ? ' · supera el stock' : '');
          info.classList.toggle('text-danger', excede);
        } else {
          info.textContent = `Stock actual en bodega: ${disponible}`;
        }
      });
      document.querySelector(cfg.totales.subtotal).textContent = dinero(sub);
      document.querySelector(cfg.totales.iva).textContent = dinero(iva);
      document.querySelector(cfg.totales.total).textContent = dinero(sub + iva);
    }

    cuerpo.addEventListener('input', recalcular);
    cuerpo.addEventListener('change', recalcular);
    bodega.addEventListener('change', recalcular);
    cuerpo.addEventListener('click', (e) => {
      const boton = e.target.closest('.quitar');
      if (!boton) return;
      boton.closest('tr').remove();
      if (!cuerpo.querySelector('tr')) crearFila();
      recalcular();
    });
    document.querySelector(cfg.botonAgregar).addEventListener('click', () => { crearFila(); recalcular(); });

    (cfg.filas && cfg.filas.length ? cfg.filas : [null]).forEach((f) => crearFila(f));
    recalcular();
  };
})();
