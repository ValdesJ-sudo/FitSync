# FitSync — Agent Instructions

## Product direction

- FitSync is a fitness app for tracking workouts, gym progress, meals, calories, carbohydrates, protein, fat, and micronutrients. The responsive web app is the current priority; Android and iOS are future clients intended to share code with the web experience.
- Separate shipped behavior from roadmap items. The current frontend is an Angular workout demo that stores sessions in browser `localStorage`; authentication, backend synchronization, and nutrition tracking are not yet connected. Check [README.md](README.md) before assuming a feature exists.
- Treat user fitness and nutrition records as private personal data. Users own their records; gym access is optional and requires explicit user consent.

## Architecture

- `frontend/`: Angular standalone application. Keep UI, domain features, and shared services in the existing `src/app/` structure; follow nearby patterns before adding abstractions or dependencies.
- `backend/`: intended FastAPI API boundary. `supabase/`: PostgreSQL schema, Supabase Auth, and row-level security. Keep the frontend, API, and database independently configurable and deployable.
- Docker Compose is a deployment requirement for coordinating the separate services. Keep credentials and service endpoints configurable so the same app can target local, self-hosted, or managed infrastructure. The backend and Compose configuration are currently incomplete; verify what is implemented before relying on backend commands or claiming a deployment works.
- Read [docs/arquitectura.md](docs/arquitectura.md) and [docs/modelo-datos.md](docs/modelo-datos.md) before making architectural or schema changes. The implementation is the source of truth when it differs from older documentation; update directly related docs when behavior changes.
- Add database changes as new, ordered migrations under `supabase/migrations/`; do not rewrite an applied migration. Enable and test RLS for every user-data table.
- Store persisted measurements in canonical units (kg and cm) and timestamps in UTC; convert units and format dates at the presentation boundary. Preserve existing unit preferences and locale behavior.

## Security and privacy

- Never put API keys, passwords, tokens, or real environment values in tracked files, source code, container images, logs, or client bundles. Keep local secrets in an ignored `.env` file; commit only variable names and safe placeholders in `.env.example`.
- The Supabase service-role key is backend-only and must never be exposed to the browser or mobile clients. Use least-privilege credentials and keep secrets out of Docker build arguments and image layers.
- Authenticate requests and authorize access to each record on the server. Enforce ownership and consent at the database boundary with RLS as well as in API behavior; do not rely on client-side checks.
- Validate and constrain untrusted input at API boundaries, use parameterized database operations, and return errors without leaking credentials, personal records, or internal details. Do not silently bypass authorization or security failures.
- Collect and expose only data needed for a feature. Do not present nutrition or fitness tracking as medical diagnosis or treatment.

## Implementation and validation

- Preserve existing behavior and data when changing workout storage, units, or persistence. Surface storage and API failures to the user rather than reporting success when an operation failed.
- For frontend changes, run checks from `frontend/`:
  - `npm.cmd run build`
  - `npx.cmd ng test --watch=false --include=src/app/core/workout/workout-storage.service.spec.ts`
- The repository does not yet define a usable backend dependency manifest or backend test command. Do not invent one as a validation shortcut; establish and document the backend's commands when implementing that setup.
- Run the narrowest relevant tests for the change. For schema or RLS work, validate the migration and its access policies with the repository's Supabase test setup.
