/* TiendaSys - comportamiento común de la aplicación web */
(function () {
  'use strict';

  // --- Anti-CSRF (Erick): lectura del token y envío automático en peticiones mutadoras
  const METODOS_MUTADORES = new Set(['POST', 'PUT', 'PATCH', 'DELETE']);

  function leerCookie(nombre) {
    const prefijo = `${nombre}=`;
    for (const parte of document.cookie.split(';')) {
      const limpio = parte.trim();
      if (limpio.startsWith(prefijo)) {
        return decodeURIComponent(limpio.slice(prefijo.length));
      }
    }
    return '';
  }

  function obtenerTokenCsrf() {
    const meta = document.querySelector('meta[name="csrf-token"]');
    return (meta && meta.getAttribute('content')) || leerCookie('tiendasys_csrf') || '';
  }

  function esMismoOrigen(recurso) {
    try {
      const url = typeof recurso === 'string'
        ? new URL(recurso, window.location.origin)
        : new URL(recurso.url, window.location.origin);
      return url.origin === window.location.origin;
    } catch {
      return false;
    }
  }

  if (typeof window.fetch === 'function') {
    const fetchOriginal = window.fetch.bind(window);
    window.fetch = function (recurso, opciones = {}) {
      const metodo = (opciones.method || (recurso instanceof Request ? recurso.method : 'GET')).toUpperCase();
      if (METODOS_MUTADORES.has(metodo) && esMismoOrigen(recurso)) {
        const token = obtenerTokenCsrf();
        if (token) {
          const cabeceras = new Headers(
            opciones.headers || (recurso instanceof Request ? recurso.headers : undefined)
          );
          if (!cabeceras.has('X-CSRF-Token')) {
            cabeceras.set('X-CSRF-Token', token);
          }
          opciones = { ...opciones, headers: cabeceras };
        }
      }
      return fetchOriginal(recurso, opciones);
    };
  }

  window.TiendaSysCsrf = { header: 'X-CSRF-Token', obtenerToken: obtenerTokenCsrf };

  // Validación HTML5 con estilos de Bootstrap (el servidor repite la validación)
  document.querySelectorAll('form.needs-validation').forEach((form) => {
    form.addEventListener('submit', (evento) => {
      if (!form.checkValidity()) {
        evento.preventDefault();
        evento.stopPropagation();
      }
      form.classList.add('was-validated');
    });
  });

  // Confirmación antes de acciones destructivas: <form data-confirmar="¿Seguro?">
  document.querySelectorAll('form[data-confirmar]').forEach((form) => {
    form.addEventListener('submit', (evento) => {
      if (!window.confirm(form.dataset.confirmar)) evento.preventDefault();
    });
  });

  // Evita doble envío de formularios
  document.querySelectorAll('form[method="post"]').forEach((form) => {
    form.addEventListener('submit', (evento) => {
      if (evento.defaultPrevented) return;
      form.querySelectorAll('button[type="submit"]').forEach((b) => {
        b.disabled = true;
      });
    });
  });
})();
