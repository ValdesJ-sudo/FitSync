# Alcance del MVP de FitSync

## Implementación iniciada

La base de cuenta/perfil está implementada: registro e inicio de sesión, preferencias de unidades, objetivo y registros de peso, y campo de gimnasio privado. El entrenamiento de `/app` carga el historial de la cuenta y sincroniza sesiones activas y finalizadas cuando hay sesión; conserva un respaldo local y permite resolver conflictos. Las rutinas tienen persistencia remota por cuenta y operaciones de listar, crear, editar, archivar y eliminar; se puede iniciar una sesión desde una rutina con sus ejercicios y objetivos precargados. Nutrición permite crear alimentos personales con datos por 100 g, registrar comidas y consultar sus calorías y macros. Estos flujos aún deben validarse contra un proyecto Supabase real. La integración con un catálogo externo no está incluida en esta etapa.

## Objetivo

Permitir que una persona gestione sus entrenamientos y alimentación, consulte su progreso y trabaje hacia un objetivo de peso. La primera entrega prioriza la experiencia web; las aplicaciones móviles quedan para una fase futura.

## Usuario y primer flujo

- Usuario inicial: persona que entrena por su cuenta.
- Primer flujo verificable: crear un perfil, registrar y finalizar un entrenamiento, y encontrarlo luego en el historial.
- Cada usuario es propietario de sus datos.

## Incluido

### Cuenta y perfil

- Registro e inicio de sesión.
- Preferencia de unidades.
- Selección opcional del gimnasio al que asiste, sin panel para gimnasios ni acceso del gimnasio a los datos del usuario.
- Objetivo de peso y registro del peso corporal para consultar el avance hacia ese objetivo.
- No recopilar otras medidas corporales en el MVP.

### Entrenamientos

- Crear y organizar rutinas con ejercicios.
- Registrar una sesión con ejercicios, series, repeticiones y peso; permitir finalizarla y consultarla en el historial.
- Conservar la experiencia actual de registro e historial durante la transición desde el almacenamiento local a cuentas y persistencia remota.

### Nutrición

- Crear alimentos personales con calorías, proteína, carbohidratos y grasas por 100 g.
- Registrar comidas con uno o más alimentos y su cantidad/peso.
- Mostrar calorías, proteína, carbohidratos y grasas.
- Seleccionar alimentos del catálogo personal o introducirlos manualmente con sus valores nutricionales.
- Convertir cantidades entre g y oz en la interfaz, guardándolas en g.
- Dejar los micronutrientes para una mejora posterior.

## Unidades y datos

- Ofrecer sistemas métrico e imperial, con conversiones en la interfaz para el peso corporal, cargas de entrenamiento y cantidades de alimentos. Como mínimo, admitir g/kg y oz/lb donde corresponda.
- Guardar cantidades de forma normalizada en el backend y convertirlas al mostrar o editar; cambiar la unidad preferida no debe alterar el valor real almacenado.
- Usar kg como unidad canónica para masas corporales y cargas, y g para cantidades de alimentos y referencia nutricional. Guardar fechas en UTC y presentarlas en la zona local.
- No incluir altura, perímetros ni otras medidas corporales. Añadir unidades de distancia como km/mi solo si se define registro de ejercicios por distancia.

## Fuera de alcance

- Aplicaciones Android/iOS en esta entrega.
- Modo sin conexión.
- Paneles, membresías, clases, administración o analítica para gimnasios.
- Compartir datos personales con gimnasios o entrenadores.
- Micronutrientes en los resúmenes nutricionales iniciales.
- Pagos y suscripciones.
- Diagnóstico, tratamiento o recomendaciones médicas.

## Criterios de aceptación

1. Una persona puede crear una cuenta e iniciar sesión; sus datos no son visibles para otros usuarios.
2. Puede configurar unidades, un objetivo de peso y registros de peso corporal; el progreso hacia el objetivo se muestra sin solicitar otras medidas corporales.
3. Puede crear una rutina, iniciar un entrenamiento, registrar series, repeticiones y cargas, finalizarlo y verlo en el historial tras volver a entrar.
4. Puede registrar una comida con cantidades pesadas, ya sea seleccionando un alimento del catálogo o introduciéndolo manualmente, y consultar calorías y macros.
5. Puede cambiar entre unidades métricas e imperiales sin perder precisión ni modificar cantidades almacenadas.
6. Puede indicar un gimnasio en el perfil; el gimnasio no obtiene acceso a sus datos ni dispone de herramientas de administración en el MVP.
7. El acceso a datos personales está protegido en el backend y en la base de datos; no depende solo de controles de la interfaz.

## Decisiones pendientes antes de implementar nutrición

- Si se incorpora un catálogo externo, elegir su fuente y validar licencia, idioma, cobertura y política de actualización. La primera etapa usa un catálogo personal manual, sin acoplarse a un proveedor.
- Los alimentos manuales requieren nombre único por cuenta y valores nutricionales por 100 g.
- Definir si los registros de peso son manuales y con qué frecuencia se mostrarán en el gráfico de progreso.

## Entrega incremental sugerida

1. Cuenta, perfil, unidades y objetivo/registro de peso.
2. Rutinas, registro de sesión e historial sincronizados por usuario.
3. Registro de comidas y macros con entrada manual; diseñar el dominio para incorporar un catálogo.
4. Integrar un catálogo seleccionado y validar la experiencia de búsqueda y porciones.

Las funciones de cada etapa deben respetar los criterios de aceptación y la privacidad de los datos. Mantener el despliegue y el almacenamiento configurables por entorno.
