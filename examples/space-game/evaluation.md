# Rescoldo, a 2D space exploration game: records

Made automatically from the records of the project. Texts of employees and of the evaluator stay in the language of the request.

## Request

> Quiero crear un videojuego original de exploración espacial en 2D para PC con gestión de recursos, planetas, progresión de la nave y combate.

## Technology

| Option | Score | Blockers | Proof |
| --- | --- | --- | --- |
| Godot 4 | 4.556 | - | Official Windows export; dedicated 2D renderer; MIT licence; Godot 4.8 is installed here and plays the declared steps |
| MonoGame | 3.556 | the factory has no deliverable type nor adapter for it yet | Native .NET executable, but no scene editor and the factory has no automatic check for this type of file |
| Unity 6 | 3.556 | Needs the founder's account and acceptance of the Unity licence; Unity is blocked on this machine: only the Hub launcher is installed, without any editor. An editor needs the founder to sign in, accept the Unity terms and download several GB; the factory has no deliverable type nor adapter for it yet | Mature PC and console builds and the largest asset store, but only the Hub is installed here, without an editor |
| HTML5 Canvas | 3.417 | - | Checked in Chromium here, but a browser page is not a native PC game and needs a wrapper to be installed |

## Sources of the research

- e1: [Starcom: Unknown Space - player review summary (Vaporlens)](https://vaporlens.app/app/1750770/starcom_unknown_space.md)
- e2: [Endless Sky - player review summary (Vaporlens)](https://vaporlens.app/app/404410/endless_sky.md)
- e3: [Starsector - Wikipedia](https://en.wikipedia.org/wiki/Starsector)
- e4: [How supporting core loops and early prototyping are key to your game's success](https://www.gamedeveloper.com/design/how-supporting-core-loops-and-early-prototyping-are-key-to-your-game-s-success)
- e5: [When to Use Vertical Slice Instead of Full Prototype - Wayline](https://www.wayline.io/blog/vertical-slice-vs-full-prototype)
- e6: [Exporting for Windows - Godot Engine 4.6 documentation](https://docs.godotengine.org/en/4.6/tutorials/export/exporting_for_windows.html)

## What the drafts decided

Each sentence cites a source of the list, or `idea` when it is an assumption.

| Task | Decision or claim | Based on |
| --- | --- | --- |
| audience | Queja (Starcom: Unknown Space): explorar, escanear planetas y combatir se vuelve repetitivo, y los viajes largos lo hacen tedioso; según el resumen de reseñas, baja la diversión y la rejugabilidad. | e1 |
| audience | Queja (Endless Sky): los jugadores describen controles poco intuitivos, difíciles de aprender y engorrosos, sobre todo en combate. | e2 |
| audience | Queja (Endless Sky): la interfaz resulta a menudo desorganizada y carece de comparación lado a lado y ordenación del equipamiento, lo que dificulta elegir mejoras de nave. | e2 |
| audience | Elogios: los extractos aportados no recogen ninguno; solo contienen quejas. Qué valoran los jugadores queda como supuesto por validar con reseñas positivas de Starcom y Endless Sky. | e1, e2 |
| audience | Oferta existente: Starsector se describe como juego de rol, combate espacial y exploración, de mundo abierto y para un jugador; el extracto no indica qué opinan sus jugadores. | e3 |
| audience | Trabajo por resolver: explorar y mejorar la nave sin tedio ni controles confusos. Supuesto por validar: la muestra corta de Rescoldo, con tres planetas y mejoras de coste fijo, lo consigue. | idea, e1, e2 |
| core-loop | Bucle: explorar un planeta, extraer manteniendo la tecla mine dentro del radio, mejorar la nave y arriesgarse por el siguiente cristal. Adapta a Rescoldo el ciclo «explorar, luchar, mejorar» propio de los RPG. | idea, e4 |
| core-loop | Propuesta: 3 de hierro suben una mejora de nivel 1 a 2: motor, empuje 300 a 400; casco, 3 a 5; cañón, más cadencia y mismo daño. El jugador decide cuál notar primero al pilotar. | idea |
| core-loop | Propuesta: combustible 10, gasta 1 por segundo; a cero queda un 30 % de empuje, sin derrota. Cada hielo repone 2 y solo sirve para eso. Decisión: desviarse a por hielo o seguir más lento. | idea |
| core-loop | Propuesta: un dron inerte junto a la salida permite practicar; dos cazadores guardan el cristal y embisten, no disparan. Cada choque con dron o asteroide quita 1 de casco. Decisión: esquivar o disparar. | idea |
| core-loop | Victoria al llevar 3 cristales a la baliza. Propuesta: derrota solo con casco 0. Cráteres, anillo y prismas dan a cada planeta una silueta reconocible para elegir rumbo. | idea |
| core-loop | Supuesto por validar: una partida de unos cinco minutos, con viajes cortos, evita la repetición y los trayectos largos criticados en Starcom. La muestra se limita a recolección básica, combate simple y mejoras. | idea, e1, e5 |
| script-split | Propuesta: ship.gd guarda iron, crystal, fuel, hull, niveles y kills. Lee las teclas, cobra 3 de hierro por mejora, crea shot.gd y, al chocar, resta 1 de casco y activa 1 s de protección. Valores en balance.json. | idea |
| script-split | Propuesta: shot.gd avanza en línea recta, avisa al dron alcanzado y desaparece al impactar o agotar su vida. Velocidad, daño y duración salen de balance.json; no suma kills ni toca recursos. | idea |
| script-split | Propuesta: planet.gd dibuja cráteres, anillo o prismas y entrega hierro, hielo o cristal a la nave solo con mine pulsado dentro del radio. Radio, ritmo y reservas salen de balance.json; responde en pantalla en menos de 0,1 s. | idea |
| script-split | Propuesta: enemy.gd mueve el dron, estrella de tres púas sin morro: inerte o cazador que embiste, sin disparar. Lleva su propia vida y emite una señal al morir; no resta casco. Valores en balance.json. | idea |
| script-split | Propuesta: hud.gd solo lee de ship.gd casco, combustible, hierro, cristales, niveles y kills, y refresca cada fotograma para mostrar cambios en menos de 0,1 s. Nunca escribe valores; los máximos salen de balance.json. | idea |
| script-split | Propuesta: game.gd crea el mundo desde balance.json, suma kills a la nave al morir un dron y decide victoria (3 cristales en la baliza), derrota (casco 0) y reinicio. No guarda recursos ni cobra mejoras. | idea |
| art-direction | Propuesta: nave en flecha ámbar #FFB52E, sombra #A8641A y cabina clara, sobre fondo #0B1020. Motor, casco y cañón mejoran sin cambiar su dibujo; el nivel se lee solo en la interfaz. | idea |
| art-direction | Propuesta: dron en estrella de tres púas iguales, sin morro, magenta #C2187A con filo #FF7AC8 y núcleo oscuro. Asteroide gris #6B7078, irregular y romo, con facetas y grietas: ambos dañan, pero solo el dron tiene púas. | idea |
| art-direction | Propuesta: planeta de hierro óxido #A64B2A, con cráteres que muerden el contorno. Luz arriba a la izquierda, sombra #4A1F18 en media luna, bordes de cráter iluminados y vetas metálicas; ningún relleno liso. | idea |
| art-direction | Propuesta: planeta de hielo #8FC7E8 con anillo inclinado que sobresale a ambos lados. Sombra #2F5F8A, grietas claras, casquete brillante y sombra del anillo sobre la esfera. | idea |
| art-direction | Propuesta: planeta de cristal verde #3FBF9B, con prismas que rompen el borde. Cada prisma lleva cara clara #B8F5DF, cara media y cara oscura #14584A, más un destello puntual. | idea |
| art-direction | Propuesta: baliza como torre fina con aro abierto, blanco #E8FBFF, la pieza más clara. Por validar en gris a 64 px: nave clara en flecha, dron oscuro con púas y baliza casi blanca, distinguibles sin color. | idea |
| interface-rules | Propuesta: esquina superior izquierda, casco en segmentos (3, ampliable a 5) y debajo combustible como barra de hielo que se vacía, sin cifra. Al chocar, un segmento parpadea junto al aviso breve «Casco −1». | idea |
| interface-rules | Propuesta: esquina superior derecha, «Cristales 0/3» y una línea de objetivo: «Busca cristales» o, con 3, «Enciende la baliza». Una flecha en el borde de pantalla apunta al destino; el centro queda siempre libre. | idea |
| interface-rules | Propuesta: franja inferior con hierro y tres mejoras de coste 3: [1] Motor, más empuje; [2] Casco, 3 a 5; [3] Cañón, más cadencia. Apagadas sin hierro suficiente, iluminadas al poder pagar, marcadas «Nivel 2» al comprar. | idea |
| interface-rules | Propuesta: avisos de una línea, unos 2 segundos y de uno en uno, bajo el borde superior: «Combustible bajo: busca hielo», «+1 hierro», «Mejora lista: pulsa 1, 2 o 3». El choque tiene prioridad. | idea |
| interface-rules | Las reseñas de Endless Sky critican controles poco intuitivos e interfaz desorganizada. Propuesta: mostrar cada acción junto a su tecla solo cuando sea posible, por ejemplo «Mantén E: extraer» cerca del recurso, sin tapar la nave. | e2, idea |
| interface-rules | Supuesto por validar: ayuda según el último dispositivo usado. Teclado: WASD pilotar, Espacio disparar, E extraer, 1-2-3 mejorar. Mando: stick izquierdo, RT, A y cruceta izquierda, arriba, derecha. H o Select la muestra u oculta. | idea |
| test-plan | Automática, requisito Movimiento (valores propuestos). Normal: combustible 10, empuje 300; tras 1 segundo pulsando W, la nave avanza y queda combustible 9. Fallo: con combustible 0, el empuje es 90 (30 %) y no hay derrota. | idea |
| test-plan | Automática, requisito Choque (valores propuestos). Normal: casco 3, un choque con asteroide o dron lo deja en 2. Fallo: pasar cerca sin contacto mantiene casco 3; si baja, la prueba falla. | idea |
| test-plan | Automática, requisito Combate (valores propuestos). Normal: dos disparos acertados con Espacio destruyen el dron. Fallo: con un acierto y un disparo errado, el dron sigue activo; si cae, la prueba falla. | idea |
| test-plan | Automática, requisito Mejora (empuje propuesto). Normal: hierro 3, pulsar 1 deja hierro 0, motor nivel 2 y empuje 400. Fallo: con hierro 2, pulsar 1 conserva hierro 2, nivel 1 y empuje 300. | idea |
| test-plan | Automática, requisito Reinicio (valores propuestos). Normal: desde casco 1 y combustible 4, reiniciar repone casco 3, combustible 10 y posición inicial. Fallo: comprado el motor, reiniciar no puede conservar nivel 2 ni empuje 400: exige nivel 1 y 300. | idea |
| test-plan | Solo con jugadores, aparte de lo automático: juzgar si pilotar resulta intuitivo, si se nota la mejora y si el bucle cansa. Las reseñas de Endless Sky y Starcom critican controles y repetición; que afecte a Rescoldo es supuesto por validar. | idea, e1, e2 |

## Corrections of the plan before its approval

- Los borradores y los archivos discrepan en casco, efecto del canon, forma de extraer, ataque de los drones y que script resta el casco; se fija un unico valor para cada punto
- El borrador de scripts daba los recursos y las mejoras a game.gd, pero los archivos y las pruebas los leen en ship.gd; y el arte pedia rellenos lisos cuando los dibujos exigen volumen

## Team

| Employee | Work |
| --- | --- |
| startup-market-analyst | audience |
| game-designer | core-loop, balance |
| gameplay-programmer | script-split, shot-script, ship-script, planet-script, enemy-script, game-script, main-scene, project |
| space-artist | art-direction, ship-art, hazard-art, site-art |
| game-ui-designer | interface-rules, hud-script |
| software-qa-lead | test-plan |

## Files

| File | Level | Evidence or problems |
| --- | --- | --- |
| balance.json | structure verified | - |
| ship.svg | structure verified | - |
| hazards.svg | structure verified | - |
| sites.svg | structure verified | - |
| shot.gd | works: verified in its tool | 12 steps passed in Godot Engine 4 4.8 |
| ship.gd | works: verified in its tool | 12 steps passed in Godot Engine 4 4.8 |
| planet.gd | works: verified in its tool | 12 steps passed in Godot Engine 4 4.8 |
| enemy.gd | works: verified in its tool | 12 steps passed in Godot Engine 4 4.8 |
| hud.gd | works: verified in its tool | 12 steps passed in Godot Engine 4 4.8 |
| game.gd | works: verified in its tool | 12 steps passed in Godot Engine 4 4.8 |
| main.tscn | works: verified in its tool | 12 steps passed in Godot Engine 4 4.8 |
| project.godot | works: verified in its tool | 12 steps passed in Godot Engine 4 4.8 |

## Steps played in the real tool

| File | Step | Result | Measured |
| --- | --- | --- | --- |
| project | mine | passed | player.iron: 0.0 -> 4.0 (expected: increases) |
| project | pay | passed | player.iron: 4.0 -> 1.0 (expected: decreases) |
| project | engine | passed | player.thrust_power: 400.0 -> 400.0 (expected: at-least) |
| project | no-iron | passed | player.iron: 1.0 -> 1.0 (expected: same) |
| project | combat | passed | player.kills: 0 -> 1 (expected: increases) |
| project | move | passed | player.position:x: 0.0 -> 68.0997085571289 (expected: increases) |
| project | crash | passed | player.hull: 3 -> 2 (expected: decreases) |
| project | turn | passed | player.rotation: 0.0 -> 1.74532866477966 (expected: changes) |
| project | gamepad | passed | player.rotation: 1.74532866477966 -> -2.79252600669861 (expected: changes) |
| project | fuel | passed | player.fuel: 7.5999999999999 -> 7.0999999999999 (expected: decreases) |
| project | restart | passed | player.position: (387.0167, -21.51853) -> (0.0, 0.0) (expected: returns) |
| project | hull-back | passed | player.hull: 3 -> 3 (expected: at-least) |

## Measured afterwards, on the same files

- About 105 frames per second while the twelve steps were played again, drawn by the processor without a graphics card. All twelve passed.

## Every look of the evaluator

| Look | Corrected before it | Function | Visual | Experience | Not accepted |
| --- | --- | --- | --- | --- | --- |
| first-pass | - | 2 | 2 | 2 | ship-script: step "combat" failed: player.kills: 0 -> 0 (expected: increases); enemy.gd: El daño recibido y la explosión se ven.; hud.gd: Todo el texto se lee a 1280x720.; main.tscn: La primera imagen muestra a la vez la nave, el dron, el asteroide, el planeta de hierro y la baliza.; main.tscn: La cámara deja la nave en el tercio izquierdo (desfase 280 px).; main.tscn: La nave mide unos 96 px y nada importante queda bajo el HUD. |
| after-repair | ship-script, enemy-script, hud-script, game-script | 3 | 2 | 3 | hud.gd: Todo el texto se lee a 1280x720.; main.tscn: La nave mide unos 96 px y nada importante queda bajo el HUD. |
| after-round-2 | ship-script, planet-script, game-script | 3 | 3 | 3 | hud.gd: Todo el texto se lee a 1280x720. |
| after-round-3 | site-art, ship-script, planet-script, hud-script, main-scene | 3 | 3 | 3 | nothing |

## Criteria, last look

| File | Criterion | Verdict | Proof |
| --- | --- | --- | --- |
| balance.json | Motor: empuje 300 en nivel 1 y 400 en nivel 2; velocidad máxima 420. Cada mejora cuesta 3 de hierro. | pass | balance.json: thrust_by_level 1=300 y 2=400, max_speed 420 y cost iron 3 en motor, casco y cañón. |
| balance.json | Casco 3 (5 mejorado). Choque: 1 de casco desde 100 px/s. Disparo: daño 1, cada 0,3 s (0,18 mejorado), 900 px/s. | pass | balance.json: max_hull_by_level 3 y 5, hull_damage 1, min_speed 100, damage 1, fire_interval 0.3 y 0.18, speed 900. |
| balance.json | Hierro (-90,-150), hielo (300,1000), cristal (1500,-700), radio de extracción 240; baliza (560,-150). | pass | balance.json: hierro (-90,-150), hielo (300,1000), cristal (1500,-700), extraction.radius 240 y baliza (560,-150). |
| balance.json | Dron inerte (350,0) y dos cazadores junto al cristal, alcance 450, todos con vida 2; asteroide (650,0). | pass | balance.json: drone_practice inerte en (350,0), cazadores en (1340,-620) y (1580,-540), a menos de 240 px del cristal; detection_range 450, health 2 en ambos tipos y asteroide en (650,0). |
| balance.json | Combustible 10, gasta 1/s, reserva 30 %; hielo repone 2. Por segundo: 2 hierros, 1 hielo o 0,5 cristales. | pass | balance.json: fuel.start 10, burn_per_second 1, reserve_thrust_ratio 0.3, refill_per_ice 2; extracción por segundo de 2, 1 y 0.5. |
| ship.svg | El morro se distingue de la cola a 64 px. | pass | En 00-start.png la nave ocupa unos 68 px y se distinguen el morro ámbar afilado y la cola con toberas y alas abiertas. |
| ship.svg | Tiene volumen y detalle: no es un polígono plano. | pass | ship.svg usa degradados de luz y sombra, cabina acristalada, paneles, remaches, cañones y toberas; el volumen se aprecia en 00-start.png. |
| hazards.svg | Cada dibujo queda centrado y entero dentro de su celda. | pass | hazards.svg: el dron ocupa aproximadamente x 31-225 e y 40-216 de su celda; el asteroide, centrado en (384,128), ocupa ±98 por ±88. Ambos caben enteros y centrados. |
| hazards.svg | El dron no tiene morro y no se confunde con la nave a 64 px. | pass | En 00-start.png el dron es una estrella magenta de tres púas iguales con hueco central, muy distinta de la nave blanca y alargada. |
| hazards.svg | El asteroide se lee como roca con volumen y borde claro. | pass | En 00-start.png y 07-crash.png el asteroide muestra facetas, cráteres, grietas y un borde claro que lo separa del fondo. |
| sites.svg | Cada dibujo queda centrado y entero dentro de su celda. | pass | sites.svg: las cuatro figuras están centradas en x 128, 384, 640 y 896, y sus extremos (radio 96, anillo 112, prismas 104, baliza ±104) quedan dentro de celdas de 256 px. |
| sites.svg | Los tres planetas se distinguen por silueta también en gris. | pass | sites.svg: disco con mordiscos de cráter, esfera con anillo inclinado y esfera erizada de prismas; los contornos difieren sin depender del color. Las imágenes solo muestran el de hierro. |
| sites.svg | La baliza parece una construcción, no un planeta ni un enemigo. | pass | En 00-start.png la baliza se lee como una torre metálica con base, tirantes, puerta y aro con lámpara. |
| shot.gd | El disparo se distingue del fondo. | pass | En 05-combat.png el proyectil ámbar con núcleo claro y estela se ve ante el morro sobre el fondo casi negro. |
| shot.gd | El impacto produce un destello. | pass | shot.gd: _check_hit llama a _start_flash y _draw_flash dibuja núcleo, onda y rayos. En 05-combat.png hay un destello en el punto del dron, mezclado con su explosión. |
| shot.gd | Solo lo crea la nave, que le pasa posición, dirección y datos. | pass | Solo ship.gd instancia SHOT_SCRIPT, en _try_fire, y llama a setup con posición, dirección y _shot_data. |
| ship.gd | Chocar con un asteroide o un dron quita 1 de casco, hace rebotar la nave y muestra chispas. | pass | Paso crash: casco 3 -> 2. 07-crash.png muestra chispas y la nave separada de la roca; _touch aplica el rebote y trata igual a drones y asteroides. |
| ship.gd | Solo ship.gd resta casco, con 1 s de protección tras cada choque; si llega a 0 avisa de la derrota. | pass | ship.gd: _lose_hull es la única resta de casco, fija _protection_left con invulnerability_time (1.0) y emite defeated al llegar a cero. |
| ship.gd | upgrade (motor), upgrade_hull y upgrade_gun gastan 3 de hierro; sin hierro no cambia nada. | pass | Pasos pay (hierro 4 -> 1) y no-iron (1 -> 1). _pay_upgrade sirve a las tres acciones y devuelve false sin cambiar recursos si falta hierro; casco y cañón solo constan por código. |
| ship.gd | La mejora de motor sube thrust_power de 300 a 400. | pass | ship.gd asigna thrust_power desde thrust_by_level al subir de nivel; el paso engine mide 400 y 02-pay.png muestra 'Más empuje: 400' tras partir de 300. |
| ship.gd | La estela se ve al acelerar y acelerar gasta combustible. | pass | 10-fuel.png muestra llama y estela tras la nave; el paso fuel mide 7,6 -> 7,1. |
| planet.gd | El radio de extracción es visible. | pass | En 00-start.png un círculo discontinuo naranja con relleno tenue marca el radio alrededor del planeta de hierro. |
| planet.gd | La extracción muestra un haz o partículas. | pass | planet.gd: _draw llama a _draw_beam mientras is_extracting, con haz de tres capas y 12 partículas que viajan a la nave. Consta por código; ninguna imagen capta la extracción. |
| planet.gd | El hielo solo repone combustible; nunca paga mejoras. | pass | planet.gd entrega 'ice' mediante collect y ship.gd solo lo suma a fuel; _pay_upgrade descuenta únicamente iron. |
| enemy.gd | El daño recibido y la explosión se ven. | pass | 05-combat.png muestra la explosión con onda, rayos y fragmentos. El daño intermedio consta en _draw_hit y _draw_health de enemy.gd, sin imagen propia. |
| enemy.gd | El dron inerte nunca ataca ni se mueve. | pass | enemy.gd: _think y _move solo se ejecutan si _hunter es true; el tipo inert lo deja en false y tiene speed 0. |
| enemy.gd | Los cazadores no salen de la zona del cristal. | pass | enemy.gd: _move recorta el desplazamiento con _inside_zone y vuelve a recortar la posición final al radio de la zona. Consta por código, sin paso medido. |
| enemy.gd | No resta casco: el choque lo calcula ship.gd. | pass | enemy.gd solo lee hull en _sees_ship y emite rammed_ship; nunca escribe el casco. |
| hud.gd | Franja superior de 90 px y franja inferior de 130 px; el centro queda libre. | pass | hud.gd: top_height 90 y bottom_height 130, proporciones que coinciden con 00-start.png. En el centro solo asoman la flecha de borde y su distancia. |
| hud.gd | Cada mejora muestra coste, nivel actual, siguiente, efecto y tecla. | pass | 00-start.png: cada tarjeta muestra tecla, botón de mando, nivel actual y siguiente, efecto (300 a 400) y coste de 3 hierro. |
| hud.gd | El objetivo muestra cristales 0/3 y la flecha señala el siguiente destino. El choque muestra un aviso 1,5 s. | pass | 02-pay.png muestra 'Cristales 0/3' y la flecha hacia el cristal con 1420; 07-crash.png muestra '¡Choque! Casco -1' y crash_notice_time vale 1.5. |
| hud.gd | La ayuda muestra teclas y botones de mando. | pass | 00-start.png: la ayuda tiene columnas Teclado y Mando para girar, acelerar, disparar, extraer y reiniciar; las compras llevan sus controles en las tarjetas. |
| hud.gd | Todo el texto se lee a 1280x720. | pass | Los textos del HUD miden 15 px o más y se leen en todas las capturas, incluso reducidas a 1024 px de ancho. La ayuda, a 15 px, es lo más justo. |
| game.gd | La baliza se enciende y da la victoria al llegar con tres cristales. | pass | game.gd: _check_outcome exige tres cristales y estar en el radio, y _finish(true) activa el haz y el estado 'Encendida'. Consta por código; no hay paso ni imagen de la victoria. |
| game.gd | Casco a cero es derrota, con reinicio. game.gd suma una sola vez cada dron destruido a kills. | pass | game.gd: casco <= umbral llama a _finish(false), restart crea otra partida y died se conecta con CONNECT_ONE_SHOT; paso combat: kills 0 -> 1. La derrota no se ha medido. |
| game.gd | Reiniciar repone nave, recursos, mejoras y drones, sin explosiones ni estelas anteriores. | pass | Pasos restart y hull-back superados; 12-hull-back.png muestra hierro 0, niveles 1, dron repuesto y ningún efecto residual. _start_run retira _world entero. |
| game.gd | Ningún otro obstáculo entre la nave y el asteroide de (650,0). | pass | En 00-start.png solo el dron inerte previsto está entre la nave y el asteroide; game.gd crea únicamente los obstáculos de balance.json. |
| main.tscn | La primera imagen muestra a la vez la nave, el dron, el asteroide, el planeta de hierro y la baliza. | pass | 00-start.png muestra a la vez nave, dron, asteroide, planeta de hierro y baliza. |
| main.tscn | La cámara deja la nave en el tercio izquierdo (desfase 280 px). | pass | En 00-start.png la nave está en x≈288 de 1024, el 28 % del ancho; coincide con camera_lead 280 en game.gd. |
| main.tscn | La nave mide unos 96 px y nada importante queda bajo el HUD. | pass | ship_sprite_length es 96; por los márgenes del SVG el dibujo visible mide unos 86 px a 1280, aún aproximado. En 00-start.png nave, planeta, dron, roca y baliza quedan fuera de las franjas; solo se corta el arco superior del radio. |
| project.godot | Cada acción tiene tecla y mando: E o X extrae; 1, 2 y 3 o cruceta izquierda, arriba y derecha compran motor, casco y cañón. | pass | project.godot: mine con E, X y botón 2; upgrade con 1 y botón 13; upgrade_hull con 2 y botón 11; upgrade_gun con 3 y botón 14. Las demás acciones también tienen tecla y mando. |
| project.godot | La partida arranca sin errores. | pass | La medición de Godot 4.8 terminó en estado completed, con errors vacío y los 12 pasos superados. |
| project.godot | A y D giran la nave, igual que las flechas. | pass | project.godot asigna A y flecha izquierda a turn_left, y D y flecha derecha a turn_right; el paso turn mide un cambio de rotación. |
| project.godot | La imagen del choque muestra el casco reducido y el aviso. | pass | 07-crash.png muestra dos segmentos naranjas, el perdido en rojo y el aviso '¡Choque! Casco -1'; el paso crash confirma 3 -> 2. |

## Scores, last look

| Axis | Score of 5 | Why |
| --- | --- | --- |
| experience | 3 | El primer objetivo, los controles, los costes y los errores se entienden enseguida, y se puede reiniciar. Falta guiar hacia el hielo cuando baja el combustible, el final se anuncia solo en un recuadro pequeño de la franja superior y ningún archivo incluye sonido. |
| function | 3 | Los 12 pasos medidos pasan y el código cubre todo lo pedido. Sin embargo, victoria, derrota, cazadores, hielo y cristal no tienen paso ni imagen, así que el tramo final de la partida solo consta por lectura del código. |
| visual | 3 | Nave, planeta, baliza y asteroide tienen volumen y un estilo coherente, y el HUD está ordenado. Lo rebajan las chispas y la estela de cuadrados sin textura, una explosión hecha de círculos y líneas planas, el fondo casi vacío y el rótulo 'Planeta de hierro' cruzado por el círculo discontinuo. |

## What the evaluator would still change

- `ship.gd`: Asignar a _trail y _sparks una textura suave de chispa o brasa, con tamaño decreciente, y reducir spark_amount: en 07-crash.png son cuadrados naranjas que tapan el rótulo de la baliza.
- `hud.gd`: Con combustible bajo, mostrar una segunda flecha azul con la distancia al planeta de hielo; ahora 'Busca hielo' no dice dónde está y la flecha sigue apuntando al cristal.
- `balance.json`: Subir ship.collision_radius de 16 a unos 28-30: la nave visible mide unos 86 px de largo, por lo que el morro entra en la roca antes de chocar y el aro de protección cruza las alas en 07-crash.png.
- `hud.gd`: Mostrar victoria y derrota en un panel central grande con resultado, drones destruidos y tecla de reinicio, en lugar del mismo recuadro superior que usa la ayuda de extracción.
- `enemy.gd`: Rehacer _draw_explosion con fragmentos del propio dron, humo y brasas con textura; en 05-combat.png se ve un disco marrón plano con rayos rectos que parece provisional.
- `game.gd`: Añadir sonidos de disparo, impacto, extracción, compra, choque y final, y capas tenues de nebulosa al fondo: ningún archivo reproduce audio y el espacio se ve casi vacío.

## Consumption

| Who | Generations or turns | Input tokens | Output tokens |
| --- | --- | --- | --- |
| Employees and evaluator | 91 | 2,187,564 | 478,736 |
| Director, 3 sessions | 87 | 310,808 new, 4,367,377 from cache | 57,121 |

Duration of the Director sessions: 64 minutes. Model: Claude Opus 5.6 through Claude Code.
