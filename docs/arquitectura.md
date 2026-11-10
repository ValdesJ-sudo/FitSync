```mermaid
flowchart TD
    U[Usuario] --> FE[Angular web]
    FE --> ROUTE{Ruta}
    ROUTE -->|/| LAND[Portada]
    ROUTE -->|/login y /register| AUTHUI[Formularios de cuenta]
    ROUTE -->|/profile| PROFILE[Perfil y registros de peso]
    ROUTE -->|/app y /routines| WORKOUT[Entrenamientos y rutinas]
    ROUTE -->|/nutrition| NUTRITION[Alimentos y comidas]

    AUTHUI -->|/api/v1/auth/*| API[FastAPI]
    PROFILE -->|/api/v1/account/* + HttpOnly cookie| API
    NUTRITION -->|/api/v1/account/foods y /meals| API
    API -->|Anon key de servidor + token de usuario| AUTH[Supabase Auth]
    API -->|JWT del usuario; PostgREST| DB[(Supabase PostgreSQL)]
    DB --> RLS[Políticas RLS: dueño del registro]

    WORKOUT --> LOCAL[(localStorage de sesiones)]
    WORKOUT -->|/api/v1/account/workouts y /routines| API
    COMPOSE[Docker Compose] --> FE
    COMPOSE --> API
    API -. "URL configurada por entorno" .-> DB
```

## Componentes y límites

- `frontend/`: Angular standalone. `ApiClientAdapter` concentra las solicitudes HTTP del cliente; las funciones no acceden directamente a proveedores ni a credenciales de Supabase. El navegador no lee ni persiste tokens de sesión.
- `backend/`: FastAPI ofrece autenticación, perfil, registros de peso, entrenamientos y rutinas. `SupabaseGateway` concentra llamadas HTTP externas. FastAPI establece cookies `HttpOnly`, valida/refresca la sesión consultando Supabase Auth y exige `Origin` permitido para operaciones que cambian estado; pasa el JWT del usuario a PostgREST.
- `supabase/`: PostgreSQL, Auth, migraciones y RLS. La clave anon/publishable se mantiene en el entorno del servidor. No se usa `service_role` para datos del usuario; el JWT mantiene RLS activo.
- `compose.yaml`: orquesta frontend y API. Supabase/PostgreSQL se configura como servicio independiente; no se incluye una base PostgreSQL aislada del Auth de Supabase.

`/app` conserva `localStorage` como respaldo, carga el historial de la cuenta y sincroniza sesiones activas y finalizadas mediante la API autenticada. Las sesiones iniciadas desde `/routines` conservan la referencia de rutina y los ejercicios del catálogo. El historial distingue datos de cuenta y del dispositivo; los conflictos se resuelven con una elección explícita. `/nutrition` crea alimentos personales y registra comidas en Supabase; las cantidades de comida se guardan en gramos. La integración con un catálogo externo y las aplicaciones móviles siguen siendo etapas posteriores. El contrato funcional está en [docs/alcance-mvp.md](alcance-mvp.md), y las tablas en [docs/modelo-datos.md](modelo-datos.md).
