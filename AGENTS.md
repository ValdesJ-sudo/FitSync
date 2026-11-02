# FitSync — Agent Instructions

## Product direction

- FitSync is a fitness app for tracking workouts, gym progress, meals, calories, carbohydrates, protein, fat, and micronutrients. The responsive web app is the current priority; Android and iOS are future clients intended to share code with the web experience.
- Separate shipped behavior from roadmap items. Account/profile and weight-goal flows use FastAPI and Supabase; the workout demo still stores sessions in browser `localStorage`, and nutrition is not connected. Check [README.md](README.md) and [docs/alcance-mvp.md](docs/alcance-mvp.md) before assuming a feature exists.
- Treat user fitness and nutrition records as private personal data. Users own their records; gym access is optional and requires explicit user consent.

## Architecture

- `frontend/`: Angular standalone application. Keep UI, domain features, and shared services in the existing `src/app/` structure; follow nearby patterns before adding abstractions or dependencies.
- `backend/`: FastAPI API boundary. `supabase/`: PostgreSQL schema, Supabase Auth, and row-level security. Compose coordinates the frontend and API; Supabase is configured as a separate service through environment settings.
- Route frontend HTTP calls through `frontend/src/app/core/api/api-client.adapter.ts`; keep Supabase HTTP/auth integration behind the backend gateway in `backend/app/db/`. Do not spread provider-specific APIs through feature code.
- The browser uses HttpOnly, SameSite=Lax cookies for its session; never expose or store access/refresh tokens in browser JavaScript. Validate the session with Supabase Auth and forward the user's access token to PostgREST so RLS remains active. Require allowed `Origin` values for state-changing requests.
- Read [docs/arquitectura.md](docs/arquitectura.md) and [docs/modelo-datos.md](docs/modelo-datos.md) before making architectural or schema changes. The implementation is the source of truth when it differs from older documentation; update directly related docs when behavior changes.
- Add database changes as new, ordered migrations under `supabase/migrations/`; do not rewrite an applied migration. Enable and test RLS for every user-data table.
- Store persisted measurements in canonical units (kg and cm) and timestamps in UTC; convert units and format dates at the presentation boundary. Preserve existing unit preferences and locale behavior.

## Security and privacy

- Never put credentials, passwords, tokens, or real environment values in tracked files, source code, container images, logs, or client bundles. Keep local settings in the ignored root `.env`; commit only variable names and safe placeholders in `.env.example`.
- Keep auth access and refresh tokens in HttpOnly cookies scoped to `/api`; use `COOKIE_SECURE=true` in production and configure `APP_ALLOWED_ORIGINS` with the exact web-app origins. Do not persist auth tokens in `localStorage` or `sessionStorage`.
- Do not configure a Supabase service-role key for account/profile requests. Use the project's anon/publishable key on the server with the user's access token so RLS can authorize each query. Never expose backend credentials to browser or mobile clients.
- Authenticate requests and authorize access to each record on the server. Enforce ownership and consent at the database boundary with RLS as well as in API behavior; do not rely on client-side checks.
- Validate and constrain untrusted input at API boundaries, use parameterized database operations, and return errors without leaking credentials, personal records, or internal details. Do not silently bypass authorization or security failures.
- Collect and expose only data needed for a feature. Do not present nutrition or fitness tracking as medical diagnosis or treatment.

## Implementation and validation

- Preserve existing behavior and data when changing workout storage, units, or persistence. Surface storage and API failures to the user rather than reporting success when an operation failed.
- For frontend changes, run checks from `frontend/`:
  - `npm.cmd run build`
  - `npx.cmd ng test --watch=false --include=src/app/core/auth/auth.service.spec.ts --include=src/app/core/units/units.service.spec.ts --include=src/app/core/workout/workout-storage.service.spec.ts`
- For backend changes, run `uv sync` and `uv run pytest` from `backend/`.
- Supabase schema changes go in new ordered migrations. Run `supabase test db` when the Supabase CLI and Docker are available.
- Run the narrowest relevant tests for the change. For schema or RLS work, validate the migration and its access policies with the repository's Supabase test setup.
