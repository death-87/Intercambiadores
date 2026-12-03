# Acceso de JNDigital con Google

El portal usa la identidad de Streamlit. Solo el correo verificado de la cuenta propietaria puede abrir los editores y guardar. Los visitantes pueden consultar el catálogo de Piping, los equipos de Intercambiadores y los registros de RTEM. Los informes y antecedentes guardados quedan ligados a la cuenta autorizada.

## Copia previa al despliegue

Exporta los libros usados por Intercambiadores, Informes y RTEM. Conserva los archivos de evidencia de Drive y una copia de los objetos de Piping en R2. Guarda las copias fuera del repositorio y verifica que puedan abrirse. Registra también qué versión de JNDigital y Apps Script está activa.

## Configuración del servicio

1. Conserva los IDs de las hojas, las credenciales de Informes y la configuración de R2. RTEM lee su fuente actual y admite los mismos valores de `RTEM_SHEET_ID`, `RTEM_HOJA` y `RTEM_DRIVE_URL` del despliegue anterior.
2. En los secretos del portal, reutiliza el bloque `[auth]` de Piping. Verifica en Google Cloud que la URL autorizada sea `https://jndigital.cl/oauth2callback`. Configura `[jndigital].owner_email` con tu cuenta de Google o reutiliza `[piping_r2].owner_email`. Los dos correos deben coincidir si se configuran ambos.
3. Configura el mismo valor aleatorio de `JNDIGITAL_DESIGN_WRITE_TOKEN` en las variables privadas del servidor y en las propiedades del proyecto de Apps Script. Actualiza la implementación existente de Apps Script con `apps_script/guardar_diseno.gs` para que las solicitudes directas sin autorización sean rechazadas. Coordina el cambio con el despliegue del portal y revisa si otros clientes dependen de esa implementación.
4. Prueba el sitio en una ventana privada. Comprueba que las páginas consultables abran, que el editor directo pida la cuenta autorizada y que ninguna vista de invitado permita guardar. Entra con la cuenta propietaria desde la portada, revisa los cuatro módulos y verifica escrituras sobre registros de prueba. Comprueba que los permisos de edición de Sheets y Drive también estén restringidos a sus usuarios autorizados.

RTEM conserva la integración y los datos de la versión activa. El cambio de acceso no ejecuta una migración.
