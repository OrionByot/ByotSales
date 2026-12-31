# Actualizador de ByotSales

El menú **Buscar actualizaciones…** y la consulta al inicio usan HTTPS al endpoint oficial
`https://api.github.com/repos/OrionByot/ByotSales/releases/latest`.
La consulta no incluye credenciales, datos de ventas, fichas, logos ni archivos del usuario.
La interfaz no se bloquea si no hay internet. Solo se considera una versión estable,
no borrador ni preliminar, superior a la versión actual. La versión 2.10.1 está excluida
explícitamente aunque sus etiquetas de publicación cambien.

## Estado actual
La version 2.11.3 es solo de consulta. No descarga, ejecuta ni propone instalar el instalador
2.10.1 ni ningún otro instalador mientras no exista una versión estable con identidad de
editor verificada independientemente. No se deshabilita Microsoft Defender.

## Habilitación posterior
- Debe identificarse el certificado Authenticode del editor mediante un proceso externo de verificación.
  Su SHA-256 se fija en el código revisado; no se obtiene de los propios archivos de una publicación.
- Publicar una versión estable superior a 2.10.1 para Windows x64.
- El manifiesto de artefactos de la publicación debe declarar `status: "signed"`, la versión,
  el identificador completo de commit, y el tamaño y SHA-256 del instalador **Offline** ya firmado.
- El instalador debe tener firma Authenticode válida y su certificado debe coincidir con el pin.
  Un estado "Valid" sin coincidencia de certificado no basta. Los metadatos PE firmados también deben indicar ProductName ByotSales y FileVersion igual a la versión de publicación, con cuarto componente cero. El manifiesto no constituye una firma criptográfica independiente; la identidad se verifica en el ejecutable.
- La actualización solo está habilitada en una instalación reconocida, no en una copia de desarrollo.
- El usuario confirma antes de descargar y nuevamente antes de cerrar la app y abrir el instalador.
  La aplicación debe estar inactiva; una consulta de reportes en curso impide la ejecución.
- No se ejecutan instaladores desatendidos. No se modifica el archivo de datos desde el actualizador.

Pruebas sin red ni ejecutables reales: `python -B -m unittest -v test_actualizaciones` desde Sistema.
