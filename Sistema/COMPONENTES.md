# Componentes incluidos

El paquete portátil incluye CPython 3.12 (con Tcl/Tk), Node.js 24.22.1 y Playwright Core 1.62.1 para Windows de 64 bits.

Sus licencias se conservan en runtime/python/LICENSE.txt, los archivos de licencia de runtime/python/tcl, runtime/node/LICENSE.txt y runtime/node/node_modules/playwright-core/LICENSE y NOTICE.

El navegador instalado en Windows se utiliza en segundo plano. Su instalador no está incluido en este paquete.

## ByotSales: navegación por marca y módulos

`navegacion.py` define el árbol de capacidades por marca, con módulos activos persistentes en `marcas.json` y sin duplicar bases de datos; registros antiguos reciben los valores predeterminados en memoria. La raíz ByotSales contiene marcas independientes, cada una con Ventas y Catálogo. Las rutas del módulo Ventas utilizan las vistas y los filtros existentes; el módulo Catálogo usa exactamente la conexión SQLite de la marca seleccionada. La descarga automática y la variación anual solo se muestran cuando están soportadas por la fuente de ventas. Inventario figura como próximo módulo, sin una vista ni resultados ficticios.

Para ampliar el árbol, implementar primero la vista real de un módulo en el propietario y su esquema de datos, registrar sus rutas `PageSpec` y añadir su `ModuleSpec` compatible. No activar capacidades todavía inexistentes. Mantener las fichas de productos como datos comunes de la marca, separados de otras marcas.

El entorno de desarrollo opcional se inicia con `BYOTSALES_PILOT=1` y `RTMODA_DATA_ROOT` fuera de la instalación de producción. Usa un nombre de ventana y mutex separados. La navegación de configuración permite integrar el servicio de actualización mediante `actualizaciones.install(owner, menu)`.
