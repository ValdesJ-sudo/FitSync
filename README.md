# FitSync

FitSync es una aplicación web para registrar entrenamientos, seguir el progreso personal y llevar un registro básico de nutrición. El MVP incluye cuenta, perfil, objetivo de peso, rutinas y entrenamientos sincronizados; nutrición permite crear alimentos personales y registrar comidas con sus macros. La integración con un catálogo externo queda para una etapa posterior. El alcance completo está en [docs/alcance-mvp.md](docs/alcance-mvp.md).

## Estado actual

- La portada y la experiencia de entrenamientos usan Angular standalone. `/app` conserva `localStorage` como respaldo, carga el historial de la cuenta y sincroniza sesiones activas y finalizadas cuando hay una sesión autenticada.
- La primera etapa de cuenta está implementada: registro e inicio de sesión, perfil, unidades métricas/imperiales, objetivo y registros de peso, y gimnasio opcional como dato privado del perfil.
- El navegador llama a FastAPI mediante `/api/v1` y usa cookies de sesión `HttpOnly`; FastAPI valida la sesión con Supabase Auth y reenvía el token del usuario a PostgREST para que se apliquen las políticas RLS.
- El historial distingue sesiones de la cuenta y del dispositivo, informa del estado de sincronización y permite resolver conflictos conservando explícitamente la versión de la cuenta o la local. La persistencia local sigue como respaldo para usuarios sin sesión o con conexión temporal. Las rutinas se pueden crear, editar, archivar y eliminar en la cuenta, y sirven para iniciar sesiones precargadas. Nutrición permite guardar alimentos manuales con valores por 100 g, registrar comidas y consultar calorías, proteína, carbohidratos y grasas.

Consulta el [checklist de pendientes del MVP](docs/checklist-pendientes.md) para ver las tareas de configuración, validación e implementación que faltan.

## Requisitos

- Node.js 24.15+ y npm para el frontend.
- Python 3.12+ y [uv](https://docs.astral.sh/uv/) para el backend.
- Una instancia de Supabase (gestionada o local) con Auth habilitado.
- Docker Compose para levantar frontend y API juntos. Supabase/PostgreSQL se ejecuta por separado.

## Configuración de Supabase

1. Copia `.env.example` a `.env` desde la raíz. Para Supabase local, inicia el stack y copia solo `ANON_KEY` de `npx supabase status -o env`; nunca uses `SERVICE_ROLE_KEY`. El archivo `.env` está ignorado por Git.
2. Usa la clave anon/publishable del proyecto. No configures `service_role` en la aplicación: no es necesaria para este flujo.
3. En desarrollo local conserva `COOKIE_SECURE=false` y `APP_ALLOWED_ORIGINS` con el origen exacto del frontend. En producción configura `COOKIE_SECURE=true` y reemplaza la lista de orígenes permitidos por el origen HTTPS de tu web.
4. Aplica las migraciones de `supabase/migrations/`. En un proyecto local con Supabase CLI y Docker:

   ```powershell
   supabase start
   supabase db reset
   supabase status
   ```

   Para ejecutar FastAPI directamente en el equipo, conserva `SUPABASE_URL=http://127.0.0.1:54321`. Para Docker Compose, configura además `SUPABASE_COMPOSE_URL=http://host.docker.internal:54321`; Compose usa esa dirección para que el contenedor alcance el Supabase local del equipo. Si usas Supabase Cloud, deja `SUPABASE_COMPOSE_URL` vacío o igual a la URL del proyecto. En un proyecto remoto nuevo, vincula el proyecto con `supabase link` y aplica las migraciones con `supabase db push`. Si el proyecto ya contiene el esquema inicial, reconcilia primero su historial de migraciones; no vuelvas a ejecutar a ciegas la migración inicial.
5. En Supabase Auth, habilita el registro y la confirmación por correo. La configuración local incluida también activa la confirmación: Supabase envía el mensaje al registrar y puedes revisarlo en Inbucket, en `http://localhost:54324`. En un proyecto hospedado configura el sitio/URL de redirección y un proveedor de correo adecuado.

La migración `20261101000000_profile_weight_phase1.sql` añade el objetivo, el nombre opcional del gimnasio y los registros de peso con acceso propio por RLS. El gimnasio no recibe acceso a estos datos.

## Desarrollo local

Desde la raíz, crea y configura `.env` siguiendo la sección anterior. En terminales separadas:

```powershell
Set-Location backend
uv sync
uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

```powershell
Set-Location frontend
npm.cmd install
npm.cmd start
```

Abre `http://localhost:4200`. El servidor de desarrollo de Angular reenvía `/api` a FastAPI en el puerto 8000.

## Docker Compose

Con Docker iniciado y `.env` configurado desde la raíz:

```powershell
docker compose up --build
```

La web queda en `http://localhost:4200`; FastAPI se expone en `http://localhost:8000`. Compose levanta la web y la API. Supabase/PostgreSQL es un servicio independiente configurado por URL, para permitir desplegar cada componente por separado.

## Pruebas

```powershell
Set-Location frontend
npx.cmd ng test --watch=false --include=src/app/core/auth/auth.service.spec.ts --include=src/app/core/units/units.service.spec.ts --include=src/app/core/workout/workout-storage.service.spec.ts
```

```powershell
Set-Location backend
uv run pytest
```

Con Supabase CLI y Docker también se pueden ejecutar las pruebas SQL/RLS con `supabase test db`.

## Arquitectura

Consulta [docs/arquitectura.md](docs/arquitectura.md) y [docs/modelo-datos.md](docs/modelo-datos.md). Las claves y los secretos se cargan desde `.env`; el navegador nunca recibe credenciales de Supabase.
