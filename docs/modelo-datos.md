# Modelo de datos de FitSync

## Identidad y perfil

Supabase Auth es la fuente de identidad. La migración inicial crea un registro `public.profiles` por usuario mediante un trigger sobre `auth.users`.

El perfil incluye:

- `id`: mismo UUID que el usuario autenticado.
- `display_name`: nombre para la interfaz.
- `unit_system`: `metric` o `imperial`.
- `goal_weight_kg`: objetivo opcional, siempre almacenado en kg.
- `gym_name`: nombre opcional de texto libre; no crea una membresía ni concede acceso al gimnasio.

El navegador usa la API; las políticas de perfil permiten que cada usuario lea y modifique solo su propio registro.

## Peso corporal

`public.weight_entries` conserva el historial sin recopilar altura, perímetros ni porcentaje de grasa:

| Campo | Tipo | Significado |
|---|---|---|
| `id` | `uuid` | Identificador del registro |
| `user_id` | `uuid` | Propietario, referencia a `profiles.id` |
| `recorded_on` | `date` | Día de calendario elegido por el usuario |
| `weight_kg` | `numeric(6,2)` | Peso normalizado en kg |
| `created_at` | `timestamptz` | Momento de creación en UTC |

RLS solo permite seleccionar e insertar filas cuyo `user_id` coincide con `auth.uid()`. No existe una política para gimnasios/staff en esta tabla.

La migración `20261101000000_profile_weight_phase1.sql` agrega `goal_weight_kg`, `gym_name`, la tabla e índice de peso y sus políticas. No modificar una migración ya aplicada; crear una posterior para cambios futuros.

## Unidades y presentación

- Persistir masa corporal y cargas en kg.
- La interfaz convierte kg/lb según `profiles.unit_system`; los alimentos usarán g/oz cuando se implemente nutrición.
- Persistir fechas de eventos como `timestamptz` UTC; `recorded_on` es una fecha elegida por el usuario y no debe desplazarse por zona horaria.
- Cambiar la preferencia de unidades no debe reescribir valores canónicos.

## Rutinas y entrenamientos

`routines` y `routine_exercises` almacenan rutinas de cada usuario y los ejercicios ordenados, con objetivos opcionales de series, repeticiones, carga en kg, descanso y notas. La API ofrece operaciones autenticadas de lectura y escritura; el guardado de una rutina y el reemplazo de sus ejercicios se ejecutan atómicamente mediante `public.save_routine`. RLS limita la escritura al propietario y permite referenciar solo ejercicios visibles para esa cuenta. La lectura adicional por personal de gimnasio sigue condicionada por las políticas de consentimiento existentes.

Al iniciar desde una rutina, `workout_sessions.routine_id` conserva la relación y los ejercicios precargados conservan su `exercise_id`; las series iniciales usan los objetivos de la rutina. Las políticas RLS exigen que la rutina y los ejercicios referenciados sean visibles para el usuario.

`workout_sessions` y `workout_sets` almacenan sesiones realizadas; el navegador conserva además una copia local para respaldo y sincronización.

## Nutrición

`user_foods` almacena el catálogo personal por cuenta: nombre único por usuario y calorías, proteína, carbohidratos y grasas por 100 g. No se consulta un proveedor externo en esta etapa.

`meals` almacena el nombre y la fecha UTC de cada comida; `meal_items` relaciona los alimentos con la cantidad consumida en gramos. `public.save_meal` guarda la comida y sus elementos de forma atómica. La API calcula calorías y macros multiplicando los valores por 100 g por la cantidad/100; los valores calculados se devuelven en la respuesta y no se duplican en tablas. RLS limita alimentos, comidas y elementos a la cuenta propietaria e impide usar alimentos de otra cuenta.

La interfaz convierte entre g y oz según la preferencia del usuario; la base de datos conserva g. No agregar medidas corporales adicionales al MVP.

## Acceso desde el backend

FastAPI mantiene los tokens de Supabase en cookies `HttpOnly`, valida/refresca la sesión con Supabase Auth y reenvía el access token al endpoint PostgREST. Así las políticas RLS limitan cada consulta al usuario autenticado sin exponer tokens a JavaScript. Las operaciones que cambian datos requieren un `Origin` incluido en `APP_ALLOWED_ORIGINS`. La clave anon/publishable solo se configura en el servidor; no usar la clave `service_role` ni confiar únicamente en filtros de usuario enviados por el cliente.