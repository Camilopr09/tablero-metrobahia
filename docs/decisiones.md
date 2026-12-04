# Decisiones · Tablero MetroBahía (Grupo 4)

Cada cambio de diseño o de reglas, con su porqué. Este archivo va en `docs/decisiones.md`.

## Reglas de carga (Momento 2)

| Decisión | Por qué |
|---|---|
| Rechazar filas con fecha vacía o sin hora (validaciones) | Sin fecha no se sabe a qué día pertenece; ponerle hora sería inventarla y dañaría el análisis por franja. |
| Corregir fechas `dd/mm/aaaa` en despachos | Solo cambia el formato; el dato es claro. |
| Rechazar filas «SUBTOTAL» | Es una suma pegada, no un despacho. |
| Rechazar la fila repetida y conservar la primera | Contarla dos veces inflaría validaciones y despachos. |
| Rechazar valores `-`, vacíos o negativos | No hay forma de saber el valor real. |
| Corregir números con coma decimal (`2.900,0`, `6,0`) | El valor es claro. |
| Rechazar estaciones inexistentes (E15, E0); pasar a mayúscula las escritas en minúscula (e03) | Las primeras no están en el catálogo; las segundas son un error de escritura. |
| Comparar tipo de tarjeta y franja sin mayúsculas, tildes ni espacios | Son el mismo valor escrito distinto. |
| Los datos nunca se corrigen a mano | Se cambia la regla de carga o se pide el archivo corregido. |

## Diseño de la base de datos

| Decisión | Por qué |
|---|---|
| Columna `id_carga` en `ruta` y `estacion` | Saber de qué archivo sale cada dato (trazabilidad). |
| Restricciones únicas en `validacion` (fecha_hora, cod_estacion, id_tarjeta) y `despacho` (fecha, cod_ruta, franja) | Evitar duplicados aunque se vuelva a cargar el archivo. |
| Se llenó la tabla `franja` con las 4 franjas | `despacho` depende de ella. |
| Columna `activo` en `usuario` (Momento 3) | Permite desactivar usuarios sin borrarlos. |

## Indicadores y cálculos

| Decisión | Por qué |
|---|---|
| Día hábil = lunes a viernes, sin festivos | Ningún archivo trae el calendario; es la regla más simple y explicable. |
| Franjas: Pico mañana 5–8, Valle 8–17, Pico tarde 17–19, Noche 19–5 | Las validaciones solo traen la hora; así se concentran en dos bloques. Propuesta del grupo. |
| Los indicadores se ajustaron al boceto (Momento 1): se quitaron «validaciones por estación en hora pico» y «% tarifa reducida» y se agregaron «despachos no realizados», «variación mensual de ingresos» y «validaciones por despacho» | Que los indicadores coincidan con lo que el director ve en el tablero. |
| El color de «Ingresos por pasajes» usa la variación frente al mes anterior | La meta del cliente es crecer cada mes. |
| Con el filtro de estación, los despachos usan la ruta de esa estación | Los despachos no tienen estación propia. |
| Umbrales amarillo y rojo y meta del indicador 6 (≤ 3) | Los propuso el grupo; el cliente solo dio las metas 1, 2 y 3. |
| «Variación mensual» no aplica con «Todo el periodo» | Compara contra el mes anterior. |

## Tablero (Momento 3)

| Decisión | Por qué |
|---|---|
| Se rehízo la pantalla siguiendo el boceto de Figma: menú lateral, cuatro filtros con nombres de rutas y estaciones, mapa de calor ruta × franja y pantallas de carga, historial y administración | El boceto es el diseño acordado. |
| Las pantallas de administrador se bloquean también en el servidor | Esconder el botón no basta para proteger la carga y los usuarios. |
| Las contraseñas se guardan con bcrypt y las variables privadas van en `.env` | Requisito 9: ninguna contraseña en el código ni en el repositorio. |


## Decisiones principales de cierre (Momento 4)

| Decisión | Por qué | Opción descartada |
|---|---|---|
| Corregir solo lo que no deja duda y rechazar lo demás | Inventar un valor falsea los indicadores; un formato distinto del mismo dato no. | Rellenar los vacíos con un valor supuesto. |
| Ante filas repetidas, conservar la primera | Contar dos veces el mismo paso de tarjeta o despacho infla los indicadores. | Sumar las repetidas. |
| Los indicadores se calculan con SQL en la base de datos | Una sola fuente para el tablero y las pruebas; responde rápido con índices. | Calcular leyendo los Excel cada vez. |
| Los meses del filtro y «Todo el periodo» salen de los datos cargados | Así noviembre de 2026 y los meses que lleguen después aparecen solos, sin tocar el código. | Una lista de meses escrita en el programa. |
| Contraseñas con bcrypt y claves del servidor en un `.env` que no se sube | Cualquiera con acceso al repositorio o a la base no debe poder leerlas. | Guardarlas como texto o escribirlas en el código. |
| Todas las pantallas exigen sesión; las de carga y administración, además, perfil administrador | Esconder un botón no protege: el servidor también lo comprueba. | Proteger solo con botones ocultos. |
| El director de operaciones tiene perfil de consulta | Decide con el tablero, pero no necesita cargar archivos. | Darle perfil de administrador. |
| Publicar con Docker Compose en un VPS (tablero y PostgreSQL juntos) | Un solo comando, la base no queda expuesta a internet y los datos persisten en un volumen. | Un servicio web con la base de datos en otro proveedor. |
| Las pruebas no necesitan base de datos (datos falsos hechos a mano) | Se ejecutan en cualquier computador y antes de publicar. | Probar solo contra la base real. |

## Pendientes con el cliente (docente)

- Qué hacer con 34 validaciones con tarifa anterior después de enero de 2026 (hoy se cargan).
- Cómo se registra la demanda del expreso R3, que no tiene estaciones en `estaciones.csv`.
