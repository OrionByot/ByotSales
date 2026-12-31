# ByotSales

Aplicación libre de análisis de ventas y reportes comerciales, creada por **Orinson Tuanama** ([OrionByot](https://github.com/OrionByot)).

## Aviso de seguridad — versión 2.10.1

Microsoft Defender detectó el instalador v2.10.1 como `Trojan:Win32/Wacatac.B!ml` y el paquete interno como `Trojan:Script/Wacatac.C!ml`. Estamos investigando si se trata de una detección errónea. No ejecutes el instalador ni desactives la protección hasta concluir la revisión.

## ByotSales v2.11.3 — nueva versión

- Etiquetas de contexto en las tarjetas: muestran las dimensiones que realmente filtran los resultados.
- Renovación rápida del acceso a Oechsle tras un rechazo explícito; actualiza solo los campos necesarios y reintenta con autorización del usuario.
- El instalador verifica el paquete y cierra normalmente la copia activa cuando es seguro; al terminar permite abrir ByotSales con su botón.
- Variación de tiendas ordenada de menor a mayor en escritorio y HTML.
- Compresión HTML acelerada y menos redibujos de tarjetas, sin retirar funciones.


- Clic derecho en Tu ingreso para configurar la participación de la marca activa; el porcentaje se muestra en la tarjeta y se conserva localmente.

- Corrección de gráficos del análisis independiente de modelo y prueba de regresión.
- Panel visual y Variación de ventas centralizados, con prioridades de caídas y compensaciones.
- Comparación histórica configurable por año y filtros cruzados con selección múltiple.
- Navegación por teclado: Tab desde el cursor, flechas, Enter, Escape y Ctrl+Tab.
- Catálogo integrado, autocompletado, ficha original y reglas de clasificación.
- Exportación HTML comprimida sin pérdida, con todos los paneles y datos interactivos; consulta de actualizaciones de GitHub.

[Descargar ByotSales 2.11.2 para Windows x64](https://github.com/OrionByot/ByotSales/releases/tag/v2.11.2). Compilación local del commit de la publicación, con dependencias oficiales verificadas, 27 pruebas de regresión, prueba del panel completo e instalación y actualización aisladas aprobadas. Microsoft Defender no detectó amenazas al analizar el paquete el 30/12/2026. La compilación independiente de GitHub Actions está pendiente. Los ejecutables propios aún no están firmados: la instalación es manual; si Windows alerta, no fuerces la ejecución ni desactives la protección. Verifica las sumas SHA-256 de la publicación. No ejecutes el instalador v2.10.1 mientras continúe su revisión.

## Funciones

- Registro independiente de marcas y módulos, con logos personalizados.
- Importación y exportación de catálogos privados en JSON y Excel, con tutorial y plantilla ficticia.
- Configuración centralizada: editar marca, respaldos, tutorial, apariencia y actualizaciones.
- Importación manual de reportes y conexión automática compatible con Oechsle.
- Análisis de ventas, precios, unidades, tiendas y modelos con filtros interactivos.
- Exportación HTML para escritorio y móvil.
- Instalador con verificación de integridad y datos conservados al actualizar.

## Revisión de estabilidad

- Catálogo paginado y ordenable, búsqueda almacenada por revisión de datos.
- Cálculos agrupados de una sola lectura, conservando ventas, devoluciones y unidades.
- Los detalles y CSV respetan la base histórica o personalizada seleccionada.
- Navegación por teclado también en Variación y carga diferida del catálogo.
- Compresión reversible de ambos formatos HTML, verificación de tamaño y conservación de los seis paneles del informe anual.
- Pruebas automáticas con datos ficticios; comprobación del manifiesto exacto antes de compilar.

## Código fuente y compilación

- `Sistema/`: aplicación y recursos neutros.
- `installer/windows-x64/`: fuentes del instalador, iniciador y desinstalador.
- `scripts/`: descarga de dependencias y pruebas aisladas.
- [Instrucciones de compilación de Windows](WINDOWS-BUILD.md).
- [Dependencias de terceros](DEPENDENCIAS.md).

El código fuente se publica bajo [GNU General Public License v3.0 (GPL-3.0-only)](LICENSE). Copyright (c) 2026 Orinson Tuanama (OrionByot). Las dependencias de terceros conservan sus licencias originales. La primera distribución v2.10.0 antecede esta publicación del código; la versión v2.10.1 se construyó y verificó desde el código fuente publicado.

## Privacidad y firma de código

- [Política de privacidad](PRIVACY.md). Los datos, credenciales y logos de empresas no son parte del repositorio.
- [Code signing policy](CODE_SIGNING.md). La firma pública todavía está pendiente de aprobación; consulta las sumas SHA-256 de cada versión.

Si encuentras un error, abre un issue sin adjuntar credenciales, datos comerciales o archivos privados.
