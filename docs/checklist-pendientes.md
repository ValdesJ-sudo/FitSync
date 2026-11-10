# Checklist de pendientes de FitSync

Revisión actualizada al 10 de noviembre de 2026. El archivo `.env` local está ignorado por Git; no se muestran ni verifican credenciales contra Supabase.

## Configuración y puesta en marcha

- [ ] Crear `.env.example` en la raíz con valores de ejemplo seguros para `API_PORT`, `WEB_PORT`, `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `APP_ALLOWED_ORIGINS`, `COOKIE_SECURE` y `REFRESH_COOKIE_MAX_AGE_SECONDS`. El README indica copiar ese archivo, pero actualmente no existe; `backend/.env.example` está vacío.
- [ ] Probar la configuración local contra el proyecto Supabase previsto: conectividad, clave anon/publishable, autenticación y operaciones de perfil. La comprobación de formato del `.env` no garantiza que las credenciales funcionen.
- [ ] Antes de producción, configurar `COOKIE_SECURE=true`, los orígenes HTTPS exactos, las URL de sitio/redirección de Supabase Auth y un proveedor SMTP; comprobar registro, confirmación de correo y recuperación de contraseña en ese entorno.
- [ ] Aplicar las migraciones al proyecto destino y verificar su estado. No volver a aplicar a ciegas una migración inicial sobre un proyecto que ya tenga esquema.

## MVP: cuenta, datos y entrenamientos

- [ ] Ejecutar una validación de extremo a extremo con Supabase real para registro/inicio/cierre de sesión, perfil, unidades, objetivo y registros de peso.
- [ ] Validar aislamiento entre dos usuarios para perfil, peso, entrenamientos y nutrición; ejecutar las pruebas SQL/RLS con Supabase CLI y Docker.
- [ ] Completar y validar el ciclo de sincronización de entrenamientos en escenarios reales: sesión activa/finalizada, errores de red, reintentos, datos locales y resolución de conflictos.
- [x] Implementar persistencia remota de rutinas con operaciones de listar, crear, editar, archivar y eliminar; integrar el catálogo de ejercicios visible por cuenta.
- [x] Añadir pruebas pgTAP con dos usuarios para el aislamiento de rutinas y la asociación de ejercicios visibles; falta ejecutarlas localmente.
- [x] Iniciar sesiones desde rutinas precargando ejercicios y objetivos, y conservar las referencias de rutina/ejercicios al sincronizar.
- [ ] Validar con Supabase real las rutinas y el enlace persistido con las sesiones.

## MVP: nutrición

- [ ] Si se incorpora un catálogo externo, elegir la fuente y validar licencia, idioma, cobertura y política de actualización. La primera etapa usa alimentos manuales.
- [x] Definir alimentos manuales con nombre único por cuenta y valores nutricionales por 100 g.
- [x] Implementar comidas, alimentos y cantidades normalizadas en g con migración y políticas RLS por usuario.
- [x] Implementar registro de comidas con varios alimentos y cálculo de calorías, proteína, carbohidratos y grasas.
- [x] Convertir cantidades de g a oz en la interfaz sin cambiar la cantidad canónica almacenada.

## Pruebas y documentación

- [ ] Recorrer los criterios de aceptación del MVP con pruebas integradas de frontend, API y base de datos, además de las pruebas unitarias existentes.
- [x] Actualizar arquitectura y modelo de datos para describir nutrición manual y el inicio de sesiones desde rutinas.
- [ ] Mantener las instrucciones de configuración del README alineadas con el `.env.example` que se agregue.

## Ya comprobado en esta revisión

- [x] `.env` está excluido de Git.
- [x] Las siete variables de entorno esperadas en la configuración local están presentes y no vacías; puertos, URL y opciones booleanas/número superan validaciones de formato básico.
- [x] El alta local está configurada para requerir confirmación por correo y la interfaz muestra el aviso de verificación; el envío efectivo en un proyecto Supabase sigue pendiente de validar.
- [x] Existen migraciones de cuenta, rutinas y nutrición, además de pruebas SQL/RLS para sus políticas.
- [x] El MVP excluye las aplicaciones móviles y los micronutrientes; no se incluyen como pendientes de esta entrega.
