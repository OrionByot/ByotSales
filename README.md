# ByotSales

Aplicación libre de análisis de ventas y reportes comerciales, creada por **Orinson Tuanama** ([OrionByot](https://github.com/OrionByot)).

## Aviso de seguridad — instalación en revisión

Microsoft Defender detectó el instalador v2.10.1 como `Trojan:Win32/Wacatac.B!ml` y el paquete interno como `Trojan:Script/Wacatac.C!ml`. Estamos investigando si se trata de una detección errónea. No ejecutes el instalador ni desactives la protección hasta concluir la revisión.

## Descargas para Windows (en revisión)

**[Descargar el instalador ligero de Windows (v2.10.1)](https://github.com/OrionByot/ByotSales/releases/download/v2.10.1/ByotSales-Setup-x64.exe)** — **no ejecutar hasta que concluya la revisión**.

[Instalador sin conexión](https://github.com/OrionByot/ByotSales/releases/download/v2.10.1/ByotSales-Setup-x64-Offline.exe) · [Todas las versiones](https://github.com/OrionByot/ByotSales/releases) · [Compilación verificada](https://github.com/OrionByot/ByotSales/actions/runs/52575542484).

Windows 10/11 de 64 bits está disponible. Windows 7, ordenadores de 32 bits, Linux y Android requieren compilaciones y validación propias. La versión 2.10.1 corrige el error de validación del proveedor Oechsle de v2.10.0.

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

El código fuente se publica bajo [GNU General Public License v3.0 (GPL-3.0-only)](LICENSE). Copyright (c) 2026 Orinson Tuanama (OrionByot). Las dependencias de terceros conservan sus licencias originales. La primera distribución v2.10.0 antecede esta publicación del código; la versión v2.10.1 se construyó y verificó desde el código fuente publicado.

## Privacidad y firma de código

- [Política de privacidad](PRIVACY.md). Los datos, credenciales y logos de empresas no son parte del repositorio.
- [Code signing policy](CODE_SIGNING.md). La firma pública todavía está pendiente de aprobación; consulta las sumas SHA-256 de cada versión.

Si encuentras un error, abre un issue sin adjuntar credenciales, datos comerciales o archivos privados.