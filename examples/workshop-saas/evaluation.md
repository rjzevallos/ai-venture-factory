# Appointments for car repair workshops: records

Made automatically from the records of the project. Texts of employees and of the evaluator stay in the language of the request.

## Request

> Quiero crear una plataforma SaaS B2B para automatizar la gestión de citas de talleres mecánicos.

## Technology

| Option | Score | Blockers | Proof |
| --- | --- | --- | --- |
| Servicio Python con SQLite y página web | 4.72 | - | Dos talleres con datos separados, un solape rechazado, un reinicio que conserva las citas y la página usada en Chromium |
| Servicio Node con página web | 3.96 | - | Pruebas de módulos; la fábrica no comprueba un servidor Node con dos cuentas y reinicio |
| Aplicación de escritorio Windows en .NET | 2.56 | - | Solo se comprobaría la estructura del código: aquí no se compila |
| Aplicación nativa Android | 2.08 | Android Studio no está instalado y el fundador debe aceptar la licencia del SDK; Android Studio is absent on this machine | No se puede ejecutar en esta máquina |

## Sources of the research

- e1: [Software de Reservas para Talleres Mecanicos / Koalendar](https://koalendar.com/es/software-agendar-citas-para/talleres-mecanicos)
- e2: [5 CRM para talleres mecánicos con precios de 2026 - Clientify](https://clientify.com/blog/crm/mejores-crm-talleres-mecanicos)
- e3: [Chatbot WhatsApp para talleres mecánicos: cotización y agendamiento (2026)](https://www.aurorainbox.com/2026/05/20/chatbot-talleres-mecanicos-whatsapp/)
- e4: [MOTORTEC 2025 refleja el crecimiento de la actividad de los talleres](https://www.ifema.es/motortec/notas-prensa/crecimiento-actividad-talleres)
- e5: [Service Appointment Scheduling Optimization: Fill the Bays and Maximize Productivity](https://resources.rework.com/libraries/automotive-sales-growth/service-appointment-scheduling)
- e6: [2.8.- RESPONSABLE Y ENCARGADO DEL TRATAMIENTO / AEPD](https://www.aepd.es/preguntas-frecuentes/2-tus-obligaciones-como-responsable-del-tratamiento/8-responsable-y-encargado-del-tratamiento)

## What the drafts decided

Each sentence cites a source of the list, or `idea` when it is an assumption.

| Task | Decision or claim | Based on |
| --- | --- | --- |
| cliente | Propuesta de primer cliente, por validar: taller mecánico independiente de barrio con 2 elevadores y una persona que atiende mostrador y teléfono. El tamaño es una suposición; la idea solo habla de talleres mecánicos. | idea |
| cliente | Suposición a validar en entrevistas: hoy da cita por teléfono, WhatsApp o mostrador, la apunta en agenda de papel y cuenta coches por día, sin reservar horas de elevador. | idea |
| cliente | Por qué cambiaría: la fuente cita una eficiencia media en mecánica del 68% y pérdidas de 13,62 € por hora. Que una agenda mejor reduzca esa pérdida es una suposición a validar. | e4 |
| cliente | Al menos un CRM para talleres analizado no lleva órdenes de reparación, stock ni horas de mecánico. Suposición: ese hueco deja sitio a una agenda por horas de elevador. | e2 |
| cliente | Propuesta: planificar horas de elevador y dejar libre un 20% para urgencias, dentro del 15-20% que recomienda la fuente. Con 2 elevadores y 10 horas supuestas, se planifican 16 de 20 horas. | e5 |
| cliente | Propuesta de validación con la muestra pequeña: preguntar a talleres de este perfil cómo apuntan citas, cuántas chocan y qué hacen con las urgencias. Si no reconocen el problema, revisar el segmento. | idea |
| alternativas | Koalendar ofrece plan gratuito con páginas de reserva ilimitadas, Google Calendar y recordatorios automáticos; marca, pagos y SMS exigen ampliar. Le falta, como suposición por validar, agenda por horas de elevador: el extracto no la menciona. | e1 |
| alternativas | Clientify figura como CRM para talleres. Según su fuente, no lleva órdenes de reparación, stock ni horas de mecánico, y cobra aparte créditos de IA desde 30 €/mes. Suposición: tampoco reserva por elevador. | e2 |
| alternativas | Aurora Inbox combina catálogo de servicios, agendamiento por prestador, agente LLM y Google Calendar desde 25 USD/mes; ese plan excluye difusiones. Suposición por validar: agenda por prestador, no por capacidad de elevador. | e3 |
| alternativas | Hueco propuesto: reservar horas de elevador como recurso limitado, evitando solapes. Ningún extracto lo menciona; que falte realmente y que los talleres lo necesiten son suposiciones por validar. | idea, e1, e2, e3 |
| alternativas | Límite de la muestra propuesta: solo citas por elevador, sin horas de mecánico ni órdenes de reparación. Clientify tampoco las cubre, así que la muestra no debe presentarse como ventaja en ese punto. | idea, e2 |
| alternativas | Riesgo, como suposición: Aurora Inbox podría imitar el hueco configurando cada elevador como prestador. Conviene comprobarlo antes de construir; si basta con eso, la diferencia sería débil. | e3 |
| reglas-agenda | Propuesta, duraciones supuestas por validar: cambio de aceite 1 h, frenos 2 h, distribución 4 h. Cada cita ocupa un solo elevador. Ejemplo: frenos a las 09:00 en elevador 1 lo ocupa hasta las 11:00. | idea |
| reglas-agenda | Propuesta de jornada: 08:00 a 18:00 en ambos elevadores; la cita empieza y termina dentro. Ejemplo: distribución a las 15:00 en elevador 2 acabaría a las 19:00; se rechaza y se explica el motivo. | idea |
| reglas-agenda | Propuesta de solape: con frenos de 09:00 a 11:00 en elevador 1, un aceite a las 10:00 en ese elevador se rechaza. A las 11:00 se acepta, porque las citas contiguas no chocan. | idea |
| reglas-agenda | Propuesta al mover: se repiten las comprobaciones sin contar la propia cita. Ejemplo: frenos pasa de 09:00, elevador 1, a 12:00, elevador 2. Si está libre, cambia y libera el origen; si está ocupado, conserva su hueco original. | idea |
| reglas-agenda | Propuesta al anular: el hueco queda libre al momento y desaparece su recordatorio. Ejemplo: anulada la distribución de 08:00 a 12:00 en elevador 2, ese tramo admite otra cita. La muestra no registra ausencias. | idea |
| reglas-agenda | Propuesta: reservar el 20% para urgencias, dentro del 15-20% de la fuente: 16 de 20 horas planificables. Ejemplo: con 16 ocupadas, un aceite a las 17:00 en elevador 2 suma 17; avisa, pero permite guardar. | e5, idea |
| precio | Segmento y problema, por validar: talleres mecánicos independientes que gestionan citas a mano. Suposición: aceptan coches sin comprobar las horas de elevador disponibles, y eso provoca solapes y esperas. | idea |
| precio | Valor propuesto: agenda que reserva horas de elevador como recurso limitado y evita solapes. No planifica horas de mecánico ni órdenes de reparación. Que el taller pague por ello es una suposición. | idea |
| precio | Ingresos, hipótesis propuesta: suscripción de 19-39 €/mes por taller; rango supuesto. Referencias: Aurora Inbox desde 25 USD/mes y Koalendar con plan gratuito, que presiona el precio a la baja. | e1, e3 |
| precio | Coste mensual por taller, todo suposición: alojamiento 1-3 €, avisos 1-4 €, cobro 0,50-1 € y soporte 3-8 €. Total: 5,50-16 €, sin desarrollo ni captación. | idea |
| precio | Riesgo de margen, calculado con rangos supuestos: quedarían entre 3 € (19 € menos 16 €) y 33,50 € (39 € menos 5,50 €) por taller al mes. Soporte sería el coste más peligroso. | idea |
| precio | Suposición más arriesgada: que paguen existiendo un plan gratuito. Prueba propuesta: ofrecer 29 €/mes a 10 talleres durante 14 días; si menos de 3 se comprometen a pagar, revisar precio o segmento. | idea, e1 |
| privacidad | Propuesta de datos mínimos por cita: nombre o alias, un teléfono o correo, matrícula, servicio, elevador y hora. Sin DNI, dirección, datos de pago ni notas libres. La muestra usa solo datos ficticios. | idea |
| privacidad | Supuesto por validar: el taller es responsable, porque decide para qué usa los datos de sus clientes; la plataforma es encargada, porque los trata por cuenta del taller. | idea, e6 |
| privacidad | Según la AEPD, la relación entre responsable y encargado debe formalizarse en un contrato o acto jurídico que vincule al encargado. Propuesta: ningún taller carga datos reales sin tenerlo firmado. | e6 |
| privacidad | Propuesta de conservación: borrar contacto y matrícula 30 días después de la cita o su anulación; conservar solo servicio y duración. Es un plazo de diseño, no legal: debe confirmarlo un jurista. | idea |
| privacidad | Propuesta de recordatorio: uno, 24 horas antes, con taller, fecha y hora, sin publicidad. Si la cita se mueve, se reprograma; si se anula, se elimina. La muestra solo simula el envío. | idea |
| privacidad | Supuesto por validar: un abogado o delegado de protección de datos revisa RGPD, LOPDGDD, LSSI, papeles, contrato, base jurídica, plazos y avisos; un abogado tecnológico, licencias de software; un técnico de prevención, seguridad en elevadores. | idea, e6 |
| servicio | Propuesta de muestra: una página web, un proceso y una base SQLite con datos ficticios. El navegador pide la cita; el servidor valida jornada y solape, guarda y devuelve la agenda o el motivo del rechazo. | idea |
| servicio | Propuesta de datos: Taller, Usuario, Elevador, Servicio, Cita y Recordatorio, todos con taller_id obligatorio. Cita guarda elevador, inicio, fin y estado; comprobar y guardar ocurre en una sola transacción para evitar dobles reservas. | idea |
| servicio | Propuesta de separación: el servidor obtiene taller_id de la sesión, nunca de la petición, y filtra toda consulta. Claves foráneas compuestas impiden cruces. Prueba prevista: taller B pide una cita de A y recibe «no encontrada». | idea |
| servicio | Propuesta de piloto, tras aprobación interna: alojamiento gestionado en la UE, PostgreSQL con seguridad por fila, acceso web cifrado y copia diaria cifrada, conservada 14 días. Se ensaya una restauración antes de cargar datos reales, con contrato de encargado firmado. | idea, e6 |
| servicio | Propuesta de operación: alertas por caída, errores, copia fallida y recordatorios pendientes, con registros sin datos personales. Soporte por correo en horario laboral, un responsable designado y vuelta a la versión anterior si falla una actualización. | idea |
| servicio | Dependencias propuestas: si cae el alojamiento, se restaura la copia en otro proveedor; si falla la mensajería, se reintenta y avisa al taller, sin bloquear citas. Descartados: microservicios y una base por taller, por complejidad prematura. | idea |
| primeros-clientes | Primer canal propuesto, único: visita presencial a talleres mecánicos independientes de barrio, con demostración en el mostrador. Suposición a validar: el responsable atiende mejor en persona que por teléfono. Sin publicidad ni gasto en medios. | idea |
| primeros-clientes | Hipótesis del único experimento, por validar: tras ver la muestra, talleres que hoy gestionan citas a mano se comprometerán a pagar 29 €/mes. Diseño propuesto: 10 talleres, 14 días, mismo precio y misma demostración para todos. | idea |
| primeros-clientes | Mensaje propuesto: «Citas por horas de elevador, sin solapes». Se aclara que no planifica horas de mecánico ni órdenes de reparación; al menos un CRM para talleres analizado tampoco las lleva. | idea, e2 |
| primeros-clientes | Qué verá cada taller: una agenda de muestra con citas ficticias que bloquea un solape de elevador. Ningún taller introduce matrículas, nombres ni citas reales; si lo pide, se le explica que la muestra no los admite. | idea |
| primeros-clientes | Métrica: compromisos escritos de pagar 29 €/mes, sin cobrar nada; los elogios no cuentan. Se sigue con 3 o más de 10. Ese umbral es una suposición, no un dato de mercado. | idea |
| primeros-clientes | Decisión propuesta el día 14: con 3 o más compromisos, preparar un piloto pequeño; con menos de 3, parar y revisar precio o segmento según los motivos de rechazo anotados, sin datos personales. | idea |

## Corrections of the plan before its approval

- Negocio y lanzamiento prometen horas de mecanico y la muestra planifica horas de elevador; los servicios del servidor no coinciden con las reglas (distribucion 4 h) y falta construir el aviso del 20% de urgencias.
- El experimento de lanzamiento usa citas reales sin contrato de encargo y no coincide con el de precio: debe ser uno solo, con datos ficticios, 10 talleres, 14 dias y 29 euros al mes.

## Team

| Employee | Work |
| --- | --- |
| taller-planificador | cliente, reglas-agenda |
| startup-competitive-analyst | alternativas |
| startup-business-analyst | precio |
| cumplimiento-privacidad | privacidad |
| software-architect | servicio |
| marketing-launch-manager | primeros-clientes |
| software-backend-developer | servidor |
| software-frontend-developer | agenda |

## Files

| File | Level | Evidence or problems |
| --- | --- | --- |
| citas.py | works: verified in its tool | 12 steps passed in Python service with SQLite 3.14.4 |
| agenda.html | works: verified in its tool | inline scripts compiled in isolation; 12 steps passed in Chromium (headless) 1248 |

## Steps played in the real tool

| File | Step | Result | Measured |
| --- | --- | --- | --- |
| agenda.html | matricula | passed | #matricula value: -> 0000AAA (expected: contains) |
| agenda.html | cliente | passed | #cliente value: -> Cliente Ficticio Uno (expected: contains) |
| agenda.html | telefono | passed | #telefono value: -> 600000001 (expected: contains) |
| agenda.html | hora-ocupada | passed | #hora value: -> 09:00 (expected: contains) |
| agenda.html | rechazo | passed | #mensaje text: Pulsa un hueco libre o escribe la hora para reservar. Deshacer -> El elevador 1 está ocupado de 09:00 a 10:00. Elige otra hora u otro elevador. (expected: contains) |
| agenda.html | hora-libre | passed | #hora value: 09:00 -> 15:00 (expected: contains) |
| agenda.html | reservar | passed | .cita count: 1 -> 2 (expected: increases) |
| agenda.html | aviso | passed | #recordatorios text: Preparado para el domingo, 14 de marzo: Cliente Ficticio (600 000 000), 0000AAA, -> Preparado para el domingo, 14 de marzo: Cliente Ficticio (600 000 000), 0000AAA, (expected: contains) |
| agenda.html | mover | passed | #hora value: -> 09:00 (expected: contains) |
| agenda.html | nueva-hora | passed | #hora value: 09:00 -> 12:00 (expected: contains) |
| agenda.html | guardar | passed | .cita text: 09:00–10:00 · 0000AAACambio de aceite · Cliente FicticioMoverAnular -> 12:00–13:00 · 0000AAACambio de aceite · Cliente FicticioMoverAnular (expected: contains) |
| agenda.html | anular | passed | .cita count: 2 -> 1 (expected: decreases) |
| citas.py | reservar | passed | one: POST /api/citas -> 201 {"id": 1, "matricula": "0000AAA", "cliente": "Cliente Ficticio Uno", "telefono": "600000001", "servicio": "frenos", "elevador": 1, "fecha": "2027-03-16", "hora" |
| citas.py | solape | passed | one: POST /api/citas -> 409 {"error": "El elevador 1 está ocupado de 10:00 a 12:00. Elige otra hora u otro elevador."} |
| citas.py | fuera-horario | passed | one: POST /api/citas -> 400 {"error": "La cita iría de 17:00 a 19:00 y el taller atiende de 08:00 a 18:00. Elige otra hora."} |
| citas.py | otro-taller | passed | two: GET /api/citas -> 200 {"citas": []} |
| citas.py | otro-no-anula | passed | two: DELETE /api/citas/{id} -> 404 {"error": "Cita no encontrada. Actualiza la agenda y vuelve a intentarlo."} |
| citas.py | mover | passed | one: PUT /api/citas/{id} -> 200 {"id": 1, "matricula": "0000AAA", "cliente": "Cliente Ficticio Uno", "telefono": "600000001", "servicio": "frenos", "fecha": "2027-03-17", "hora": "12:00", "ele |
| citas.py | recordatorio | passed | one: GET /api/recordatorios -> 200 {"recordatorios": [{"id": 1, "cita_id": 1, "fecha": "2027-03-16", "estado": "pendiente", "cliente": "Cliente Ficticio Uno", "telefono": "600000001", "matricula" |
| citas.py | reinicio | passed | stopped and started again with the same data |
| citas.py | conserva | passed | one: GET /api/citas -> 200 {"citas": [{"id": 1, "matricula": "0000AAA", "cliente": "Cliente Ficticio Uno", "telefono": "600000001", "servicio": "frenos", "fecha": "2027-03-17", "hora": "1 |
| citas.py | anular | passed | one: DELETE /api/citas/{id} -> 200 {"id": 1, "mensaje": "Cita anulada. El hueco queda libre."} |
| citas.py | anulada | passed | one: GET /api/citas -> 200 {"citas": []} |
| citas.py | sin-aviso | passed | one: GET /api/recordatorios -> 200 {"recordatorios": []} |

## Every look of the evaluator

| Look | Corrected before it | Function | Visual | Experience | Not accepted |
| --- | --- | --- | --- | --- | --- |
| first-pass | - | 2 | 3 | 2 | agenda: step "anular" failed: .cita count: 2 -> 2 (expected: decreases); agenda.html: #mensaje se ve entero a 1280x720 junto al formulario, dice qué ha pasado y ofrece deshacer una anulación. |
| after-repair | agenda | 4 | 3 | 3 | nothing |

## Criteria, last look

| File | Criterion | Verdict | Proof |
| --- | --- | --- | --- |
| citas.py | Se rechaza con 409 y la palabra ocupado si pisa otra cita del elevador o si ese coche ya tiene cita a esa hora. | pass | El paso 'solape' devuelve 409 con «El elevador 1 está ocupado de 10:00 a 12:00». En citas.py, comprobar_solape también lanza 409 «Horario ocupado: el coche … ya tiene cita» cuando coincide la matrícula en el otro elevador. Este segundo caso se ve en el código, no en un paso medido. |
| citas.py | Guarda solo matricula (sin espacios, en mayúsculas), cliente, telefono, servicio, fecha, hora y elevador. | pass | leer_cita devuelve solo matricula, cliente, telefono, servicio, elevador, fecha y hora. La matrícula pasa por re.sub(r"\s+", "") y upper(). El INSERT escribe esos siete campos más la cuenta del taller, y hora_fin se calcula sin guardarse. |
| citas.py | Un taller nunca ve, mueve ni anula las citas de otro. | pass | El paso 'otro-taller' devuelve una lista vacía y 'otro-no-anula' devuelve 404. mover_cita pasa por buscar_cita, que filtra por account e id, y el UPDATE repite el filtro. Mover una cita ajena no está medido, pero el código lo impide. |
| citas.py | Cada cita crea un recordatorio pendiente para el día anterior; al moverla cambia y al anularla desaparece. | pass | Tras mover la cita al 2027-03-17, el paso 'recordatorio' muestra fecha 2027-03-16 y estado pendiente. Tras anularla, 'sin-aviso' devuelve la lista vacía. crear_cita inserta el recordatorio con dia_anterior(fecha). |
| citas.py | Una cita fuera de 08:00-18:00 o con datos incompletos se rechaza con 400. | pass | El paso 'fuera-horario' devuelve 400 para una cita de 17:00 a 19:00. exigir_campos lanza 400 «Faltan datos de la cita» con campos ausentes o vacíos, aunque ese caso solo se ve en el código. |
| agenda.html | Cada elevador muestra qué horas están libres y ocupadas; los huecos libres parecen botones. | pass | En agenda-00-start.png cada elevador lista sus tramos de 08:00 a 18:00. Los libres son botones blancos con borde verde y la palabra «Libre»; la cita ocupada es un bloque oscuro con matrícula, servicio y cliente. |
| agenda.html | #hora es un campo de texto HH:MM de 24 horas y .mover carga la cita en el formulario para guardarla con #reservar. | pass | #hora es type="text" con placeholder HH:MM y validación de 24 horas. En agenda-10-nueva-hora.png, Mover ha cargado cliente, matrícula, teléfono y hora en el formulario. El paso 'guardar' cambia la cita de 09:00 a 12:00 con el botón #reservar. |
| agenda.html | #mensaje se ve entero a 1280x720 junto al formulario, dice qué ha pasado y ofrece deshacer una anulación. | pass | En agenda-05-rechazo.png, agenda-07-reservar.png y agenda-12-anular.png (1280x720), #mensaje se ve entero bajo el formulario y explica el resultado. En la última ofrece «Deshacer anulación de 0000AAA». La pulsación de deshacer no está medida. |
| agenda.html | Los recordatorios salen como preparados, nunca enviados; si el día pasa de 16 de sus 20 horas de elevador, avisa sin bloquear. | pass | agenda-07-reservar.png muestra «Preparado para el domingo, 14 de marzo» y «Esta muestra no manda mensajes». pintarCarga avisa «Pasa de 16 h… aunque puedes seguir reservando» y aviso_urgencias añade el aviso sin rechazar. El día con más de 16 horas solo se comprueba en el código. |
| agenda.html | Se lee y se usa en un móvil de 390 px sin desplazamiento horizontal. | pass | agenda-99-phone-end.png y agenda-99-phone-middle.png, a 390 px, muestran huecos en tres columnas, formulario, mensaje y recordatorios dentro del ancho, con texto legible, botones amplios y sin cortes laterales. |

## Scores, last look

| Axis | Score of 5 | Why |
| --- | --- | --- |
| experience | 3 | Se entiende en segundos qué hacer, y los mensajes dicen qué ha pasado y cómo seguir. Pero los huecos no tienen en cuenta la duración del servicio, la ayuda dice «Terminaría a las 10:00» sobre una hora ocupada y el error antiguo sigue en pantalla después de corregir la hora. |
| function | 4 | Pasan todos los pasos medidos: reserva, rechazo por solape y horario, mover, anular, aislamiento en lectura y anulación, recordatorios y persistencia tras reiniciar. No se han medido deshacer, el choque del mismo coche en otro elevador ni el aviso de más de 16 horas, aunque el código los contempla. |
| visual | 3 | Aspecto sobrio y coherente: buena jerarquía, contraste claro y una diferencia inmediata entre libre y ocupado. Le faltan remates: la fecha sale como 03/15/2027 en una pantalla en español, «Guardar cambio» se parte en dos líneas, el nombre del cliente se corta en las tarjetas y la rejilla de huecos iguales pesa mucho. |

## What the evaluator would still change

- `agenda.html`: En actualizarSeleccion, calcular para cada hueco si cabe el servicio elegido (1, 2 o 4 h) hasta la siguiente cita o el cierre, y atenuar con «No cabe» los que no sirvan. Hoy se ofrecen como válidos huecos que acabarán en un rechazo.
- `agenda.html`: Comprobar en #ayuda-hora si el tramo escrito pisa una cita del elevador o del mismo coche y mostrar «Ocupado de 09:00 a 10:00» en lugar de «Terminaría a las 10:00», como ocurre en agenda-05-rechazo.png.
- `agenda.html`: Al editar un campo después de un rechazo, retirar el error de #mensaje o cambiarlo por el estado actual. En agenda-99-phone-middle.png sigue el aviso rojo de las 09:00 con las 15:00 ya escritas.
- `agenda.html`: Sustituir la presentación del campo #fecha, que depende del idioma del navegador y sale como 03/15/2027, por una fecha visible en formato español (15/03/2027) con un botón que abra el calendario.
- `agenda.html`: Evitar que la acción principal se parta al mover: poner white-space: nowrap en .guardar .principal y acortar «Dejar como estaba» a «Cancelar», para que ambos botones queden en una línea.
- `agenda.html`: Mostrar el nombre completo del cliente en las tarjetas de escritorio, por ejemplo reduciendo el ancho de Mover y Anular o abreviando el servicio. En agenda-07-reservar.png «Cliente Ficticio …» no permite distinguir dos clientes parecidos.

## Consumption

| Who | Generations or turns | Input tokens | Output tokens |
| --- | --- | --- | --- |
| Employees and evaluator | 26 | 257,430 | 88,876 |
| Director, 1 sessions | 38 | 121,334 new, 2,479,918 from cache | 22,713 |

Duration of the Director sessions: 10 minutes. Model: Claude Opus 5.6 through Claude Code.
