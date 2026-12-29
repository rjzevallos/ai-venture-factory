<p align="center"><img src="assets/banner.svg" alt="AI Venture Factory: escribe una idea y contrata a la empresa que la construye" width="100%"></p>

<p align="center"><a href="README.md">English</a> · <b>Español</b> · <a href="docs/installation.md">Instalación</a> · <a href="docs/user-guide.md">Guía de uso</a> · <a href="docs/results.md">Resultados reales</a></p>

<p align="center"><sub>Los documentos enlazados están en inglés.</sub></p>

AI Venture Factory convierte una frase en una pequeña empresa virtual. Investiga la idea, elige la tecnología, contrata a los
especialistas que necesita ese producto, construye una primera versión y la hace juzgar por un empleado que no la ha hecho.

> **Alpha, para pruebas.** El recorrido completo funciona con modelos reales, pero el evaluador no acepta todos los productos: algunos conservan
> una nota baja después de varias correcciones. Usa los tokens de tu propia cuenta. Lee [qué se midió](docs/results.md) antes de confiar en ella.

Funciona en tu equipo, sobre [Claude Code](https://code.claude.com/docs/en/overview), y está escrita en Python sin dependencias.

## Inicio rápido

Necesitas Linux o Windows con WSL2, Python 3.11 o posterior, Git y [Claude Code](https://code.claude.com/docs/en/setup) con la sesión iniciada. Para ejecutar
y comprobar lo que se construye también hacen falta Bubblewrap y, para las páginas web, Node.js 22.20 o posterior con el Chromium de Playwright;
`aifactory doctor` dice qué falta.

En Claude Code, instala el plugin y escribe tu idea:

```text
/plugin install ai-venture-factory --marketplace rjzevallos/ai-venture-factory
```

```text
/ai-venture-factory:ai-venture-factory Quiero crear...
```

La primera vez pregunta antes de instalar el programa. Después crea el proyecto de tu idea y te da una línea para pegar en otro terminal.

Ejecuta la línea `aifactory resume` que te da. Si instalaste la oficina 3D opcional, abre la URL que aparece en ese terminal.

## Qué aspecto tiene

<p align="center"><img src="assets/office.jpg" alt="La oficina 3D de un proyecto real: salas de Dirección, Startup, Software, Marketing, Recursos Humanos, Operaciones de Taller y Cumplimiento, con una persona por empleado" width="100%"></p>

<p align="center"><sub>La oficina de la agenda de talleres de abajo al terminar su equipo. Cada persona es un empleado y su estado sale de eventos registrados.
La dibuja <a href="https://github.com/develop212/agent-floor">Agent Floor</a>.</sub></p>

Estos ejemplos partieron de ideas ficticias de una frase, en español. Se editó una referencia en la guía de un ejemplo antes de distribuirla.

| | |
| --- | --- |
| ![Una nave derriba un dron entre un planeta de hierro y una baliza](examples/space-game/pictures/combat.png) | ![La agenda de un taller, que rechaza una cita solapada y explica por qué](examples/workshop-saas/pictures/overlap.png) |
| **«Un videojuego original de exploración espacial en 2D para PC»** Un proyecto de Godot 4 para Windows y Linux, jugado con teclado y mando. [Aceptado tras tres correcciones](examples/space-game/) | **«Una plataforma SaaS B2B para automatizar la gestión de citas de talleres mecánicos»** Un servicio con datos guardados y su página. [Aceptado tras una corrección, 24 de 24 pasos](examples/workshop-saas/) |
| ![La tienda de una marca de organizadores modulares de escritorio](examples/desk-organisers/pictures/shop.png) | ![La planta baja de la vivienda, con sus medidas y sus muebles](examples/compact-house/pictures/ground-floor.png) |
| **«Una marca de organizadores modulares para escritorios, vendidos por Internet»** Cuatro modelos medidos con la llave que los une, una marca, sus costes y una tienda. [Aceptado tras dos correcciones](examples/desk-organisers/) | **«Una vivienda moderna de 120 metros cuadrados con dos plantas»** Dos modelos paramétricos, las dos plantas, una sección y una memoria. [Aceptada tras una corrección](examples/compact-house/) |
| ![El tablero de un juego cooperativo sobre un arrecife de coral](examples/reef-board-game/pictures/board.png) | ![Una página que reconoce una palabra inventada dicha por una voz sintética](examples/speech-lab/pictures/recognised.png) |
| **«Un juego de mesa cooperativo sobre salvar un arrecife de coral, para familias»** Hojas para imprimir, reglamento y un simulador que comprueba el equilibrio. [Aún sin aceptar: dos documentos no coinciden en un punto](examples/reef-board-game/) | **«Una plataforma de reconocimiento de voz para lenguas de bajos recursos»** Un reconocedor con sus pruebas, un servicio y su página. [Aceptado tras una corrección; una segunda versión, no](docs/results.md) |

[Todos los ejemplos](examples/), con sus archivos, sus notas y sus defectos. [Qué se ha medido y qué no](docs/results.md)

### Elige cómo usarlo

| Modo | Qué incluye |
| --- | --- |
| **Plugin de Claude Code** | Escribe una idea; el plugin te pide permiso antes de instalar el programa. |
| **Terminal** | Usa `aifactory` directamente, con estado por proyecto y oficina 3D opcional. |
| **Agent Skills** | Usa las 18 skills sin instalar el programa y sin oficina 3D. |

Sin el plugin, desde un terminal:

```bash
git clone https://github.com/rjzevallos/ai-venture-factory.git
cd ai-venture-factory
./install.sh
```

```bash
aifactory doctor     # qué tiene este equipo y qué falta
aifactory setup      # buscador de skills y oficina 3D; sin ellos, lo demás funciona
aifactory new "tu idea, con tus palabras y en tu idioma"
```

La primera respuesta dice que tu equipo ya está trabajando en la idea y te da una dirección: cópiala en el navegador y mira cómo trabaja esa empresa en 3D.
Cada proyecto tiene la suya, así que cuatro proyectos abiertos son cuatro empresas.

El Director se detiene cuando el plan está listo. Lee su `report.html`, aprueba ese contenido exacto en tu propio terminal y constrúyelo:

```bash
aifactory approve <proyecto> <producto> --phrase "..."   # el informe muestra la frase completa
aifactory build <proyecto> <producto>
```

[La guía de uso](docs/user-guide.md) sigue a partir de ahí. El instalador no necesita administrador, no descarga nada y no cambia la configuración de Claude Code.
[Instalación en detalle](docs/installation.md), con otros sistemas, paquetes, actualización y desinstalación.

### Solo las skills

Si no quieres el programa completo, dieciocho [Agent Skills](https://agentskills.io) llevan el método a Claude Code y a otros agentes. `npx` viene con Node.js:

```bash
npx skills add rjzevallos/ai-venture-factory --list
npx skills add rjzevallos/ai-venture-factory --skill '*' -a claude-code
```

Después escribe tu idea, o `/ai-venture-factory Quiero crear...`. Una skill es un método que tu agente sigue. No trae empleados separados,
aislamiento, puntos de control, límites ni oficina 3D: [qué ofrece cada modo](docs/skills.md#what-a-skill-gives-you-and-what-it-does-not).

## El problema

Pide un producto a un agente de IA y lo normal es recibir una página web, sea lo que sea lo que hayas pedido. El mismo modelo la escribe,
dice que funciona y se pone buena nota. Cuando la sesión termina, nadie recuerda por qué se decidió nada.

Una empresa trabaja de otra manera: alguien averigua qué necesitan los clientes, otra persona elige las herramientas, se contrata a quien
falta y quien aprueba el trabajo no es quien lo hizo. Este proyecto da esa estructura a un agente y deja que un programa, no el modelo,
lleve los registros y compruebe los resultados.

## Cómo funciona

```mermaid
flowchart LR
  idea([Tu idea]) --> research[Investigación] --> tech[Tecnología] --> org[Organización] --> train[Formación] --> drafts[Borradores]
  drafts --> you{Tú apruebas}
  you --> build[Construcción] --> run[Ejecución aislada] --> judge[Evaluación independiente]
  judge -->|correcciones limitadas| build
  judge --> result[/Producto, pruebas<br>y veredictos/]
```

- El **Director** es una sesión de Claude Code. Investiga, decide y habla contigo.
- Los **empleados** reciben un texto acotado y devuelven un texto. No tienen herramientas y no pueden tocar tus archivos.
- **Python** planifica, comprueba, guarda y ejecuta. Un modelo no puede declarar verificado su propio trabajo.
- **Tú** apruebas el contenido exacto que se va a construir, en tu propia terminal.

[Arquitectura](docs/architecture.md)

## Una empresa para cada idea

No hay una lista fija de departamentos. Este es el equipo que hizo la agenda del taller. Sirvieron seis personas de la plantilla permanente; nadie sabía
cómo se planifican las citas de un elevador ni las normas sobre los datos de los clientes, así que se contrató a dos personas.

```mermaid
flowchart TB
  D[Director de la fábrica]
  D --> S[Startup] & W[Software] & M[Marketing] & O[Operaciones de taller<br><i>departamento nuevo</i>] & C[Cumplimiento y privacidad<br><i>departamento nuevo</i>] & H[Recursos Humanos]
  S --> s1[Análisis de la competencia] & s2[Análisis de negocio]
  W --> w1[Arquitectura] & w2[Desarrollo del servicio] & w3[Desarrollo de la interfaz]
  M --> m1[Responsable de lanzamiento]
  O --> o1[Planificación de taller<br><i>contratación nueva</i>]
  C --> c1[Protección de datos<br><i>contratación nueva</i>]
  H --> h1[Evaluación<br><i>juzga, nunca escribe</i>]
```

## Contratar a alguien

> RRHH, contrata un especialista sénior en Unity y C# con experiencia en inteligencia artificial para NPC y optimización gráfica.

Recursos Humanos escribió el perfil, leyó las skills publicadas por orden de estrellas en GitHub, se quedó con la primera que enseñaba de verdad cada
competencia y pidió una muestra que juzgó otra persona:

| Competencia | Skill elegida | Estrellas | Con más estrellas, pero no |
| --- | --- | --- | --- |
| Arquitectura en C# | scenario-unity-architecture | 5.995 | unity-csharp-scripting (17.568): guía general |
| Navegación | unity-navmesh | 17.568 | game-ai (54.573): ambigua, hay varias con ese nombre |
| Decisiones y percepción | unity-state-machines | 41 | game-developer (12.773): demasiado general |
| Gráficos | scenario-unity-rendering-lighting | 5.995 | game-developer (12.773): demasiado general |

Unity no estaba instalado, así que la respuesta fue: *contratado y apto en la prueba escrita, pero el código no se ha compilado ni ejecutado*.
[El registro completo](examples/hiring/), que incluye también una skill externa añadida, probada y retirada.

## Qué puedes pedir

| Idea | De qué está hecha la primera versión |
| --- | --- |
| Un videojuego | un proyecto de Godot, jugado con teclado y mando, y exportado a Windows y Linux si están instaladas las plantillas de exportación |
| Un SaaS u otro servicio con datos guardados | un servidor con SQLite, probado con dos clientes y un reinicio, y su página web |
| Una página, una tienda o una herramienta interactiva | una aplicación HTML usada en Chromium, en pantalla de escritorio y de móvil |
| Un producto para fabricar | un modelo de OpenSCAD con sus dimensiones reales medidas, y su STL |
| Algo para imprimir, como un juego de mesa | hojas vectoriales a su tamaño real, sus textos y, si tiene números, un simulador con pruebas |
| Un edificio conceptual | un modelo paramétrico, planos en SVG o DXF y su memoria |
| Un sistema de datos o de IA | módulos con pruebas y resultados medidos, documentos y datos |
| Otro lenguaje o motor, como Unity | código fuente que se revisa pero **no** se compila aquí, y el informe lo dice |

También sirve solo para investigar una idea, para contratar y probar especialistas o para elegir una tecnología.

## Modelos

De serie todo trabaja con Claude Opus 5.6 a través de tu propio Claude Code. Cada función puede usar otro modelo:

```toml
# ~/.config/ai-venture-factory/config.toml
profile = "mixed"

[profiles.mixed]
director = "claude-cli:claude-opus-5-6"
worker = "openai:gpt-6.2-sol"
coder = "lmstudio:qwen4-coder"
evaluator = "claude-cli:claude-opus-5-6"

[providers.lmstudio]
type = "openai-compatible"
base_url = "http://127.0.0.1:1234/v1"

[limits]
tokens_per_project = 2000000
concurrency = 2
```

Tipos admitidos: Claude Code, API de Anthropic, API de OpenAI, servidores compatibles con OpenAI (LM Studio, vLLM, LiteLLM, llama.cpp),
Ollama y Strata. En esta versión solo Claude Code se ha probado con trabajo real; los demás se han probado contra un servidor local que los
imita. Claude Code sigue siendo el Director predeterminado. El Director nativo Codex es opcional, usa Strata Swift para el trabajo de los empleados y requiere una validación real separada de las comprobaciones locales. [Proveedores, funciones, límites y respaldo](docs/providers.md)

## Hazla tuya

- **Un empleado o un departamento nuevo**: pídelo. «RRHH, contrata a un perfumista que conozca la normativa cosmética europea.» Pertenece a
  ese proyecto.
- **Para todos los proyectos nuevos**: edita `config/company.json`. [Cómo](docs/extending.md#a-department-or-an-employee)
- **Una skill externa**: «Añade esta skill a la diseñadora: https://github.com/...». Se lee, se revisa, se fija en un commit y se entrega
  solo a esa persona. Puedes volver a la versión anterior o quitarla.
- **Un proveedor, una herramienta o un tipo de archivo**: [docs/extending.md](docs/extending.md)

## Cómo se juzga el trabajo

1. Antes de construir nada, un revisor que no planifica escribe los requisitos obligatorios a partir de tu frase, de tus propios
   criterios si los das (`aifactory new "idea" --criteria ARCHIVO`) y de lo que el oficio da por hecho. El plan tiene que decir quién
   cumple cada uno.
2. La herramienta real abre el resultado dentro del aislamiento, ejecuta los pasos, mide y hace capturas.
3. Un departamento de calidad lo juzga sin las explicaciones del autor; solo participan los revisores que el producto necesita. Cada
   requisito obligatorio necesita una prueba que Python comprueba: un paso o una prueba superados, una cita literal, una captura que
   se mostró o un número medido. Un archivo que solo contiene el código no demuestra nada, y una comprobación que no se ejecutó
   queda como «verificación pendiente».
4. Se puntúan nueve dimensiones de 1 a 5, cada una con su rúbrica: función, calidad visual, experiencia, originalidad, rendimiento,
   mantenibilidad, adecuación de la tecnología, coherencia y calidad de lo entregado. Con menos de 3 en cualquiera se rechaza; el
   objetivo es 4 en cada una que corresponda, y no se hace media. El departamento lo acepta con todos los requisitos cumplidos y un 4
   en cada dimensión; con todos los requisitos cumplidos y nada por debajo de 3 es un prototipo listo para tu decisión.
5. Lo que no se acepta se mejora hasta tres veces, solo en los archivos que fallaron: primero lo obligatorio y después las
   dimensiones por debajo del objetivo. Si una corrección no ayuda, la siguiente es distinta. Se entrega la mejor versión verificada
   y `aifactory revert <project> <slug>` vuelve a cualquiera.
6. El departamento da su opinión y tú decides. Después de cada construcción juzgada tienes las mismas tres opciones: quedártela
   como está (`aifactory accept <project> <slug>`), mejorarla una vez más (`aifactory improve <project> <slug>`, las veces que quieras, ahora o más adelante) o parar.
   Tu decisión nunca reescribe el veredicto del departamento: el informe y `aifactory quality` muestran las dos cosas.

«Aceptado» se refiere a ese archivo, identificado por su SHA-256. No sustituye a un profesional donde haga falta.
[Recursos Humanos y calidad](docs/human-resources.md)

## Seguridad y privacidad

- El código generado solo se ejecuta dentro de Bubblewrap: sin red, sin tus archivos y sin tu entorno.
- `autonomy = "ask"` es el valor de serie: Claude Code pregunta antes de actuar. El modo autónomo lo eliges tú, y conviene decir qué
  significa: el Director trabaja entonces con los permisos de tu usuario y sin preguntas.
- Publicar, desplegar, comprar y aprobar te corresponde a ti en los dos modos.
- Las claves se leen de variables de entorno y nunca se escriben. No hay telemetría.
- Tus ideas viajan a los proveedores de modelos que configures, con sus condiciones, y a las búsquedas web del Director.

[SECURITY.md](SECURITY.md) explica también qué **no** está protegido.

## Límites conocidos

- Solo Linux y WSL2. Las skills funcionan en cualquier sistema.
- Hace primeras versiones pequeñas, no productos comerciales terminados. Cada archivo tiene un tamaño máximo.
- Quien evalúa también es un modelo: más severo que el autor, no infalible.
- Los fotogramas por segundo de un juego se miden mientras lo dibuja el procesador. Dicen poco de tu tarjeta gráfica.
- Unity, Unreal, Blender y FreeCAD se detectan, pero la fábrica todavía no construye con ellos.
- Un proyecto completo usa muchas generaciones. Pon límites en `[limits]` y mira el consumo en el informe.
- Nada de esto es un documento certificado de arquitectura, medicina, derecho o ingeniería.

## Contribuir

[CONTRIBUTING.md](CONTRIBUTING.md) explica cómo preparar, probar y proponer un cambio. Las pruebas no necesitan cuenta ni clave.
Consulta también la [hoja de ruta](ROADMAP.md), el [código de conducta](CODE_OF_CONDUCT.md) y [cómo avisar de una vulnerabilidad](SECURITY.md#report-a-vulnerability).

## Licencia y créditos

[Apache-2.0](LICENSE). Copyright 2026 [rjzevallos](https://github.com/rjzevallos).

### Agradecimientos

Gracias a quienes mantienen y contribuyen a estos proyectos:

- [Ponytail](https://github.com/dietrichgebert/ponytail): Adaptado como skill de instrucciones, sin su instalador ni sus hooks.
- [Elephant-Goldfish Model](https://github.com/google/elephant-goldfish-model): Adaptamos el método de memoria; no incluimos el plugin ni el código original.
- [Graphify](https://github.com/Graphify-Labs/graphify): Indexación local opcional; incluimos nuestra integración, no el motor original.
- [Agent Reach](https://github.com/Panniantong/Agent-Reach): Investigación opcional con fuentes públicas; incluimos el formato de importación, no el programa original.
- [OmniRoute](https://github.com/cheaper-inference/omniroute): Enrutamiento opcional de modelos; incluimos comprobaciones sin conexión, no el gateway.
- [Agent Floor](https://github.com/develop212/agent-floor): Proporciona la oficina 3D opcional; se incluye un componente para pruebas.
- [skills](https://github.com/vercel-labs/skills): Proporciona la búsqueda opcional de skills y se descarga por separado.
- [claude-seo](https://github.com/AgriciDaniel/claude-seo): Adaptamos algunas reglas de auditoría SEO y las reescribimos en Python.

Consulta [los avisos de terceros](THIRD_PARTY_NOTICES.md) para ver las licencias, las revisiones fijadas y qué componentes se descargan.

Es un proyecto independiente. No está afiliado a Anthropic ni a ninguna otra empresa mencionada aquí.
