# Checklist de pendientes de FitSync

Revisión del estado del repositorio al 5 de noviembre de 2026. El archivo `.env` local está ignorado por Git; esta revisión comprobó nombres, presencia y formato básico de variables, sin mostrar ni verificar credenciales contra Supabase.

## Configuración y puesta en marcha

- [ ] Crear `.env.example` en la raíz con valores de ejemplo seguros para `API_PORT`, `WEB_PORT`, `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `APP_ALLOWED_ORIGINS`, `COOKIE_SECURE` y `REFRESH_COOKIE_MAX_AGE_SECONDS`. El README indica copiar ese archivo, pero actualmente no existe; `backend/.env.example` está vacío.
- [ ] Probar la configuración local contra el proyecto Supabase previsto: conectividad, clave anon/publishable, autenticación y operaciones de perfil. La comprobación de formato del `.env` no garantiza que las credenciales funcionen.
- [ ] Antes de producción, configurar `COOKIE_SECURE=true`, los orígenes HTTPS exactos y las URL de sitio/redirección de Supabase Auth; comprobar registro, confirmación de correo y recuperación de contraseña en ese entorno.
- [ ] Aplicar las migraciones al proyecto destino y verificar su estado. No volver a aplicar a ciegas una migración inicial sobre un proyecto que ya tenga esquema.

## MVP: cuenta, datos y entrenamientos

- [ ] Ejecutar una validación de extremo a extremo con Supabase real para registro/inicio/cierre de sesión, perfil, unidades, objetivo y registros de peso.
- [ ] Validar aislamiento entre dos usuarios para perfil, peso y entrenamientos; ejecutar también las pruebas SQL/RLS existentes con Supabase CLI y Docker.
- [ ] Completar y validar el ciclo de sincronización de entrenamientos en escenarios reales: sesión activa/finalizada, errores de red, reintentos, datos locales y resolución de conflictos.
- [x] Implementar persistencia remota de rutinas con operaciones de listar, crear, editar, archivar y eliminar; integrar el catálogo de ejercicios visible por cuenta.
- [x] Verificar con pgTAP y dos usuarios que cada cuenta solo pueda leer y modificar sus rutinas, y que no pueda asociar ejercicios privados ajenos.
- [ ] Validar el flujo de rutinas con un proyecto Supabase real y probar su enlace al iniciar sesiones desde rutinas.

## MVP: nutrición

- [ ] Elegir la fuente del catálogo de alimentos y validar licencia, idioma, cobertura y política de actualización.
- [ ] Definir campos mínimos y reglas para alimentos manuales, incluyendo cómo evitar duplicados del catálogo.
- [ ] Diseñar e implementar comidas, alimentos y cantidades normalizadas; agregar migraciones nuevas y políticas RLS por usuario.
- [ ] Implementar registro de alimentos manuales y de catálogo, y los cálculos/consultas de calorías, proteína, carbohidratos y grasas.
- [ ] Probar conversiones g/kg y oz/lb en la interfaz sin alterar cantidades canónicas almacenadas.

## Pruebas y documentación

- [ ] Recorrer los criterios de aceptación del MVP con pruebas integradas de frontend, API y base de datos, además de las pruebas unitarias existentes.
- [ ] Actualizar `docs/arquitectura.md` y `docs/modelo-datos.md`: aún describen los entrenamientos como solo locales/no sincronizados, en contradicción con el README y la implementación documentada de sincronización de sesiones.
- [ ] Mantener las instrucciones de configuración del README alineadas con el `.env.example` que se agregue.

## Ya comprobado en esta revisión

- [x] `.env` está excluido de Git.
- [x] Las siete variables de entorno esperadas en la configuración local están presentes y no vacías; puertos, URL y opciones booleanas/número superan validaciones de formato básico.
- [x] Existen migraciones iniciales y de perfil/peso, y una suite SQL de RLS en el repositorio.
- [x] El MVP excluye las aplicaciones móviles y los micronutrientes; no se incluyen como pendientes de esta entrega.
