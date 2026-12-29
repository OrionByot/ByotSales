# ByotSales

Aplicación libre de análisis de ventas y reportes comerciales, desarrollada por [OrionByot](https://github.com/OrionByot).

## Descargas para Windows

Consulta las [versiones publicadas](https://github.com/OrionByot/ByotSales/releases). Windows 10/11 de 64 bits está disponible. Windows 7, ordenadores de 32 bits, Linux y Android requieren compilaciones y validación propias.

**Aviso:** v2.10.0 tiene un error conocido al confirmar el proveedor en la conexión automática de Oechsle. La carga manual permanece disponible. El código fuente de la corrección v2.10.1 está en preparación para su compilación y publicación.

## Funciones

- Registro independiente de marcas y módulos, con logos personalizados.
- Importación y exportación de catálogos privados en JSON y Excel, con tutorial y plantilla ficticia.
- Clic derecho en la marca para editarla, importar o exportar sus fichas.
- Importación manual de reportes y conexión automática compatible con Oechsle.
- Análisis de ventas, precios, unidades, tiendas y modelos con filtros interactivos.
- Exportación HTML para escritorio y móvil.
- Instalador con verificación de integridad y datos conservados al actualizar.

## Código fuente y compilación

- `Sistema/`: aplicación y recursos neutros.
- `installer/windows-x64/`: fuentes del instalador, iniciador y desinstalador.
- `scripts/`: descarga de dependencias y pruebas aisladas.
- [Instrucciones de compilación de Windows](WINDOWS-BUILD.md).
- [Dependencias de terceros](DEPENDENCIAS.md).

El código fuente se publica bajo [GNU General Public License v3.0 (GPL-3.0-only)](LICENSE). Copyright (c) 2026 OrionByot. Las dependencias de terceros conservan sus licencias originales. La primera distribución v2.10.0 antecede esta publicación del código; el flujo de construcción corresponde a v2.10.1.

## Privacidad y firma de código

- [Política de privacidad](PRIVACY.md). Los datos, credenciales y logos de empresas no son parte del repositorio.
- [Code signing policy](CODE_SIGNING.md). La firma pública todavía está pendiente de aprobación; consulta las sumas SHA-256 de cada versión.

Si encuentras un error, abre un issue sin adjuntar credenciales, datos comerciales o archivos privados.