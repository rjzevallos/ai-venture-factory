# A cooperative board game about saving a coral reef: records

Made automatically from the records of the project. Texts of employees and of the evaluator stay in the language of the request.

## Request

> Quiero crear un juego de mesa cooperativo sobre salvar un arrecife de coral, para familias.

## Technology

| Option | Score | Blockers | Proof |
| --- | --- | --- | --- |
| Láminas SVG imprimibles y simulador de equilibrio en Python | 4.846 | - | Las láminas se abren y se miran como imagen; las reglas se simulan con pruebas que pasan o fallan |
| Piezas en 3D con OpenSCAD | 3.269 | - | El modelo se abre y se mide en milímetros |
| Adobe Illustrator e InDesign | 3.192 | Requiere una suscripción de pago y una cuenta que solo puede contratar el fundador | Herramienta habitual de artes finales para imprenta |
| Versión digital en Godot | 2.885 | - | Se puede jugar en pantalla |

## Sources of the research

- e1: [The Aquicorn Cove Board Game](https://dicetower.com/board-game/275100)
- e2: [Reef Rescue review - Meeple Mountain](https://www.meeplemountain.com/reviews/reef-rescue/)
- e3: [Benching the Quarterback: How to Deal with Alpha Players in Co-op Games](https://www.meeplemountain.com/articles/benching-the-quarterback-how-to-deal-with-alpha-players-in-co-op-games/)
- e4: [How Much Does It Cost to Make a Board Game?](https://herotime1.com/academy/costs/general-cost-for-board-game)
- e5: [Coral reefs: Essential and threatened - NOAA](https://www.noaa.gov/explainers/coral-reefs-essential-and-threatened)
- e6: [Toy safety - European Commission](https://single-market-economy.ec.europa.eu/sectors/toys/toy-safety_en)

## What the drafts decided

Each sentence cites a source of the list, or `idea` when it is an assumption.

| Task | Decision or claim | Based on |
| --- | --- | --- |
| audience | Supuesto a validar: el primer cliente sería una familia con niños en edad escolar interesada en el mar; compra un adulto y juegan todos. La idea solo indica «familias» y un cooperativo sobre salvar un arrecife. | idea |
| audience | Supuesto a validar: hoy esa familia alterna juegos competitivos y documentales, y cambiaría para actuar junta por el arrecife. La fuente solo acredita amenazas humanas: cambio climático, pesca insostenible y contaminación terrestre. | e5 |
| audience | Alternativa 1, The Aquicorn Cove Board Game: cooperativo de 2-4 jugadores que combina hacer crecer una aldea y sanar el arrecife. Le falta, según el extracto, centrarse solo en el arrecife; es la alternativa más cercana. | e1 |
| audience | Alternativa 2, Reef Rescue: puntúa hallar el Gran Arrecife de Coral y emparejar criaturas, y gana quien suma más puntos. Le falta cooperación: la familia compite en vez de salvar el arrecife junta. | e2 |
| audience | Alternativa 3, Forbidden Desert: la fuente lo cita al tratar jugadores que acaparan la partida en cooperativos. Le falta temática de arrecife, según su título; que ese acaparamiento frustre a los niños es un supuesto. | e3 |
| audience | Propuesta de diferenciación: cooperativo centrado en el arrecife, con decisiones propias para cada jugador que limiten al dominante. Supuesto a validar con familias: que esto baste para preferirlo a Aquicorn Cove. Demanda no dimensionada: falta cifra citada. | idea, e1, e3 |
| core-rules | Propuesta, turno: 1) juega 1 de tus 2 cartas ocultas; 2) revela 1 amenaza; 3) comprueba el fin; 4) todos roban hasta 2. Ejemplo: Ana planta, revela, comprueba, roba 1. Límite: mazo vacío, baraja los descartes. | idea |
| core-rules | Propuesta, arrecife: 5 zonas en anillo, vida 0-3, inicio 2. La amenaza, inspirada en cambio climático, pesca insostenible o contaminación, quita 1 vida a cada zona indicada. Ejemplo: 2 pasa a 1. Límite: en 0 no baja más. | idea, e5 |
| core-rules | Propuesta, 3 Plantar: +1 vida a una zona; 3 Proteger: 1 escudo que anula la próxima pérdida. Ejemplo: Plantar sube 0 a 1. Límites: vida máxima 3; un escudo por zona, el segundo no se añade. | idea |
| core-rules | Propuesta, 3 Equipo: otro jugador elige y descarta 1 carta; +1 vida a 2 zonas distintas. Ejemplo: Leo descarta; dos zonas pasan de 1 a 2. Límite: si nadie puede descartar, no se puede jugar. | idea |
| core-rules | Propuesta, fin: derrota si 2 zonas están a 0 a la vez; victoria al resolver 18 amenazas, mazo de 9 dos veces. Ejemplo: amenaza 9, rebaraja y sigue. Límite: si coinciden en la 18, prevalece la derrota. | idea |
| core-rules | Propuesta: puedes decir qué zona te preocupa, no nombrar ni mostrar cartas; así nadie ve la mejor jugada ajena y el activo decide. Ejemplo: «temo por la zona 3». Límite: si preguntan por tu mano, no respondas. | idea, e3 |
| threat-facts | Hecho citado (NOAA): las mayores amenazas para los arrecifes son el cambio climático global, la pesca insostenible y la contaminación de origen terrestre; todas se deben a actividades humanas y se agravan entre sí. | e5 |
| threat-facts | Propuesta, 3 cartas de Contaminación: -1 vida en la zona impresa (1, 3 o 5). Ejemplo: sale la zona 3 y pasa de 2 a 1. Límite: si está a 0, sigue a 0. | idea, e5 |
| threat-facts | Propuesta, 3 cartas de Pesca: -1 vida en cada zona del par impreso (1-2, 2-3 o 4-5). Ejemplo: con 4-5, ambas pasan de 2 a 1. Límite: si una está a 0, solo baja la otra. | idea, e5 |
| threat-facts | Propuesta, 3 cartas de Calor: -1 en las 2 zonas con menos vida; empate, la de menor número. Ejemplo: vidas 2-1-2-2-3, bajan zonas 2 y 1. Límite: una zona a 0 cuenta como elegida y sigue a 0. | idea, e5 |
| threat-facts | Propuesta, escudo: anula 1 daño en su zona y se retira. Ejemplo: Pesca 1-2 con escudo en la 1: solo baja la 2. Límite: Calor no busca otra zona para sustituir a la protegida. | idea |
| threat-facts | Simplificación propuesta: cada amenaza actúa por separado y resta 1, aunque en la realidad se agravan entre sí. Zona a 0 significa «blanqueada», no muerta: se puede recuperar. Supuesto por validar: la fuente citada no describe el blanqueamiento. | idea, e5 |
| visual-system | Propuesta, tablero: A4 horizontal (297 x 210 mm), 5 zonas de 60 x 60 mm en anillo, tres arriba y dos abajo. Cada zona lleva 4 casillas de vida (0-3) de 12 mm y un hueco de 15 mm para escudo. | idea |
| visual-system | Propuesta, contador: 18 casillas de 15 mm en una fila de 270 mm, centrada en el borde inferior con 13,5 mm libres a cada lado. Casillas numeradas; la 9 añade icono de rebarajar y la 18, una bandera. | idea |
| visual-system | Propuesta, cartas: 63 x 88 mm, nueve por A4 vertical (bloque de 189 x 264 mm). Dos hojas: 9 de acción y 9 de amenaza. Icono de 30 mm, título de 6 mm y texto de 3 mm para leer en mano. | idea |
| visual-system | Propuesta, iconos y colores de carta: Plantar, brote verde; Proteger, escudo azul; Equipo, dos manos moradas; Contaminación, bidón marrón; Pesca, red gris; Calor, termómetro rojo. Amenazas con borde dentado; acciones, borde liso. Título siempre impreso. | idea, e5 |
| visual-system | Propuesta, zonas: 1 pez amarillo, 2 tortuga verde, 3 estrella naranja, 4 cangrejo rojo, 5 pulpo violeta. Número de 12 mm, icono de 20 mm y contorno negro sobre fondo claro. Supuesto por validar: se distinguen a un metro. | idea |
| visual-system | Propuesta, fichas a una cara: 5 marcadores de vida de 12 mm (corazón), 5 escudos de 15 mm y 1 marcador de turno de 15 mm (ola). Imprimir al 100 % y medir una carta: 63 mm. Por validar: márgenes de impresora. | idea |
| balance-plan | Propuesta R1, preparación: semilla 2025 y 1.000 partidas por estrategia con 2, 3 y 4 jugadores; 6.000 en total. Normal: repetir con esa semilla da resultados idénticos. Fallo: una sola partida distinta invalida la prueba. | idea |
| balance-plan | Propuesta R2, cuidadosa: juega Equipo, Plantar o Proteger, en ese orden, en la zona más débil; empate, número menor. Normal: con Equipo y Plantar, 2-1-2-2-2 pasa a 3-2-2-2-2. Fallo: si nadie puede descartar, Plantar deja 2-2-2-2-2. | idea |
| balance-plan | Propuesta R3, al azar: sortea carta y zona entre jugadas legales; si no hay, pasa. Normal: Plantar en zona 5 cambia 2-2-2-2-0 a 2-2-2-2-1. Fallo: si nadie puede descartar, elegir Equipo se rechaza. | idea |
| balance-plan | Propuesta R4, no imposible ni trivial: la cuidadosa gana entre 60 % y 95 %, por separado con 2, 3 y 4 jugadores. Normal: 600 y 950 victorias de 1.000 aprueban. Fallo: 599 o 951 suspenden. | idea |
| balance-plan | Propuesta R5, decidir importa: al azar gana menos del 20 %, por separado con 2, 3 y 4 jugadores. Normal: 199 victorias de 1.000 aprueban. Fallo: 200 suspenden, aunque los otros grupos aprueben. | idea |
| balance-plan | Límite: la simulación no mide diversión, claridad de reglas ni si alguien domina la mesa, conducta que la fuente describe en cooperativos. Supuesto por validar: observar partidas con familias permitiría detectarlo. | idea, e3 |
| production-safety | Propuesta, 30 piezas: 1 tablero (200 × 200 mm), 9 cartas de acción y 9 de amenaza (63 × 88 mm), 5 marcadores de vida (12 mm), 5 escudos y 1 marcador de turno (15 mm). | idea |
| production-safety | Propuesta, muestra casera, no destinada a la venta: imprimir al 100 % en papel de 200 g/m², comprobar una línea de 50 mm con regla, pegar tablero y fichas sobre cartón de 2 mm y recortar. | idea |
| production-safety | Edición comercial, distinta de la muestra: propuesta de fichas troqueladas y caja impresa. Referencia para juego ligero: 4-11 USD por copia, entre tiradas de 10.000 y 1.000 copias. Supuesto por validar: que este juego encaje ahí. | idea, e4 |
| production-safety | Propuesta, entrega: contar 30 piezas, embolsar fichas, proteger esquinas y enviar en caja exterior. Soporte: reponer piezas perdidas. Devolución: registrar, recontar e inspeccionar antes de revender. Supuesto: un abogado de consumo valida plazos y desistimiento. | idea |
| production-safety | Norma: todo juguete vendido en la UE debe llevar marcado CE, declaración del fabricante. Supuesto por validar: edad y riesgo de atragantamiento con fichas de 12 mm. Deben revisarlo un especialista en seguridad de juguetes y un laboratorio; conformidad no ensayada. | e6 |
| production-safety | Supuestos por validar: licencias de ilustraciones y tipografías, con abogado de propiedad intelectual; RGPD en pedidos y devoluciones, con especialista en protección de datos. Propuesta: pedir solo nombre, dirección y contacto, sin datos de menores. | idea |
| unit-money | Segmento y valor: familias que buscan jugar juntas salvando un arrecife de coral. Supuestos por validar: les faltan juegos cooperativos sencillos para compartir y pagarían por este. | idea |
| unit-money | Ingresos, hipótesis de precio: 25-35 USD por copia, sin impuestos, en pago único y venta directa. Es un supuesto por validar: ninguna fuente aportada muestra precios de venta. | idea |
| unit-money | Coste por copia, juego ligero: 4 USD con tirada de 10.000 y 11 USD con 1.000. Propuesta: primera tirada de 1.000, unos 11.000 USD de fabricación. Supuesto: este juego encaja como ligero. | e4 |
| unit-money | Margen supuesto por copia, tirada de 1.000: precio 25-35 USD, menos fabricación 11, envío 5-9 y cobro, embalaje y soporte 2-3, deja 2-17 USD. Excluye ilustración, ensayos de seguridad, marketing e impuestos. | idea, e4 |
| unit-money | Muestra casera, no destinada a la venta: 5-15 USD por unidad en papel, tinta, cartón y pegamento. Es un supuesto sin presupuesto consultado; excluye mano de obra, herramientas e ilustraciones. | idea |
| unit-money | Supuesto más arriesgado: que las familias paguen 25-35 USD. Prueba propuesta: enseñar la muestra a 15 familias en 14 días y pedir reserva sin cobro a 30 USD; con menos de 5, replantear precio o tirada. | idea |
| first-families | Primer canal propuesto: sesiones de juego presenciales en una ludoteca o tienda de juegos local, convocando solo a adultos con familia. Supuesto a validar: allí acuden familias que juegan juntas. Un único canal hasta tener resultado. | idea |
| first-families | Hipótesis propuesta: tras jugar la muestra del arrecife en cooperativo, al menos 5 de 15 familias dejarán una reserva sin cobro a 30 USD. Precio y disposición a pagar son supuestos a validar. | idea |
| first-families | Experimento propuesto: 14 días, 15 familias, una partida por familia con la muestra pequeña, no el producto completo. Al terminar, se ofrece al adulto la reserva sin cobro; no hay publicidad ni venta. | idea |
| first-families | Número que decide, propuesto: reservas de adultos al día 14. Con 5 o más de 15, seguir; con menos de 5, parar y replantear precio o muestra. Los elogios no cuentan. | idea |
| first-families | Mensaje propuesto para la sesión: «Salvad el arrecife juntos». Contrasta con Reef Rescue, donde gana quien suma más puntos; Aquicorn Cove ya es cooperativo e incluye el arrecife, así que cooperar no basta como diferencia. | idea, e1, e2 |
| first-families | Protección de menores, propuesta: no recoger nombre, edad, imagen ni contacto de niños. Solo el adulto reserva, con un código y un contacto mínimo voluntario, borrado al cerrar el experimento; los resultados se anotan por familia, sin identificarla. | idea |

## Corrections of the plan before its approval

- Los efectos de amenaza, el número de cartas de acción (9, no 18) y el tamaño de las fichas se contradicen entre borradores; se fijan en las tareas
- Medidas de fichas distintas entre borradores y contador de turno de 9 casillas con ficha de dos caras; se fijan 12 y 15 mm y 18 casillas

## Team

| Employee | Work |
| --- | --- |
| startup-market-analyst | audience |
| tabletop-game-designer | core-rules, threat-facts, game-data, rulebook, playtest-guide |
| tabletop-print-designer | visual-system, board, action-cards, threat-cards, tokens |
| software-qa-lead | balance-plan, simulator-tests |
| tabletop-production-editor | production-safety, production-sheet |
| startup-business-analyst | unit-money |
| marketing-launch-manager | first-families |
| software-backend-developer | simulator |

## Files

| File | Level | Evidence or problems |
| --- | --- | --- |
| datos-juego.json | structure verified | - |
| tablero.svg | structure verified | opened in Chromium (drawings) 1248 without errors |
| cartas-accion.svg | structure verified | opened in Chromium (drawings) 1248 without errors |
| cartas-amenaza.svg | structure verified | opened in Chromium (drawings) 1248 without errors |
| fichas.svg | structure verified | opened in Chromium (drawings) 1248 without errors |
| reglamento.md | structure verified | - |
| simulador.py | works: verified in its tool | verified by test_simulador.py |
| test_simulador.py | works: verified in its tool | 25 tests passed in isolation |
| ficha-produccion.md | structure verified | - |
| guia-prueba-familias.md | structure verified | - |

## Steps played in the real tool

| File | Step | Result | Measured |
| --- | --- | --- | --- |

## Measured afterwards, on the same files

- The simulator played 2,000 games of each kind with the files of the example: careful players won 84.6% (two players), 92.5% (three) and 94.3% (four); players who chose at random, 0.1% or less.

## Every look of the evaluator

| Look | Corrected before it | Function | Visual | Experience | Not accepted |
| --- | --- | --- | --- | --- | --- |
| first-pass | - | 4 | 2 | 3 | cartas-amenaza.svg: Se distinguen de las de acción sin depender del color y ningún texto se corta. |
| after-repair | action-cards, threat-cards, rulebook, production-sheet | 4 | 3 | 3 | ficha-produccion.md: It states the laws, licences, safety and personal data that apply, and which professional has to look at them. |
| after-round-2 | board, action-cards, threat-cards, tokens, rulebook, production-sheet | 3 | 3 | 2 | guia-prueba-familias.md: The files agree with each other and with their sources: the same figures, measures, names and promises wherever they are repeated. |
| after-round-3 | game-data, action-cards, tokens, rulebook, playtest-guide | 4 | 3 | 3 | guia-prueba-familias.md: The files agree with each other and with their sources: the same figures, measures, names and promises wherever they are repeated. |

## Criteria, last look

| File | Criterion | Verdict | Proof |
| --- | --- | --- | --- |
| datos-juego.json | Acción: 3 plantar (+1 vida a 1 zona), 3 proteger (1 escudo, máximo 1 por zona), 3 equipo (otro jugador descarta 1 carta y +1 vida a 2 zonas). | pass | datos-juego.json, tipos_accion: plantar con 3 copias, 1 zona y vida 1; proteger con 3 copias, 1 escudo y límite de 1 por zona; equipo con 3 copias, 2 zonas, vida 1 y descartes_de_otro_jugador 1. |
| datos-juego.json | Amenaza: 3 contaminación (-1 en zonas 1, 3 y 5), 3 pesca (-1 en 1-2, 2-3 y 4-5), 3 calor (-1 en las 2 zonas con menos vida; empate, número menor). | pass | datos-juego.json, cartas_amenaza: T1-T3 en zonas 1, 3 y 5; T4-T6 en 1-2, 2-3 y 4-5; T7-T9 calor sobre las 2 zonas con menos vida, con desempate numero_menor. |
| datos-juego.json | Un escudo anula 1 daño y se retira; vida inicial 2, máxima 3, 18 turnos, derrota con 2 zonas a 0. | pass | datos-juego.json: vida_inicial 2, vida_maxima 3, turnos_totales 18, zonas_a_cero_para_derrota 2; R2 dice que un escudo anula 1 daño y se retira. |
| datos-juego.json | Al final de cada turno todos roban hasta 2; sin mazo se barajan los descartes. | pass | datos-juego.json, R3: todos roban hasta tener 2 al final de cada turno y, si el mazo se vacía, se barajan los descartes de acción. |
| datos-juego.json | Piezas y medidas: tablero A4, cartas 63 x 88 mm, 5 marcadores de vida de 12 mm, 5 escudos y 1 marcador de turno de 15 mm. | pass | datos-juego.json, piezas: tablero A4 de 297 x 210, cartas de 63 x 88, 5 marcadores de vida de 12 mm, 5 escudos de 15 mm y 1 marcador de turno de 15 mm. |
| tablero.svg | Se distinguen cinco zonas numeradas con nombre e icono. | pass | tablero.png: cinco zonas numeradas del 1 al 5, con nombre en cinta de color y pez, tortuga, estrella, cangrejo y pulpo reconocibles. |
| tablero.svg | Cada zona tiene casillas de vida 0, 1, 2 y 3, y 0 dice blanqueada. | pass | tablero.png: cada zona tiene casillas 0, 1, 2 y 3 con corazones; la 0, de borde discontinuo, lleva unida la etiqueta «blanqueada». |
| tablero.svg | Contador de 18 casillas numeradas del 1 al 18, de 15 mm; ningún texto se solapa ni se corta. | pass | tablero.svg: 18 rectángulos de 15 x 15 numerados del 1 al 18. En tablero.png ningún texto se corta ni se monta sobre otro, aunque la bandera de la casilla 18 queda casi pegada al número. |
| tablero.svg | Aspecto de juego familiar: fondo marino ilustrado y títulos con carácter, no una tabla. | pass | tablero.png: fondo marino con rayos de luz, corales, algas, peces y arena; título ondulado con contorno y zonas sobre rocas. Se lee como juego familiar, no como tabla. |
| cartas-accion.svg | Hay nueve cartas: tres plantar, tres proteger y tres equipo. | pass | cartas-accion.png: tres filas de tres cartas: Plantar, Proteger y Equipo. |
| cartas-accion.svg | Cada carta tiene título, icono y efecto iguales a los datos, sin texto cortado. | pass | cartas-accion.png: títulos, iconos y efectos coinciden con tipos_accion de los datos y ningún texto se corta. En Equipo, los «+1 vida» llegan casi al borde de su recuadro. |
| cartas-accion.svg | Marco y texto quedan a 5 mm o más del corte, y nada importante a menos de 6 mm del borde de la hoja. | pass | cartas-accion.svg: el marco empieza a 5,5 mm del corte con trazo de 0,8, es decir, a 5,1 mm. El rótulo superior y las cartas quedan a más de 6 mm del borde de la hoja. |
| cartas-amenaza.svg | Hay nueve cartas: tres contaminación, tres pesca y tres calor, con sus zonas. | pass | cartas-amenaza.png: tres Contaminación (1, 3 y 5), tres Pesca (1-2, 2-3 y 4-5) y tres Calor con «Las 2 zonas con menos vida». |
| cartas-amenaza.svg | Se distinguen de las de acción sin depender del color y ningún texto se corta. | pass | cartas-amenaza.png: marco dentado negro, banda «AMENAZA» y triángulos las distinguen sin color de las de acción, de marco redondeado. No hay texto cortado, aunque «Empate: número menor.» casi toca el marco. |
| cartas-amenaza.svg | Marco y texto quedan a 5 mm o más del corte, y nada importante a menos de 6 mm del borde de la hoja. | pass | cartas-amenaza.svg: las puntas del marco están a 5,5 mm del corte en los cuatro lados; el rótulo superior y el pie, con base en y=289,2, quedan a más de 6 mm del borde de la hoja. |
| cartas-amenaza.svg | Cada daño dice "-1 vida", nunca solo "-1". | pass | cartas-amenaza.png: todas las casillas de zona y el recuadro de Calor dicen «-1 vida»; no aparece ningún «-1» solo. |
| fichas.svg | Se cuentan 5 marcadores de vida numerados, 5 escudos y 1 marcador de turno. | pass | fichas.png: 5 marcadores de vida numerados del 1 al 5, 5 escudos y 1 marcador de turno con una ola. |
| fichas.svg | Los marcadores de vida miden 12 mm, los escudos y el de turno 15 mm, con línea de corte. | pass | fichas.svg: círculos de corte con r=6 (12 mm) para vida y r=7.5 (15 mm) para escudos y turno, todos con línea discontinua. |
| reglamento.md | Los números y efectos coinciden con los datos del juego. | pass | reglamento.md, apartados 1 a 8: 18 turnos, vida de 0 a 3, 9 y 9 cartas, zonas, pares, desempate de Calor y derrota con 2 zonas coinciden con datos-juego.json. |
| reglamento.md | Incluye un turno de ejemplo completo y al menos cinco dudas resueltas. | pass | reglamento.md: el apartado 9 desarrolla dos turnos completos, con la vida de las cinco zonas en cada paso, y el 11 resuelve nueve dudas. |
| reglamento.md | Ofrece un modo fácil: empezar con vida 3. | pass | reglamento.md, apartado 10: los 5 marcadores de vida empiezan en la casilla 3, con ejemplo y caso límite. |
| reglamento.md | Separa la ciencia citada de la simplificación. | pass | reglamento.md, apartado 12: «Lo que dice la ciencia», atribuido a NOAA, está separado de «Lo que simplifica el juego». |
| simulador.py | Copia los valores de los datos como constantes y no lee archivos. | pass | simulador.py: los valores están en constantes como VIDA_INICIAL, TURNOS_TOTALES y CARTAS_AMENAZA; solo importa random y no abre archivos. |
| simulador.py | Una función juega una partida hasta victoria o derrota y otra devuelve la tasa de victorias. | pass | simulador.py: jugar_partida repite turnos hasta derrota o turno 18 y tasa_victorias devuelve victorias / partidas. |
| simulador.py | Cuidadosa: equipo, plantar o proteger, en ese orden si sirve, en las zonas con menos vida más escudo; el compañero descarta proteger si puede. | pass | simulador.py: elegir_cuidadosa prueba equipo, plantar y proteger; _zonas_cuidadosas ordena las zonas mejorables por vida más escudo; descarte_cuidadoso busca primero proteger. |
| test_simulador.py | Comprueba escudo, vida máxima, empate del calor, derrota con 2 zonas y final a los 18 turnos. | pass | test_simulador.py tiene pruebas de escudo, vida máxima, empate del calor, derrota con 2 zonas y final en el turno 18; el paso medido indica 25 pruebas superadas. |
| test_simulador.py | Comprueba con 2, 3 y 4 jugadores: cuidadosa 60-95 % y al azar menos del 20 %. | pass | test_simulador.py: las dos pruebas de equilibrio recorren 2, 3 y 4 jugadores con 1.000 partidas y exigen 0,60-0,95 y menos de 0,20; el paso medido consta como superado. |
| ficha-produccion.md | Tabla de piezas con cantidad y medida igual a los datos. | pass | ficha-produccion.md, apartado 2: tabla de 30 piezas con cantidades y medidas iguales a las de datos-juego.json. |
| ficha-produccion.md | Costes en rangos con fuente o marcados como supuesto. | pass | ficha-produccion.md, apartado 5: cada coste por unidad va en rango y marcado como supuesto o cálculo, y se admite que falta la fuente original de los 4-11 USD. |
| ficha-produccion.md | Lista lo que debe revisar un especialista en seguridad de juguetes. | pass | ficha-produccion.md, apartado 7: lista de diez puntos para el especialista, entre ellos edad, piezas pequeñas, bordes, tintas, bolsas y advertencias. |
| ficha-produccion.md | It states how it reaches its users and keeps working: making, packing, shipping and returns of an object; hosting, monitoring and support of a program or model. | pass | ficha-produccion.md, apartado 6: describe fabricación, control, embalaje, envío, reposición de piezas y devoluciones, y explica que un objeto físico no necesita alojamiento. |
| ficha-produccion.md | It states a price or funding hypothesis and what one unit or one month costs, in ranges; every figure cites a source or says it is an assumption. | pass | ficha-produccion.md, apartado 5: precio de 25-35 USD y copia entregada a 18-23 u 11-16 USD según la tirada, con cifras marcadas como supuesto, borrador o cálculo. |
| ficha-produccion.md | It states the laws, licences, safety and personal data that apply, and which professional has to look at them. | pass | ficha-produccion.md, apartado 8: tabla con seguridad de juguetes, EN 71, consumo, RGPD, licencias e impuestos, y el profesional que revisa cada tema. |
| guia-prueba-familias.md | Tiene guion, preguntas y hoja de observación sin datos personales. | pass | guia-prueba-familias.md: guion en seis pasos, siete preguntas y hoja de observación que prohíbe nombres, edades, contactos y códigos de reserva. |
| guia-prueba-familias.md | Dice la duración y el número que decide. | pass | guia-prueba-familias.md, apartado 1: 14 días y 5 o más reservas de 15 familias. |
| guia-prueba-familias.md | It states the first channel, and one experiment with its duration and the number that decides. | pass | guia-prueba-familias.md, apartado 1: primer canal, ludoteca o tienda local; un experimento de 14 días que se decide con 5 reservas de 15. |
| guia-prueba-familias.md | The files agree with each other and with their sources: the same figures, measures, names and promises wherever they are repeated. | fail | Las cifras y medidas coinciden, pero no la decisión si hay menos de 5 reservas: guia-prueba-familias.md dice «replantear el precio o la muestra» y ficha-produccion.md, apartado 5, dice «replantear precio o tirada». |

## Scores, last look

| Axis | Score of 5 | Why |
| --- | --- | --- |
| experience | 3 | El tablero resume el turno, marca el inicio y recuerda cuándo barajar; el reglamento permite empezar con tres apartados y resuelve los casos límite. Sin embargo, es largo y no muestra ninguna carta, y en el modo fácil Plantar y Equipo no suben vida en el primer turno. Aún no hay pruebas con familias que confirmen que se entiende y divierte. |
| function | 4 | Están todas las piezas, con cantidades y medidas correctas; el simulador aplica las reglas y constan 25 pruebas superadas, incluido el equilibrio con 2, 3 y 4 jugadores. Queda una contradicción entre la ficha y la guía sobre qué replantear si faltan reservas. |
| visual | 3 | El tablero tiene ambiente marino, jerarquía clara y animales con carácter, y las amenazas se reconocen por su marco dentado. Faltan retoques: los «+1 vida» de Equipo llenan su recuadro, «Empate: número menor.» roza el marco, la bandera se pega al 18 y la hoja de fichas parece un documento, con escudos y turno sobre blanco. |

## What the evaluator would still change

- `ficha-produccion.md`: En el apartado 5, cambiar «replantear precio o tirada» por «parar y replantear el precio o la muestra», el texto de decisión de guia-prueba-familias.md.
- `cartas-accion.svg`: En la carta Equipo, bajar de 5 a 4.3 el font-size del grupo de los dos «+1 vida» para dejar aire dentro de los recuadros de 21,7 mm.
- `cartas-amenaza.svg`: En base-calor, bajar a font-size 3.2 la línea «Empate: número menor.» para separarla del marco dentado por ambos lados.
- `reglamento.md`: Insertar en el apartado 7 las imágenes cartas-accion.svg y cartas-amenaza.svg, con texto alternativo, para que la familia asocie cada regla con su carta.
- `fichas.svg`: Dar a los 5 escudos y al marcador de turno un fondo de color interior con r=6.6, como el que ya tienen los marcadores de vida, para que parezcan piezas acabadas y destaquen sobre el tablero.
- `tablero.svg`: En la casilla 18, sustituir la bandera por <use href='#bandera' transform="translate(275.5 200.3) scale(.75)"/> para separarla del número y del borde inferior.

## Consumption

| Who | Generations or turns | Input tokens | Output tokens |
| --- | --- | --- | --- |
| Employees and evaluator | 77 | 1,402,528 | 383,350 |
| Director, 1 sessions | 48 | 144,125 new, 2,862,760 from cache | 31,478 |

Duration of the Director sessions: 20 minutes. Model: Claude Opus 5.6 through Claude Code.
