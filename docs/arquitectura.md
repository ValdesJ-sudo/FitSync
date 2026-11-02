```mermaid
flowchart TD
    U[Usuario] --> FE[Frontend Angular]
    FE --> ROUTE{Ruta}
    ROUTE -->|/| LAND[Portada pública]
    LAND -->|Probar la demo| APP[/app]
    ROUTE -->|/app| APP
    ROUTE -->|/login| LOGIN[Login no conectado]
    ROUTE -->|Ruta desconocida| LAND

    APP --> DASH[Dashboard]
    DASH --> ACTION{Acción}
    ACTION -->|Iniciar| ACTIVE[Entrenamiento activo]
    ACTIVE --> EX[Agregar ejercicios]
    EX --> SETS[Registrar series, repeticiones y peso]
    SETS --> VALID{¿Datos válidos y al menos un ejercicio?}
    VALID -->|No| SETS
    VALID -->|Sí| FIN[Finalizar entrenamiento]
    ACTIVE -->|Descartar| DISC[Descartar entrenamiento]
    FIN --> HISTORY[Consultar historial]
    HISTORY --> DASH

    ACTIVE --> LOCAL[(localStorage del navegador)]
    FIN --> LOCAL
    HISTORY --> LOCAL
    LOCAL -->|Al abrir la demo| DASH

    subgraph FUTURE["Etapa futura: integración aún no conectada"]
        API[Backend FastAPI]
        DB[(Supabase: PostgreSQL, Auth y RLS)]
        API <--> DB
    end
    FE -. "sin sincronización actual" .-> API
```

La demo actual permite registrar y consultar entrenamientos en el mismo navegador. El estado activo y el historial se guardan en `localStorage`; no hay sincronización entre dispositivos. El login todavía no está conectado. El backend y Supabase forman parte de la arquitectura prevista, pero el frontend aún no los consume.

## Componentes

- `frontend/`: Angular para la experiencia de usuario.
- `backend/`: FastAPI para la API de la aplicación.
- `supabase/`: PostgreSQL, autenticación y políticas RLS.

El esquema inicial de Supabase se encuentra en `supabase/migrations/`. El frontend actual no requiere credenciales ni configura acceso remoto.
