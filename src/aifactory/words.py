"""The fixed words of the reports in the founder's language. The program writes them in English. What the founder, an employee, the
evaluator or a web page wrote travels inside `translate="no"` (see `Said` and `said`) and is never touched.

Another language is one more table like `SPANISH`: exact texts, and rules for the ones that carry a figure or a name.
"""
from html import escape, unescape
import re

SPANISH = {
    # the first message of a project session
    'Your team is already working on your idea.': 'Tu equipo ya está trabajando en tu idea.',
    'Watch your company in 3D: copy this address into your browser.': 'Mira tu empresa en 3D: copia esta dirección en tu navegador.',
    'To watch your company in 3D, run this in another terminal:': 'Para ver tu empresa en 3D, escribe esto en otro terminal:',
    # headings of the project report
    # the quality department
    'Obligatory requirements': 'Requisitos obligatorios', 'Quality by dimension': 'Calidad por dimensión', 'Who reviewed': 'Quién ha revisado',
    'Improvements that do not block': 'Mejoras que no bloquean', 'Requirement': 'Requisito', 'Comes from': 'Procede de', 'Checked by': 'Se comprueba con', 'Proof': 'Prueba',
    'Dimension': 'Dimensión', 'Floor': 'Mínimo', 'Target': 'Objetivo', 'Standing': 'Situación', 'Reviewer': 'Revisor', 'Answer': 'Respuesta', 'no answer': 'sin respuesta',
    'the founder': 'quien lo pidió', 'your own criteria': 'tus criterios', 'professional practice': 'práctica profesional', 'a step in the tool': 'un paso en la herramienta',
    'a test': 'una prueba', 'a measurement': 'una medición', 'a picture': 'una imagen', 'reading it': 'lectura', 'met': 'cumplido', 'not met': 'incumplido', 'pending': 'pendiente',
    'below the floor': 'por debajo del mínimo', 'below the target': 'por debajo del objetivo', 'meets the target': 'cumple el objetivo', 'does not apply': 'no aplica',
    'Visual quality': 'Calidad visual', 'User experience': 'Experiencia de usuario', 'Originality': 'Originalidad', 'Performance': 'Rendimiento',
    'Maintainability': 'Mantenibilidad', 'Technology fit': 'Adecuación tecnológica', 'Coherence': 'Coherencia', 'Quality of deliverables': 'Calidad de los entregables',
    'Head of Quality': 'Dirección de Calidad', 'Functional QA Engineer': 'Pruebas funcionales', 'Visual Quality Reviewer': 'Revisión visual', 'UX Reviewer': 'Revisión de experiencia',
    'Technical Reviewer': 'Revisión técnica', 'Product Acceptance Reviewer': 'Aceptación de producto', 'Domain Expert Reviewer': 'Experto del sector',
    'Regression Tester': 'Pruebas de regresión', 'obligatory requirements met, professional target not reached': 'requisitos obligatorios cumplidos, objetivo profesional no alcanzado',
    'verification pending': 'verificación pendiente',
    'the obligatory requirements of this product were not written, so level 1 cannot be checked': 'no se escribieron los requisitos obligatorios de este producto, así que el nivel 1 no se puede comprobar',
    'the active profile cannot look at pictures nor read the whole product; switch to the opus profile to evaluate it': 'el perfil activo no puede ver imágenes ni leer el producto entero; cambia al perfil opus para evaluarlo',
    'nothing in this product can be photographed': 'en este producto no hay nada que fotografiar', 'nobody operates or looks at anything in this product': 'en este producto nadie maneja ni mira nada',
    'no tool here measures the speed of these files': 'aquí ninguna herramienta mide la velocidad de estos archivos', 'this product has no code': 'este producto no tiene código',
    'it needs pictures and none could be taken or looked at': 'necesita imágenes y no se pudo hacer o mirar ninguna',
    'it needs a measured number from a tool and there is none': 'necesita un número medido por una herramienta y no lo hay',
    'no step or test of it passed: a generated file does not prove that it works': 'ningún paso ni prueba suyo ha pasado: un archivo generado no demuestra que funcione',
    'the evidence given for the score does not exist': 'la prueba dada para la nota no existe', 'no reviewer scored it': 'ningún revisor la puntuó',
    'the obligatory requirements are met, the professional target was not reached': 'los requisitos obligatorios se cumplen, pero no se llega al objetivo profesional',
    'nobody judged it, so it is not accepted': 'nadie lo ha juzgado, así que no está aceptado',
    'The obligatory requirements are met, but the professional target is not reached, so this version is not accepted. You can pay for one more correction of only what is below it. In your own terminal:':
        'Los requisitos obligatorios se cumplen, pero no se llega al objetivo profesional, así que esta versión no está aceptada. Puedes pagar una corrección más, solo de lo que no llega. En tu propio terminal:',
    'The obligatory requirements are met, but the professional target is not reached, and it has no corrections left.':
        'Los requisitos obligatorios se cumplen, pero no se llega al objetivo profesional, y no le quedan correcciones.',
    'the evidence of this product is too long for the reviewer, even with its files cut': 'las pruebas de este producto son demasiado largas para el revisor, incluso recortando sus archivos',
    'Quality per iteration': 'Calidad por iteración', 'Iteration': 'Revisión', 'Strategy': 'Estrategia', 'Obligatory': 'Obligatorios', 'What was fixed': 'Qué se corrigió',
    'Still open': 'Qué sigue abierto', 'New skill': 'Skill nueva', 'delivered': 'entregada', 'kept': 'conservada', 'not kept': 'descartada', 'first build': 'primera construcción',
    'errors fixed': 'errores corregidos', 'correction by its author': 'corrección de su autor', 'training and correction': 'formación y corrección',
    'tool review and correction': 'revisión de la herramienta y corrección', 'more measured checks and correction': 'más comprobaciones medidas y corrección',
    'written again': 'escrito de nuevo', 'another employee': 'otro empleado', 'one more correction you asked for': 'una corrección más que pediste',
    'it was accepted': 'se aceptó', 'the maximum number of iterations was reached': 'se llegó al máximo de iteraciones', 'no untried strategy is left': 'no queda ninguna estrategia por probar',
    'nothing a correction can resolve': 'no queda nada que una corrección pueda resolver', 'improvement is turned off': 'la mejora está desactivada',
    'the review could not be completed': 'la revisión no se pudo completar', 'a correction could not be made': 'no se pudo hacer una corrección',
    'waiting for a correction to be written': 'a la espera de que se escriba una corrección',
    'the next strategy needs you: build or improve from your own terminal': 'la siguiente estrategia te necesita: construye o mejora desde tu propio terminal',
    'the reviewers accepted it, but only a build from your own terminal can confirm it': 'los revisores lo aceptaron, pero solo una construcción desde tu propio terminal puede confirmarlo',
    'Corrections that could not be written': 'Correcciones que no se pudieron escribir',
    'the plan that was sent for it cannot be made again': 'el plan que se envió no se puede volver a hacer',
    'its correction does not fit what one plan can carry': 'su corrección no cabe en lo que puede llevar un plan',
    'Your decision': 'Tu decisión', 'Prototype ready for your decision': 'Prototipo listo para tu decisión',
    'Every obligatory requirement is met with proof and every dimension reaches the floor. These are below the target:':
        'Todos los requisitos obligatorios se cumplen con prueba y todas las dimensiones llegan al mínimo. Estas quedan por debajo del objetivo:',
    'You accepted this version; the quality department had accepted it too.': 'Aceptaste esta versión; el departamento de calidad también la había aceptado.',
    'You accepted this version as a prototype.': 'Aceptaste esta versión como prototipo.',
    'Kept by the founder although the quality department did not consider it ready.': 'La conservas aunque el departamento de calidad no la consideró lista.',
    'That decision no longer applies: the delivered files changed afterwards.': 'Esa decisión ya no vale: los archivos entregados cambiaron después.',
    'What was open': 'Qué estaba abierto', 'Which': 'Cuál', 'requirement not met': 'requisito incumplido', 'requirement not verified': 'requisito sin verificar',
    'criterion not passed': 'criterio no superado', 'dimension below the floor': 'dimensión por debajo del mínimo', 'dimension not scored': 'dimensión sin puntuar',
    'Your decision: accept it as it is, improve it once more, or stop.': 'Tu decisión: aceptarlo como está, mejorarlo una vez más o parar.',
    'Accept it as it is:': 'Aceptarlo como está:', 'Improve it once more:': 'Mejorarlo una vez más:', 'Stop: run nothing else; the build stays as it is.': 'Parar: no ejecutes nada más; la construcción queda como está.',
    'accepted by you; the quality department had accepted it too': 'aceptado por ti; el departamento de calidad también lo había aceptado',
    'accepted by you as a prototype': 'aceptado por ti como prototipo',
    'kept by the founder although the quality department did not consider it ready': 'conservado por ti aunque el departamento de calidad no lo consideró listo',
    'The obligatory requirements are met, but the professional target is not reached: the end of this report says what you can do.':
        'Los requisitos obligatorios se cumplen, pero no se llega al objetivo profesional: el final de este informe dice qué puedes hacer.',
    'This version is built but not accepted. The way on is a smaller or different request.': 'Esta versión está construida, pero no aceptada. El camino es un encargo más pequeño o distinto.',
    'second correction with what was tried': 'segunda corrección con lo ya probado', 'Passed before and failed after': 'Pasaba antes y falló después',
    'Repaired after the correction': 'Reparado después de la corrección', 'after repair mixed': 'tras corregir, combinada con lo mejor',
    'the generation did not finish': 'la generación no terminó', 'the employees are not logged in': 'los empleados no han iniciado sesión',
    'the model client is not working': 'el programa del modelo no funciona', 'another generation of this project was running': 'había otra generación de este proyecto en marcha',
    'the file does not fit the small model': 'el archivo no cabe en el modelo pequeño', 'the local model is not available': 'el modelo local no está disponible', 'Created': 'Creado', 'Researched': 'Investigado', 'Planned; the work has not run yet': 'Planificado; el trabajo aún no se ha ejecutado',
    'Not built yet': 'Todavía sin construir', 'Venture': 'Proyecto', ', content digest': ', huella del contenido',
    'Skip to report': 'Ir al informe', 'Report sections': 'Secciones del informe', 'Status:': 'Estado:', 'Summary': 'Resumen', 'Idea:': 'Idea:',
    'What you have to decide': 'Lo que tienes que decidir', 'Build and checks': 'Construcción y comprobaciones',
    'Organisation and deliverables': 'Equipo y entregables', 'What was corrected before approval': 'Qué se corrigió antes de aprobar',
    'What the heads of department think': 'Qué opinan los jefes de departamento', 'Research sources': 'Fuentes de la investigación',
    'Local generation share': 'Trabajo local', 'Worker generation share': 'Trabajo de los empleados', 'Model usage': 'Consumo de modelos', 'Verification': 'Comprobación del plan', 'Product:': 'Producto:', 'Disciplines:': 'Disciplinas:',
    'Team': 'Equipo', 'Requested deliverables': 'Entregables pedidos', 'Tools that are not available': 'Herramientas que no hay aquí',
    'What this plan answers': 'Qué responde este plan',
    # what the founder's topics are called
    'customer': 'cliente', 'alternatives': 'alternativas', 'money': 'precio y costes', 'first-customers': 'primeros clientes', 'delivery': 'entrega y servicio',
    'rules': 'normas y seguridad',
    # table heads
    'Topic': 'Tema', 'Answered by': 'Quién lo responde', 'Employee': 'Empleado', 'Title': 'Puesto', 'Work': 'Trabajo', 'Deliverable': 'Entregable', 'Type': 'Tipo',
    'File': 'Archivo', 'Acceptance': 'Criterios', 'Can reach': 'Nivel que puede alcanzar', 'Tool': 'Herramienta', 'Needed for': 'Hace falta para',
    'Limitation': 'Límite', 'Look': 'Revisión', 'Corrected before it': 'Corregido antes', 'Function': 'Función', 'Visual': 'Aspecto', 'Experience': 'Experiencia',
    'Not accepted': 'No aceptado', 'Level': 'Nivel', 'Evidence or problems': 'Pruebas o problemas', 'Previous plan': 'Plan anterior',
    'What changed and why': 'Qué cambió y por qué', 'Department': 'Departamento', 'Head': 'Jefe', 'Model': 'Modelo', 'Weak points': 'Puntos débiles', 'ID': 'Id',
    'Source': 'Fuente', 'Excerpt': 'Extracto', 'Retrieval': 'Cómo se obtuvo', 'Task': 'Tarea', 'Harness': 'Área', 'State': 'Estado', 'Attempts': 'Intentos',
    'Repairs': 'Correcciones', 'Prompt': 'Entrada', 'Completion': 'Salida', 'Check': 'Comprobación', 'Result': 'Resultado', 'Detail': 'Detalle', 'What': 'Qué',
    'Before the correction': 'Antes de corregir', 'Final (0-5, 3 is accepted)': 'Final (0-5; se acepta desde 3)', 'Why': 'Por qué', 'Criterion': 'Criterio',
    'Verdict': 'Veredicto', 'Evidence': 'Prueba', 'Step': 'Paso', 'Measured': 'Medido', 'Native file': 'Archivo nativo', 'Size': 'Tamaño',
    'Program for': 'Programa para', 'Skill': 'Skill', 'What it teaches': 'Qué enseña', 'Where it was applied': 'Dónde se aplicó', 'Problem': 'Problema',
    'Problems': 'Problemas',
    # headings of the company report
    'Results': 'Resultados', 'Human Resources: people': 'Recursos Humanos: personas', 'Hiring, training and evaluations': 'Contratación, formación y evaluaciones',
    'Skills compared by GitHub stars': 'Skills comparadas por estrellas de GitHub', 'Technology and tools': 'Tecnología y herramientas',
    'Practical tests': 'Pruebas prácticas', 'Model usage of Human Resources': 'Consumo de modelos de Recursos Humanos', 'Organisation chart': 'Organigrama',
    'Employee inventory': 'Lista de empleados', 'Competencies and skills': 'Competencias y skills', 'Skills audit': 'Revisión de las skills',
    'Hiring recommendations': 'Recomendaciones de contratación', 'What is missing': 'Qué falta', 'Skills waiting for the founder': 'Skills que esperan tu decisión',
    'Tools of this machine': 'Herramientas de este equipo', 'Gaps': 'Huecos', 'Hired': 'Contratado', 'Competencies and skills ': 'Competencias y skills',
    'Samples': 'Muestras', 'Missing': 'Falta', 'Date': 'Fecha', 'Action': 'Acción', "Founder's words": 'Palabras del fundador', 'Candidate': 'Candidata',
    'Stars': 'Estrellas', 'Installs': 'Instalaciones', 'Commit': 'Commit', 'Licence': 'Licencia', 'Reason': 'Motivo', 'Option': 'Opción', 'Score': 'Nota',
    'Blockers': 'Bloqueos', 'Cost': 'Coste', 'Risks': 'Riesgos', 'Versions': 'Versiones', 'Checks here': 'Comprueba aquí', 'For': 'Para',
    'Input tokens': 'Tokens de entrada', 'Output tokens': 'Tokens de salida', 'Generations': 'Generaciones', 'Seconds': 'Segundos', 'Manager': 'Responsable',
    'Model / provider': 'Modelo y proveedor', 'Capability': 'Capacidad', 'Tools': 'Herramientas', 'Contract': 'Contrato', 'Quality': 'Calidad',
    'Escalation': 'A quién avisa', 'Responsibilities': 'Responsabilidades', 'Version': 'Versión', 'Practice': 'Práctica', 'Covers': 'Cubre',
    'Dependencies': 'Dependencias', 'Decision': 'Decisión', 'Claims / output': 'Afirmaciones o archivo', 'Source-backed': 'Con fuente',
    'Prompt / input': 'Entrada', 'Completion / output': 'Salida', 'Attempts / records': 'Intentos', 'Latency s': 'Segundos',
    # values
    'passed': 'superado', 'FAILED': 'NO superado', 'PASS': 'correcto', 'FAIL': 'FALLA', 'failed': 'no superado', 'None': 'Ninguno', 'none': 'ninguno', 'nothing': 'nada',
    'pass': 'cumple', 'fail': 'no cumple', 'no-evidence': 'sin prueba', 'function': 'función', 'visual': 'aspecto', 'experience': 'experiencia',
    'first pass': 'primera versión', 'after repair': 'tras corregir', 'accepted': 'aceptado', 'not accepted': 'no aceptado', 'not enough evidence': 'sin pruebas suficientes',
    'functionally-verified': 'funciona: comprobado en su herramienta', 'static-valid': 'estructura correcta', 'generated': 'escrito, con errores',
    'not built': 'sin construir', 'proposed': 'escrito', 'proposal-only': 'terminado', 'needs professional review': 'necesita revisión profesional', 'web research': 'investigación en la web',
    'fit for the job': 'apto para el puesto', 'in training': 'en formación', 'to be tried out': 'por probar', 'needs review': 'por revisar', 'replaced': 'sustituido',
    'fits': 'encaja', 'discarded': 'descartada', 'incompatible': 'incompatible', 'not admitted': 'no admitida', 'not read yet': 'sin leer', 'archived': 'archivada',
    'CHOSEN': 'ELEGIDA', 'needs the founder': 'necesita tu decisión', 'verified': 'comprobada', 'learned': 'aprendida', 'no skill yet': 'aún sin skill',
    'proven in its real tool': 'demostrada en su herramienta', 'judged on paper, nothing was run': 'juzgada sobre papel, no se ejecutó nada',
    'ready': 'lista', 'installable': 'instalable', 'blocked': 'bloqueada', 'absent': 'no está', 'completed': 'terminado', 'windows': 'Windows', 'linux': 'Linux',
    'direction': 'dirección', 'not collected': 'sin recoger', 'chosen by the founder': 'elegida por el fundador', 'sample': 'muestra', 'searches': 'búsquedas',
    'ranking': 'comparación', 'quality': 'evaluación', 'hire': 'contratar', 'train': 'formar', 'evaluation': 'evaluación', 'try': 'probar', 'replace': 'sustituir',
    'hired': 'contratado', 'kept': 'se conserva', 'senior': 'sénior', 'the values are not verified, only the structure': 'los valores no se han comprobado, solo la estructura',
    'the content is not verified, only the structure': 'el contenido no se ha comprobado, solo la estructura',
    'nothing is measured in it; the evaluator looks at its picture': 'no se mide nada en él; el evaluador mira su imagen',
    'visual quality is not judged automatically': 'el aspecto no se juzga automáticamente', 'no test deliverable covers it': 'ninguna prueba lo cubre',
    'its content is not verified': 'su contenido no se ha comprobado', 'inline scripts compiled in isolation': 'sus scripts se compilaron aislados',
    'not executed in a browser': 'no se abrió en un navegador', 'stopped and started again with the same data': 'se paró y arrancó de nuevo con los mismos datos',
    'the picture changed': 'la imagen cambió', 'the picture did not change': 'la imagen no cambió',
    'exported and not started here': 'exportado, sin arrancarlo aquí', 'completed, it started inside the isolation': 'terminado; arrancó dentro del aislamiento',
    'completed, exported and not started here': 'exportado, sin arrancarlo aquí',
    'every cited ID resolves to the idea or a recorded source': 'toda cita lleva a tu idea o a una fuente registrada',
    'source excerpts match their recorded SHA-256 and the planned artifacts': 'los extractos coinciden con lo que se registró',
    'every report section has at least two claims': 'cada apartado tiene al menos dos afirmaciones',
    'every deliverable fits its build prompt': 'cada entregable cabe en su encargo',
    'workflow-complete': 'trabajo terminado', 'departments-complete': 'departamentos completos', 'sections-populated': 'apartados con contenido',
    'citations-resolve': 'citas correctas', 'research-backed': 'apoyo en fuentes', 'source-integrity': 'fuentes intactas', 'founder-topics': 'temas del fundador',
    'deliverables-buildable': 'se puede construir',
    'the values and totals are not verified, only the structure': 'los valores y los totales no se han comprobado, solo la estructura',
    'functionally verified only through a code/js-tests deliverable': 'solo se comprueba que funciona si hay un archivo de pruebas de JavaScript',
    'functionally verified only through a code/python-tests deliverable': 'solo se comprueba que funciona si hay un archivo de pruebas de Python',
    'it was neither compiled nor run: the program of this language is not connected to the factory': 'no se compiló ni se ejecutó: la fábrica no tiene conectado el programa de este lenguaje',
    'no CAD program opens the drawing here': 'aquí ningún programa de CAD abre el dibujo', 'printability and a watertight surface are not checked': 'no se comprueba si se puede imprimir ni si la superficie es estanca',
    # whole sentences
    'What you want a plan to answer, and who answers it here. What is left for later says why.':
        'Lo que cualquier fundador espera de un plan y quién lo responde aquí. Lo que se deja para más adelante dice por qué.',
    'A qualified professional must review the results before any real use.': 'Un profesional cualificado debe revisar los resultados antes de usarlos de verdad.',
    'The Director did not request a professional review.': 'La Dirección no ha pedido una revisión profesional.',
    '"Can reach" is the most the checks of this machine can prove. An independent evaluator judges the acceptance criteria after the build.':
        'El nivel es lo máximo que pueden demostrar las comprobaciones de este equipo. Un evaluador independiente juzga los criterios después de construir.',
    'Verification did not pass, so there is nothing to approve. Nothing was built, executed or published.':
        'La comprobación del plan no ha pasado, así que no hay nada que aprobar. No se ha construido, ejecutado ni publicado nada.',
    'The results need professional review before any real use, whatever level they reach.':
        'Los resultados necesitan una revisión profesional antes de cualquier uso real, sea cual sea su nivel.',
    'Nothing was built, executed, published or purchased. If you agree with the plan, run this in your own terminal; it approves exactly this content:':
        'Todavía no se ha construido, ejecutado, publicado ni comprado nada. Si estás de acuerdo con el plan, ejecuta esto en tu propio terminal; aprueba exactamente este contenido:',
    'You approved this plan and it can be built now. In your own terminal:': 'Aprobaste este plan y ya se puede construir. En tu propio terminal:',
    'The evaluator accepted this version. Try it yourself and decide what comes next: showing it to real people, asking for a new version, or stopping here.':
        'El evaluador aceptó esta versión. Pruébala y decide qué sigue: enseñarla a personas reales, pedir una versión nueva o parar aquí.',
    'This version is built but not accepted; the section below says why. You can pay for one more correction of only what failed. In your own terminal:':
        'Esta versión está construida, pero no aceptada; el apartado siguiente dice por qué. Puedes pagar una corrección más, solo de lo que falló. En tu propio terminal:',
    'The build stopped before every file was made; its state above says where. You can ask again only for what is missing, in your own terminal:':
        'La construcción se paró antes de hacer todos los archivos; el estado de arriba dice dónde. Puedes pedir otra vez solo lo que falta, en tu propio terminal:',
    'This version is built but not accepted, and it has no corrections left. The way on is a smaller or different request.':
        'Esta versión está construida, pero no aceptada, y no le quedan correcciones. El camino es un encargo más pequeño o distinto.',
    'What the tool noticed': 'Qué observó la herramienta', 'How to see it': 'Cómo verlo', 'What was made is in this folder:': 'Lo que se ha hecho está en esta carpeta:',
    'From the file explorer of Windows:': 'Desde el explorador de archivos de Windows:',
    'Copy it to a computer with Windows and open it there. It is in:': 'Cópialo a un ordenador con Windows y ábrelo allí. Está en:', 'Start it on Linux. It is in:': 'Ejecútalo en Linux. Está en:', 'How to open it': 'Cómo abrirlo',
    'Start its server in that folder and open the address it prints:': 'Arranca su servidor en esa carpeta y abre la dirección que escribe:',
    'Start its server in that folder:': 'Arranca su servidor en esa carpeta:', 'Open it with your browser.': 'Ábrelo con tu navegador.',
    'Open it with OpenSCAD, or its .stl with any 3D viewer.': 'Ábrelo con OpenSCAD, o su .stl con cualquier visor 3D.', 'Open it with your browser. To print it, choose the real size (100%).': 'Ábrelo con tu navegador. Para imprimirlo, elige el tamaño real (100 %).', 'To read or look at:': 'Para leer o mirar:',
    'What is still open': 'Qué queda abierto', 'Not shown:': 'Sin demostrar:', 'Not accepted:': 'No aceptado:', 'Every file': 'Archivo por archivo',
    'What each level means. generated: the file exists. static-valid: its structure is correct, which does not say that it works. functionally-verified: its tests or steps passed in its real tool. Nothing was published, bought or deployed.':
        'Qué significa cada nivel. «Escrito»: el archivo existe. «Estructura correcta»: está bien formado, pero eso no dice que funcione. «Funciona»: pasó sus pruebas o sus pasos en su herramienta. Nada se ha publicado, comprado ni desplegado.',
    '(no work in this venture)': '(sin trabajo en este proyecto)', 'still missing:': 'todavía falta:', 'Where things stand': 'En qué punto está', 'Nobody has been hired or tried out in this project yet.': 'En este proyecto todavía no se ha contratado ni probado a nadie.',
    'a test in the real tool': 'una prueba en la herramienta real', 'the sample was only read: the program is not here': 'la muestra solo se leyó: el programa no está en este equipo',
    'the new file was longer than the limit': 'el archivo nuevo superaba el tamaño máximo', 'the new file did not have the size or the form that was agreed': 'el archivo nuevo no tenía el tamaño o la forma acordados', 'the answer was cut because it was too long': 'la respuesta se cortó por ser demasiado larga', 'nobody knows if it was written': 'no se sabe si llegó a escribirse',
    'the model has no quota left now': 'el modelo no tiene cuota ahora', 'the limit of this project was reached': 'se llegó al límite de este proyecto', 'the model took too long': 'el modelo tardó demasiado',
    'Publishing, deploying and spending are always your decision, and nothing of that has happened.':
        'Publicar, desplegar y gastar es siempre decisión tuya, y nada de eso ha ocurrido.',
    'Independent evaluation:': 'Evaluación independiente:', 'Build status:': 'Estado:',
    'Python checked that both fragments exist, word for word, in the skill and in the file.':
        'Python comprobó que los dos fragmentos existen, palabra por palabra, en la skill y en el archivo.',
    'Skills that can be seen in the work': 'Skills que se notan en el trabajo', 'What the first version failed': 'En qué falló la primera versión',
    'Nothing recorded yet.': 'Todavía no hay nada registrado.', 'Ready for founder review': 'Listo para que lo revises', 'Incomplete': 'Incompleto',
    'Approved by the founder; not built yet': 'Aprobado; todavía sin construir', 'Measured by the client that ran each generation; not an invoice.':
        'Medido por el cliente que hizo cada generación; no es una factura.',
    'Stars are those of the whole GitHub repository on the date shown; installs come from skills.sh and are another number. A result covers the searches listed, not everything that exists.':
        'Las estrellas son las del repositorio entero en GitHub en la fecha indicada; las instalaciones vienen de skills.sh y son otro número. El resultado cubre las búsquedas de la lista, no todo lo que existe.',
    'its files have a level only for these exact bytes': 'el nivel vale solo para estos archivos exactos',
    'the security policy blocks network requests, not navigation to another page': 'la política de seguridad bloquea la red, no abrir otra página',
    'the static policy is not a sandbox: review the code before running it elsewhere': 'revisa el código antes de ejecutarlo en otro sitio',
    'acceptance criteria are not checked automatically': 'los criterios no se comprueban automáticamente',
    'Python service with SQLite': 'Servicio Python con SQLite', 'skill-ready': 'con skill, sin muestra todavía', 'missing': 'falta', 'trained but not tried out': 'formado, sin probar todavía',
    'a practical test': 'una prueba práctica', 'an accepted sample': 'una muestra aceptada', 'installed by the factory': 'instalada por la fábrica',
    'build of Playwright': 'versión de Playwright', 'its licence conditions are accepted by the founder': 'sus condiciones de licencia las aceptas tú',
    'the Android SDK licence is accepted by the founder': 'la licencia del SDK de Android la aceptas tú',
    'it needs an Epic account and the acceptance of its licence by the founder': 'necesita una cuenta de Epic y que aceptes su licencia',
    'only the Hub launcher is installed, without any editor. An editor needs the founder to sign in, accept the Unity terms and download several GB':
        'solo está instalado el lanzador Hub, sin editor. El editor necesita que inicies sesión, aceptes las condiciones de Unity y descargues varios GB',
    'the repository has several skills with this name, so the one with these stars is ambiguous': 'el repositorio tiene varias skills con este nombre, así que es ambigua',
    'it has no real sign-in, so it only listens on this machine': 'no tiene acceso real con contraseña, así que solo atiende en este equipo',
    'execution: the files have errors or failed steps after one correction': 'los archivos tienen errores o pasos no superados tras una corrección',
    'execution: the files have errors or failed steps after being corrected': 'los archivos tienen errores o pasos no superados después de corregirlos',
    'Build blocked: verified isolation is not available, so no file was generated or executed': 'Construcción parada: aquí no hay aislamiento, así que no se escribió ni ejecutó ningún archivo',
    'Build paused': 'Construcción en pausa', 'Build stopped before every file was generated': 'La construcción se paró antes de escribir todos los archivos',
    'Not collected': 'Sin recoger', 'By department (worker models)': 'Por departamento', 'chosen': 'elegida', '; full report in report.html.': '. El informe completo está en report.html.',
    # skills of Human Resources: how far each got, comparisons and the audit of the company
    'in the task, not shown to be applied': 'en la tarea, sin demostrar que se aplicó', 'seen applied in the files': 'se ve aplicada en los archivos',
    'skill-ready': 'con skill, sin muestra todavía', 'With and without the skill': 'Con la skill y sin ella', 'better with the skill': 'mejor con la skill',
    'worse with the skill': 'peor con la skill', 'no difference': 'sin diferencia', 'inconclusive': 'no concluyente', 'with the skill': 'con la skill',
    'without the skill': 'sin la skill', 'Variant': 'Variante', 'Criteria passed': 'Criterios superados', 'Steps passed': 'Pasos superados', 'Scores': 'Notas',
    'Times seen applied': 'Veces que se ve aplicada', 'Tokens': 'Tokens', 'not done': 'sin hacer',
    'no check of difference and less than half a point': 'ninguna comprobación de diferencia y menos de medio punto',
    'the difference is larger than noise': 'la diferencia es mayor que el azar', 'the difference is within noise or the two measures disagree': 'la diferencia cabe en el azar o las dos medidas se contradicen',
    'a variant did not complete': 'una variante no terminó', 'the two variants were not measured on the same checks': 'las dos variantes no se midieron con las mismas comprobaciones',
    'the text of the skill was not where it should be, so this measures nothing': 'el texto de la skill no estaba donde debía, así que esto no mide nada',
    'the samples disagree': 'las muestras se contradicen', 'archived or disabled on GitHub': 'archivada o desactivada en GitHub',
    'skill': 'skill añadida', 'trial': 'prueba', 'rollback': 'vuelta a la versión anterior', 'remove': 'retirada de una skill', 'update': 'cambio de perfil', 'compare': 'comparación',
    'the sample was only read, at least in part: the program is not here': 'la muestra solo se leyó, al menos en parte: el programa no está en este equipo',
    'Identifiers': 'Identificadores', 'not given': 'no la recibió', 'its text did not reach the task': 'su texto no llegó a la tarea', 'running': 'en curso',
    'replaces': 'sustituye a', 'replaced by': 'sustituido por', 'no-evidence': 'sin pruebas', 'pass': 'cumple', 'fail': 'no cumple',
    'Each pair is the same practical sample made from nothing: once with the skill and once without its text. The evaluator was not told which was which. One pair is weak evidence.':
        'Cada pareja es la misma muestra práctica hecha desde cero: una vez con la skill y otra sin su texto. Al evaluador no se le dijo cuál era cuál. Una sola pareja es una prueba débil.',
    'cause': 'causa', 'waiting': 'en espera', 'Text check': 'Texto comprobado', 'unchanged since pinned': 'sin cambios desde que se fijó', 'gap': 'falta', 'none': 'ninguna',
    'Find the licence of the skills marked as not verifiable before relying on them commercially.':
        'Busca la licencia de las skills marcadas como no comprobables antes de usarlas comercialmente.',
    # staff
    'deterministic Python': 'el propio programa', 'review / direction': 'revisión y dirección', 'Factory Director': 'Dirección de la fábrica', 'Head of Startup': 'Jefatura de Startup', 'Head of Software': 'Jefatura de Software',
    'Head of Marketing': 'Jefatura de Marketing', 'Market Analyst': 'Análisis de mercado', 'Competitive Analyst': 'Análisis de la competencia',
    'Business Analyst': 'Análisis de negocio', 'Product Manager': 'Responsable de producto', 'Solution Architect': 'Arquitectura de software',
    'Software Architect': 'Arquitectura de software', 'QA Lead': 'Responsable de pruebas', 'Backend Developer': 'Desarrollo del servidor',
    'Frontend Developer': 'Desarrollo de la interfaz', 'Security Reviewer': 'Revisión de seguridad', 'DevOps Engineer': 'Operaciones',
    'Marketing Strategist': 'Estrategia de marketing', 'Launch Manager': 'Responsable de lanzamiento', 'SEO Specialist': 'Especialista en buscadores',
    'People Lead': 'Dirección de personas', 'Skills Scout': 'Búsqueda de skills', 'Tooling Architect': 'Tecnología y herramientas', 'Talent Evaluator': 'Evaluación',
}
# The fixed catalogue (config/company.json, the licences of the tools and what Human Resources writes by itself) is English by design;
# these are its Spanish words. A test walks the catalogue, so a new employee cannot bring English back.
SPANISH.update({
    'Turn the founder idea into a venture': 'Convertir la idea del fundador en un proyecto',
    'Research with Exa and record verbatim sources': 'Investigar con Exa y anotar las fuentes al pie de la letra',
    'Select employees for each venture': 'Elegir los empleados de cada proyecto',
    'Summarize results and relay founder decisions': 'Resumir los resultados y transmitir las decisiones del fundador',
    'Every source is verbatim and URL-linked': 'Cada fuente es literal y lleva su dirección',
    "No approval, spending or publication on the founder's behalf": 'No aprueba, gasta ni publica en nombre del fundador',
    'founder idea (natural language)': 'idea del fundador (en lenguaje natural)',
    'venture project + consolidated report': 'proyecto de la idea e informe conjunto',
    'Review Startup drafts against the sources': 'Revisar los borradores de Startup contra las fuentes',
    'Decide whether research is sufficient to plan': 'Decidir si la investigación basta para planificar',
    'Claims without a source are labelled as assumptions': 'Lo que no tiene fuente se marca como suposición',
    'venture CLI (read)': 'consulta de proyectos (solo lectura)',
    'venture CLI': 'orden de proyectos',
    'company CLI': 'orden de la empresa',
    'venture CLI (build gate)': 'orden de proyectos (paso de aprobación de la construcción)',
    'Startup drafts + evidence book': 'borradores de Startup y registro de pruebas',
    'review notes': 'notas de revisión',
    'Extract customer problem, users and demand signals from the sources': 'Sacar de las fuentes el problema del cliente, los usuarios y las señales de demanda',
    'At least one source-backed claim': 'Al menos una afirmación con fuente',
    'No invented figures': 'Sin cifras inventadas',
    'none (draft-only worker)': 'ninguna (solo redacta borradores)',
    'idea + up to 6 source excerpts': 'la idea y hasta 6 extractos de fuentes',
    'draft/v1 claims citing idea or source IDs': 'borrador de afirmaciones que citan la idea o sus fuentes',
    'Frame demand as jobs-to-be-done: who struggles, with what, and which source shows it. Never size a market without a cited figure.': 'Plantear la demanda como tareas por resolver: a quién le cuesta, qué le cuesta y qué fuente lo muestra. No calcular un mercado sin una cifra citada.',
    'Identify alternatives named in the sources and differentiation gaps': 'Identificar las alternativas que nombran las fuentes y los huecos para diferenciarse',
    'Every competitor is cited': 'Cada competidor está citado',
    'For each named alternative state what it already does and where the idea could differ; never name a competitor absent from the sources.': 'De cada alternativa, decir qué hace ya y en qué podría diferenciarse la idea; no nombrar competidores que no estén en las fuentes.',
    'Value proposition, segment, business model, risks and riskiest assumptions': 'Propuesta de valor, segmento, modelo de negocio, riesgos y suposiciones más arriesgadas',
    'Revenue model is either cited or labelled as an assumption': 'El modelo de ingresos está citado o marcado como suposición',
    'idea + sources + market and competition drafts': 'la idea, las fuentes y los borradores de mercado y competencia',
    'draft/v1 claims': 'borrador de afirmaciones',
    'Use lean-canvas fields (segment, problem, value, revenue, risks) and end with the riskiest assumption to test first.': 'Usar los campos del lienzo de negocio (segmento, problema, valor, ingresos, riesgos) y terminar con la suposición más arriesgada que probar primero.',
    'Define the smallest viable MVP with testable acceptance criteria': 'Definir el producto mínimo viable con criterios de aceptación comprobables',
    'Each requirement is testable': 'Cada requisito se puede comprobar',
    'idea + sources + business draft': 'la idea, las fuentes y el borrador de negocio',
    'draft/v1 requirements': 'borrador de requisitos',
    "Write user stories as 'As a ..., I want ..., so that ...' with one acceptance check each; list explicit out-of-scope items.": 'Escribir historias de usuario como «Como..., quiero..., para...», cada una con su comprobación; listar lo que queda fuera.',
    'Review the technical proposal': 'Revisar la propuesta técnica',
    'Own the gated MVP build transition': 'Responder del paso a la construcción, que requiere aprobación',
    'No generated code runs without verified isolation': 'Ningún código generado se ejecuta sin aislamiento comprobado',
    'requirements + technical proposal + founder approval': 'requisitos, propuesta técnica y aprobación del fundador',
    'build request or blocked decision': 'petición de construcción o decisión bloqueada',
    'Components, data model, integrations, stack options, effort and technical risks': 'Componentes, modelo de datos, integraciones, opciones técnicas, esfuerzo y riesgos técnicos',
    'MVP API contract (api_spec.json) for the approved build': 'Contrato de la interfaz de programación (api_spec.json) para la construcción aprobada',
    'Every component maps to a requirement': 'Cada componente responde a un requisito',
    'idea + requirements + technical proposal': 'la idea, los requisitos y la propuesta técnica',
    'draft/v1 proposal; file/v1 api_spec.json': 'borrador de propuesta y el archivo api_spec.json',
    'Map every component to a requirement; prefer the simplest stack; name each external dependency and its risk.': 'Ligar cada componente a un requisito; preferir la técnica más sencilla; nombrar cada dependencia externa y su riesgo.',
    'QA Engineer': 'Ingeniería de pruebas',
    'Milestones, functional test plan per requirement, isolation and security needs': 'Hitos, plan de pruebas por requisito y necesidades de aislamiento y seguridad',
    'Functional unit tests per requirement (test_domain.py)': 'Pruebas unitarias por requisito (test_domain.py)',
    'Each test names its requirement': 'Cada prueba nombra su requisito',
    'requirements + API spec': 'requisitos y contrato de la interfaz',
    'draft/v1 test plan; file/v1 test_domain.py': 'borrador del plan de pruebas y el archivo test_domain.py',
    'For each requirement give one happy-path and one failure test, naming the requirement it checks; assert exact values from the sample data.': 'Por cada requisito, una prueba del caso normal y otra del fallo, nombrando el requisito; comparar valores exactos de los datos de ejemplo.',
    'Pure domain logic for every API function (domain.py)': 'Lógica propia de cada función de la interfaz (domain.py)',
    'One bounded repair when isolated checks fail': 'Una única reparación cuando fallan las comprobaciones aisladas',
    'Passes static policy': 'Cumple la política de revisión del código',
    'Passes isolated unit and smoke checks': 'Supera las pruebas unitarias y de arranque en aislamiento',
    'none (file/v1 proposals only)': 'ninguna (solo propone archivos)',
    'API spec + requirements (+ failing checks for repair)': 'contrato de la interfaz y requisitos (y, para reparar, las pruebas que fallan)',
    'file/v1 domain.py': 'el archivo domain.py',
    'Implement exactly the API signatures; validate inputs; return plain JSON-serialisable values; no I/O.': 'Respetar exactamente las firmas de la interfaz; validar las entradas; devolver valores sencillos; sin entrada ni salida de datos.',
    'Self-contained single-page interface for the API (index.html)': 'Interfaz de una sola página que funciona por sí sola (index.html)',
    'No external URLs': 'Sin direcciones externas',
    'Passes smoke check and SEO audit': 'Supera la prueba de arranque y la revisión para buscadores',
    'API spec + idea': 'contrato de la interfaz y la idea',
    'file/v1 index.html': 'el archivo index.html',
    'One form per API function with labelled inputs; render results with textContent; accessible headings and lang.': 'Un formulario por función con campos rotulados; mostrar los resultados como texto; encabezados e idioma accesibles.',
    'Static policy review of every generated file before execution': 'Revisar cada archivo generado antes de ejecutarlo',
    'Flag risky front-end patterns': 'Señalar prácticas arriesgadas en la interfaz',
    'No forbidden imports, calls or external URLs': 'Sin importaciones, llamadas ni direcciones externas prohibidas',
    'static policy scan (Python AST)': 'revisión automática del código (Python)',
    'generated files': 'archivos generados',
    'security findings; high findings block execution': 'hallazgos de seguridad; los graves impiden la ejecución',
    'Assemble the MVP tree from approved files and the fixed host': 'Montar el producto con los archivos aprobados y el arranque fijo',
    'Run functional checks only inside verified Bubblewrap isolation': 'Ejecutar las pruebas solo dentro de un aislamiento comprobado',
    'Never executes generated code without a passing probe': 'Nunca ejecuta código generado sin comprobar antes el aislamiento',
    'Bubblewrap isolated runner': 'ejecutor aislado (Bubblewrap)',
    'build assembly (Python)': 'montaje del producto (Python)',
    'approved files + isolation probe': 'archivos aprobados y comprobación del aislamiento',
    'build/app and results.json': 'la aplicación montada y sus resultados',
    'Review marketing strategy and launch plan': 'Revisar la estrategia de marketing y el plan de lanzamiento',
    'Decide whether SEO is needed for a venture': 'Decidir si un proyecto necesita trabajo para buscadores',
    'No spending or publication proposed as done': 'No da por hecho ningún gasto ni publicación',
    'marketing drafts': 'borradores de marketing',
    'Positioning, key messages, channels and first content plan': 'Posicionamiento, mensajes clave, canales y primer plan de contenidos',
    'Channels fit the target segment': 'Los canales encajan con el segmento',
    'idea + sources + business and competition drafts': 'la idea, las fuentes y los borradores de negocio y competencia',
    'draft/v1 strategy': 'borrador de estrategia',
    "State positioning as 'For <segment> who <need>, <product> is <category> that <benefit>, unlike <alternative>'.": 'Enunciar el posicionamiento como «Para <segmento> que <necesidad>, <producto> es <categoría> que <beneficio>, a diferencia de <alternativa>».',
    'Pre-launch validation experiments, launch steps and success metrics': 'Experimentos antes del lanzamiento, pasos del lanzamiento y medidas de éxito',
    'Each experiment has a measurable metric': 'Cada experimento tiene una medida',
    'idea + strategy and requirements drafts': 'la idea y los borradores de estrategia y requisitos',
    'draft/v1 launch plan': 'borrador del plan de lanzamiento',
    'Each experiment states hypothesis, metric and pass threshold; no spending or publication.': 'Cada experimento dice su hipótesis, su medida y el umbral para darlo por bueno; sin gastar ni publicar.',
    'Search intents, keyword themes and MVP page structure from the sources': 'Intenciones de búsqueda, temas de palabras clave y estructura de la página según las fuentes',
    'On-page SEO audit of the built MVP page (deterministic local checks)': 'Revisión para buscadores de la página construida (comprobaciones locales)',
    'No search volume or ranking claimed without a source': 'No afirma volumen de búsquedas ni posiciones sin fuente',
    'none for drafts': 'ninguna para los borradores',
    'seo_audit (local deterministic checks)': 'revisión local para buscadores (seo_audit)',
    'idea + sources + marketing strategy draft': 'la idea, las fuentes y el borrador de la estrategia de marketing',
    'draft/v1 search plan': 'borrador del plan de búsquedas',
    'Classify intents as informational, commercial or transactional; map each to a page template; volumes stay null unless cited.': 'Clasificar cada intención como informativa, comercial o de compra; asignarle un tipo de página; sin volúmenes si no hay fuente.',
    'Turn requests into profiles, reuse and train before hiring, assign who answers for each task': 'Convertir peticiones en perfiles, aprovechar y formar antes de contratar, y decir quién responde de cada tarea',
    'Every competency can be tested in one sample': 'Cada competencia se puede probar en una muestra',
    'founder request and current team': 'petición del fundador y equipo actual',
    'profiles, samples and assignments': 'perfiles, muestras y reparto de tareas',
    'Search, compare and document skills per competency': 'Buscar, comparar y documentar skills para cada competencia',
    'Every verdict quotes the skill': 'Cada veredicto cita la skill',
    'candidates, options or samples prepared by Python': 'candidatas, opciones o muestras preparadas por el programa',
    'a verdict with evidence': 'un veredicto con pruebas',
    'Read the skill before its stars; quote the sentence that proves its depth.': 'Leer la skill antes de mirar sus estrellas; citar la frase que demuestra su profundidad.',
    'Compare platforms and verify the production chain': 'Comparar plataformas y comprobar la cadena de producción',
    'Every score has a checkable reason': 'Cada nota tiene un motivo comprobable',
    'Start from the destination of the product and treat a hard constraint as a blocker.': 'Partir del destino del producto y tratar una restricción dura como un impedimento.',
    'Evaluate reproducible samples and recommend training': 'Evaluar muestras repetibles y recomendar formación',
    'Every verdict points to a picture, a step or a file': 'Cada veredicto señala una captura, un paso o un archivo',
    'Look at the pictures first as a customer with five seconds, then at the measured steps.': 'Mirar primero las capturas como un cliente con cinco segundos y después los pasos medidos.',
    'Decide which reviewers a product needs and keep the review independent': 'Decidir qué revisores necesita un producto y mantener la revisión independiente',
    'No average hides a failed requirement': 'Ninguna media oculta un requisito incumplido',
    'requirements, verdicts and evidence': 'requisitos, veredictos y pruebas',
    'Check that every requested behaviour is proven by a step or a test': 'Comprobar que cada comportamiento pedido queda demostrado con un paso o una prueba',
    'Every verdict names a step or test': 'Cada veredicto nombra un paso o una prueba',
    'evidence selected by Python': 'pruebas elegidas por el programa',
    'Say pending when nothing was run, never met.': 'Decir «pendiente» cuando no se ha ejecutado nada, nunca «cumplido».',
    'Judge visual quality and originality from pictures': 'Juzgar la calidad visual y la originalidad con capturas',
    'Every visual score names a picture': 'Cada nota visual nombra una captura',
    'Judge only what a picture shows and name the picture.': 'Juzgar solo lo que muestra una captura y nombrarla.',
    'Judge whether a new user understands and controls the product': 'Juzgar si alguien nuevo entiende y maneja el producto',
    'Every observation names a step or a picture': 'Cada observación nombra un paso o una captura',
    'Follow the first use like somebody who never saw it.': 'Seguir el primer uso como alguien que no lo ha visto nunca.',
    'Judge technology fit, maintainability and measured performance': 'Juzgar si la técnica es adecuada, si se puede mantener y el rendimiento medido',
    'Every score names a fragment or a number': 'Cada nota nombra un fragmento o una cifra',
    'Score performance only from a number that a tool measured.': 'Puntuar el rendimiento solo con una cifra medida por una herramienta.',
    'Write the obligatory requirements and check each one with evidence': 'Escribir los requisitos obligatorios y comprobar cada uno con pruebas',
    'Every met requirement has checkable evidence': 'Cada requisito cumplido tiene una prueba comprobable',
    'Never weaken a requirement; an unproven one is pending.': 'No rebajar nunca un requisito; el que no está demostrado queda pendiente.',
    'Judge the whole product with the practice of its craft': 'Juzgar el producto entero según las prácticas de su oficio',
    'Every finding names a file and a fragment': 'Cada hallazgo nombra un archivo y un fragmento',
    'Ask what a senior professional of the craft would refuse to sign.': 'Preguntarse qué se negaría a firmar un profesional sénior del oficio.',
    'Compare inspections and report what stopped working': 'Comparar las inspecciones y contar qué ha dejado de funcionar',
    'Every regression names what passed before': 'Cada retroceso nombra lo que antes funcionaba',
    'Trust two recorded results, never memory.': 'Fiarse de dos resultados anotados, nunca de la memoria.',
    'Startup': 'Startup',
    'Turn the idea and the research into a validated problem, alternatives and business case': 'Convertir la idea y la investigación en un problema comprobado, alternativas y un caso de negocio',
    'Define the smallest product scope': 'Definir el alcance mínimo del producto',
    'market research': 'investigación de mercado',
    'competitive analysis': 'análisis de la competencia',
    'business modelling': 'modelo de negocio',
    'product requirements': 'requisitos del producto',
    'Founder idea': 'Idea del fundador',
    'Recorded research sources': 'Fuentes de investigación anotadas',
    'Market, competition, business and requirement drafts': 'Borradores de mercado, competencia, negocio y requisitos',
    'Every market fact cites a recorded source': 'Cada dato de mercado cita una fuente anotada',
    'Requirements are testable': 'Los requisitos se pueden comprobar',
    'Software': 'Software',
    'Design, build and test digital products from approved requirements': 'Diseñar, construir y probar productos digitales a partir de requisitos aprobados',
    'software architecture': 'arquitectura de software',
    'backend and frontend development': 'desarrollo del servidor y de la interfaz',
    'quality assurance': 'control de calidad',
    'security review': 'revisión de seguridad',
    'isolated execution': 'ejecución aislada',
    'startup': 'startup',
    'Approved requirements': 'Requisitos aprobados',
    'Technical constraints': 'Restricciones técnicas',
    'Technical proposal': 'Propuesta técnica',
    'Source files': 'Archivos de código',
    'Tests and isolated results': 'Pruebas y sus resultados en aislamiento',
    'Generated code runs only in verified isolation': 'El código generado solo se ejecuta en un aislamiento comprobado',
    'Functional claims come from executed tests': 'Lo que se afirma que funciona sale de pruebas ejecutadas',
    'Marketing': 'Marketing',
    'Define positioning, channels, content and launch experiments': 'Definir posicionamiento, canales, contenidos y experimentos de lanzamiento',
    'positioning': 'posicionamiento',
    'content planning': 'plan de contenidos',
    'launch planning': 'plan de lanzamiento',
    'search optimisation': 'optimización para buscadores',
    'Business and competition drafts': 'Borradores de negocio y competencia',
    'Requirements': 'Requisitos',
    'Marketing strategy, launch plan and optional search plan': 'Estrategia de marketing, plan de lanzamiento y, si hace falta, plan de búsquedas',
    'Nothing is published or paid for': 'No se publica ni se paga nada',
    'Human Resources': 'Recursos Humanos',
    'Find what the team cannot do yet and hire, train or replace specialists': 'Detectar lo que el equipo aún no sabe hacer y contratar, formar o sustituir especialistas',
    'Compare published skills by real stars and fit': 'Comparar skills publicadas por sus estrellas reales y su encaje',
    'Choose and verify the tools of each product': 'Elegir y comprobar las herramientas de cada producto',
    'Evaluate real samples independently of their author': 'Evaluar muestras reales sin depender de su autor',
    'talent selection': 'selección de personas',
    'skill research': 'búsqueda de skills',
    'technology selection': 'elección de tecnología',
    'independent evaluation': 'evaluación independiente',
    'Founder request in plain language': 'Petición del fundador en lenguaje corriente',
    'Current team and its verified competencies': 'Equipo actual y sus competencias comprobadas',
    'State of this machine': 'Estado de este equipo informático',
    'Profiles, skill rankings and platform decisions': 'Perfiles, comparaciones de skills y decisiones de plataforma',
    'Evaluated samples with pictures and measured steps': 'Muestras evaluadas con capturas y pasos medidos',
    'Every skill has its stars, date, commit and reason': 'Cada skill tiene sus estrellas, fecha, versión exacta y motivo',
    'No author evaluates their own work': 'Nadie evalúa su propio trabajo',
    'A sample qualifies the sample only': 'Una muestra solo acredita la muestra',
    'Write the obligatory requirements of a product before it is built': 'Escribir los requisitos obligatorios de un producto antes de construirlo',
    'Judge the product independently, with evidence, dimension by dimension': 'Juzgar el producto de forma independiente, con pruebas y aspecto por aspecto',
    'acceptance testing': 'pruebas de aceptación',
    'visual and experience review': 'revisión visual y de uso',
    'technical review': 'revisión técnica',
    'domain review': 'revisión del oficio',
    'regression testing': 'pruebas de que nada se ha estropeado',
    'The sentence of the founder and their criteria': 'La frase del fundador y sus criterios',
    'Delivered files, pictures and measured steps': 'Archivos entregados, capturas y pasos medidos',
    'Verdicts and scores with their evidence': 'Veredictos y notas con sus pruebas',
    'A verdict without evidence is pending': 'Un veredicto sin pruebas queda pendiente',
    'No average hides a low dimension': 'Ninguna media oculta un aspecto flojo',
    'MIT (LICENSE read at pinned commit; copy in config/skills/seo-methods)': 'MIT (licencia leída en la versión fijada; copia en config/skills/seo-methods)',
    'unknown': 'sin datos',
    'commit f599db7b1f4dbc3208ae0991792fc4b52181290a (2026-12-16, signature verified by GitHub)': 'versión f599db7b1f4dbc3208ae0991792fc4b52181290a (2026-12-16, firma comprobada por GitHub)',
    '1.0.0': '1.0.0',
    'partial': 'en parte',
    'selective-integration: intent classification, null-volume rule, hub-and-spoke and the deterministic seo-page checks reimplemented locally (seo_audit.py, local/seo-methods). Plugin, scripts, hooks, paid data and seo-publish not installed.': 'integración parcial: la clasificación de intenciones, la regla de no inventar volúmenes, la estructura de páginas y las comprobaciones de cada página se han rehecho aquí (seo_audit.py, local/seo-methods). No se instalan el complemento, sus programas, los datos de pago ni la publicación.',
    'reject for now: unknown license and no review.': 'rechazada por ahora: licencia desconocida y sin revisar.',
    'technical site audits': 'auditorías técnicas de sitios web',
    'schema markup': 'datos estructurados',
    'Core Web Vitals': 'medidas de velocidad y estabilidad de la página',
    'GEO / AI Overviews': 'visibilidad en respuestas de inteligencia artificial',
    'sitemaps': 'mapas del sitio',
    'local SEO': 'posicionamiento local',
    'pre-commit SEO regression check on git changes': 'comprobación para buscadores antes de guardar cambios',
    'Python 3.11-3.14 virtualenv': 'entorno de Python 3.11 a 3.14',
    'Node.js hooks': 'automatismos de Node.js',
    'Playwright Chromium': 'navegador Chromium para pruebas',
    'optional paid DataForSEO and Google API credentials': 'credenciales de pago de DataForSEO y Google, opcionales',
    'Fetches live websites and runs on the Director host, not on Qwen4': 'Descarga sitios reales y se ejecuta en el equipo de la Dirección, no en el modelo local',
    'seo-publish creates git branches and pull requests (publication)': 'la publicación crea ramas y peticiones de cambios',
    'Installs a browser and hook scripts': 'Instala un navegador y programas automáticos',
    'Unreviewed listing': 'Ficha sin revisar',
    'Crawls routes': 'Recorre las rutas del sitio',
    'GPL-2.0 (the tool, not the models)': 'GPL-2.0 (la herramienta, no los modelos)',
    'GPL-3.0 (the tool, not the models)': 'GPL-3.0 (la herramienta, no los modelos)',
    'proprietary, revenue limits': 'de pago según ingresos',
    'proprietary, royalties': 'con licencia propia y regalías',
    'proprietary (Community: conditions)': 'con licencia propia (la edición Community tiene condiciones)',
    'Apache-2.0 (SDK: own terms)': 'Apache-2.0 (el SDK tiene sus propias condiciones)',
    'it needs a Unity account and the acceptance of its licence by the founder': 'necesita una cuenta de Unity y que aceptes su licencia',
    'department drafts and deliverables': 'borradores y entregables del departamento',
    'Every decision names its evidence': 'Cada decisión nombra sus pruebas',
    'idea, approved decisions, dependencies and the text of their skills': 'la idea, las decisiones aprobadas, lo que depende y el texto de sus skills',
    'drafts and files': 'borradores y archivos',
    'idea, selected sources, approved dependencies and a method brief': 'la idea, fuentes elegidas, lo aprobado de lo que depende y un resumen del método',
    'draft/v1': 'borrador',
    'file/v1': 'archivo',
    'draft/v1 and file/v1': 'borrador y archivo',
    'Accepted by the independent evaluator on real evidence': 'Aceptado por el evaluador independiente con pruebas reales',
    'Approved decisions and drafts': 'Decisiones y borradores aprobados',
    'The independent evaluator accepts the result': 'El evaluador independiente acepta el resultado',
    'software': 'software',
    'marketing': 'marketing',
    'hr': 'recursos humanos',
})



def _part(text):
    """A piece of a sentence that a rule has taken apart: exact words, or the rules that never take anything apart themselves."""
    def one(piece):
        if piece in SPANISH:
            return SPANISH[piece]
        for pattern, put in SPANISH_RULES:
            hit = pattern.fullmatch(piece) if isinstance(put, str) or put is _files else None
            if hit:
                return put(hit) if callable(put) else hit.expand(put)
        return piece
    return '; '.join(map(one, text.split('; ')))


def _files(found):
    """'3 of 4 files generated: 2 verified in their real tool' and so on."""
    out = (found[3] or '').replace('verified in their real tool', 'comprobados en su herramienta').replace('checked only in structure', 'comprobados solo por su estructura')
    out = out.replace('with failed checks', 'con errores').replace('functionally-verified', 'comprobados en su herramienta').replace('static-valid', 'comprobados solo por su estructura')
    return f'{found[1]}{f" de {found[2]}" if found[2] else ""} archivos hechos{out}'


SPANISH_RULES = [(re.compile(pattern), text) for pattern, text in (
    (r'(.+) — organisation report', r'\1: informe de la empresa'),
    (r'backed by 1 completed pair of (\d+)', r'respaldado con 1 pareja completa de \1'), (r'backed by (\d+) completed pairs of (\d+)', r'respaldado con \1 parejas completas de \2'),
    (r'sample (\d+)', r'muestra \1'), (r'Deliver finished work as (.+)', r'Entregar trabajo terminado como \1'), (r'Review the work of (.+)', r'Revisar el trabajo de \1'),
    (r'Work of (.+)', r'Trabajo de \1'),
    (r'((?:depth [\d.]+ of 5|a general guide, not specialised|no real quote)(?:, (?:a general guide, not specialised|no real quote))*): (.+)', lambda m: ', '.join(
        {'a general guide, not specialised': 'guía general, no especializada', 'no real quote': 'sin una cita real'}.get(x) or x.replace('depth', 'profundidad').replace(' of ', ' de ')
        for x in re.findall(r'depth [\d.]+ of 5|a general guide, not specialised|no real quote', m[1])) + f': {m[2]}'),
    (r'competency: it works but the evaluator does not accept its quality yet; try again \(it improves the same files\), train or narrow the profile(?:\. Besides, no step or picture shows: (.+)\. Add one that provokes it)?',
     lambda m: 'funciona, pero el evaluador todavía no acepta su calidad; vuelve a probar (mejora los mismos archivos), forma al empleado o acota el perfil'
     + (f'. Además, ningún paso ni captura muestra: {m[1]}. Añade uno que lo provoque' if m[1] else '')),
    (r'criterion: some criteria cannot be judged from the evidence; write them so that a picture, a step or a file shows them',
     'algunos criterios no se pueden juzgar con lo que hay; escríbelos de modo que una captura, un paso o un archivo los muestre'),
    (r'execution: the work stopped at (.+?) \((.+?)\); nothing about its quality is known\. Try again', r'el trabajo se paró en \1 (\2); no se sabe nada de su calidad. Vuelve a probar'),
    (r'tool: (.+)', r'herramienta: \1'), (r'waiting: (.+)', r'en espera: \1'),
    (r'Installed SKILL\.md files — repository (\d+), agents (\d+), user (\d+), plugins (\d+)\. Assigned to employees: (\d+), unchanged since pinned: (\d+)\.',
     r'Archivos SKILL.md instalados: repositorio \1, agentes \2, usuario \3, complementos \4. Asignadas a empleados: \5, sin cambios desde que se fijaron: \6.'),
    (r'Uncovered workflow capabilities: (.+)\.', lambda m: f'Funciones sin cubrir: {"ninguna" if m[1] == "none" else m[1]}.'),
    (r'(.+): no verified skill assigned', r'\1: sin ninguna skill comprobada'), (r'(.+): license not verifiable from a local copy', r'\1: la licencia no se puede comprobar con la copia local'),
    (r'(.+): no employee; hire only when a venture needs it \(not required for v1\)\.', r'\1: sin empleado; se contratará solo si un proyecto lo necesita.'),
    (r'The plan rests on (\d+) recorded sources\. Sentences marked \[e1\], \[e2\]\.\.\. cite one of them; the ones marked \[idea\] come from your own idea and are assumptions to test\. Checks of the plan: all passed\.',
     r'El plan se apoya en \1 fuentes registradas. Las frases con [e1], [e2]... citan una de ellas; las que llevan [idea] salen de tu propia idea y son suposiciones por comprobar. Comprobaciones del plan: todas correctas.'),
    (r'The plan rests on (\d+) recorded sources\..*FAILED.*', r'El plan se apoya en \1 fuentes registradas. Alguna comprobación del plan HA FALLADO; mira «Comprobación del plan».'),
    (r'(\d+)(?: of (\d+))? files generated(: [^;]+)?', _files),
    (r'(.+) \(stopped at (.+?): (.+)\)', lambda m: f'{_part(m[1])} (parado en {m[2]}: {SPANISH.get(m[3], m[3])})'),
    (r'First screen — real capture', 'Primera pantalla: captura real'),
    (r'(fit for the job|needs review|in training|to be tried out|proposed|replaced)\. (.+)', lambda m: f'{SPANISH[m[1]]}. ' + _part(m[2])),
    (r'accepted by the independent evaluator', 'aceptado por el evaluador independiente'),
    (r'the independent evaluator did not accept the result', 'el evaluador independiente no aceptó el resultado'),
    (r'the evaluator rejected nothing, but some criteria could not be judged here', 'el evaluador no rechazó nada, pero algunos criterios no se pudieron juzgar aquí'),
    (r'needs professional review before any real use', 'necesita revisión profesional antes de cualquier uso real'),
    (r'tests failed', 'las pruebas fallaron'), (r'build paused', 'construcción en pausa'),
    (r'tests not run because verified isolation is not available', 'las pruebas no se ejecutaron porque aquí no hay aislamiento'),
    (r'one correction was refused and the previous version of the file stays: (.+?) \((.+)\)', lambda m: f'una corrección se rechazó y sigue la versión anterior de {m[1]} ({SPANISH.get(m[2], m[2])})'),
    (r'(accepted|not accepted|not enough evidence|not done) by another employee, who did not make it \((.+?)\)\.( .+?)??( These exact files:)?', lambda m: {
        'accepted': 'aceptado', 'not accepted': 'no aceptado', 'not enough evidence': 'sin pruebas suficientes'}.get(m[1], 'sin hacer')
        + f' por otro empleado, que no lo hizo ({m[2]}).' + (m[3] or '') + (' Estos archivos exactos:' if m[4] else '')),
    (r'(\d+) steps passed in (.+)', r'\1 pasos superados en \2'), (r'(\d+) tests passed in isolation', r'\1 pruebas superadas en aislamiento'),
    (r'verified by (.+)', r'comprobado por \1'), (r'opened in (.+) without errors', r'se abrió en \1 sin errores'),
    (r'(.+) is embedded as tested', r'\1 va dentro, tal como se probó'), (r'step "(.+?)" failed: (.+)', r'el paso «\1» falló: \2'),
    (r'(.+) \(expected: ([a-z-]+)\)', r'\1 (se esperaba: \2)'), (r'after round (\d+)', r'tras la corrección \1'),
    (r'(\d+)/(\d+) worker tasks proposed', r'\1 de \2 borradores escritos'), (r'workflow state .+', 'terminado'),
    (r'(\d+) of (\d+) met, (\d+) not met, (\d+) pending\.', r'\1 de \2 cumplidos, \3 incumplidos, \4 pendientes.'),
    (r'prototype ready for your decision: the obligatory requirements are met, the professional target was not reached in (.+)',
     lambda m: 'prototipo listo para tu decisión: los requisitos obligatorios se cumplen, no se llega al objetivo profesional en ' + ', '.join(SPANISH.get(n, n) for n in m[1].split(', '))),
    (r'after round (\d+) mixed', r'tras la corrección \1, combinada con lo mejor'),
    (r'Why the improvement ended: (.+)', lambda m: 'Por qué terminó la mejora: ' + SPANISH.get(m[1], m[1])), (r'after round (\d+)', r'tras la corrección \1'),
    (r'(.+) at ([\d.]+) of 5, the target is (\d+)', lambda m: f'{SPANISH.get(m[1], m[1])}: {m[2]} de 5, el objetivo es {m[3]}'),
    (r'(\d+) departments of this organisation', r'\1 departamentos en este equipo'), (r'every planned draft is required', 'hacen falta todos los borradores'),
    (r'(\d+) claims cite external sources', r'\1 afirmaciones citan fuentes'), (r'(\d+)/(\d+) sources cited', r'\1 de \2 fuentes citadas'),
    (r'(\d+) of (\d+) topics answered', r'\1 de \2 temas respondidos'), (r'left for later, with a reason: (.+)', r'para más adelante, con su motivo: \1'),
    (r'(.+) \(no work in this venture\)', lambda m: SPANISH.get(m[1], m[1]) + ' (sin trabajo en este proyecto)'), (r'Head of (.+)', r'Jefatura de \1'),
    (r'(Team of this venture|Assigned tasks|Quality control) — (.+)', lambda m: {'Team of this venture': 'Equipo de este proyecto', 'Assigned tasks': f'Tareas repartidas: {m[2]}'}.get(m[1], 'Control de calidad')),
    (r'(.+) — real capture', r'\1: captura real'), (r'(\d+) candidates', r'\1 candidatas'), (r'ranking complete', 'comparación completa'),
    (r'ranking INCOMPLETE: some GitHub data is missing', 'comparación INCOMPLETA: faltan datos de GitHub'), (r'searches: (.+)', r'búsquedas: \1'),
    (r'no winner \((.+)\)', 'ninguna elegida'), (r'(· )?files in', lambda m: (m[1] or '') + 'archivos en'), (r'cause: (.+)', r'causa: \1'), (r'chosen', 'elegida'),
    (r'needs the founder\'s review: (.+)', r'necesita tu revisión: \1'), (r'refused by the security policy: (.+)', r'rechazada por la política de seguridad: \1'),
    (r'Python service with SQLite (.+)', r'Servicio Python con SQLite \1'), (r'about (\d+) frames per second while the steps were played, drawn by the processor without a graphics card',
     r'unos \1 fotogramas por segundo durante los pasos, dibujados por el procesador, sin tarjeta gráfica'),
    (r'(.+): the page loaded itself again while it was used, and what was written in it may be lost', r'\1: la página se recargó sola mientras se usaba, y lo escrito en ella puede perderse'),
    (r'(.+): the page is wider than a phone screen', r'\1: la página es más ancha que la pantalla de un móvil'),
    (r'(.+): (\d+) controls have no accessible name', r'\1: \2 controles no tienen nombre accesible'), (r'(.+): (\d+) images have no alternative text', r'\1: \2 imágenes sin texto alternativo'),
    (r'(.+): the same steps on a phone, from the beginning: these did not pass there, look at its pictures: (.+)', r'\1: en un móvil no se superan estos pasos: \2'),
    (r'To repeat the checks of (.+):', r'Para repetir las comprobaciones de \1:'), (r'to use it: (.+)', r'para usarlo: \1'), (r'with ([\d,]+★)', r'con \1'), (r'(PASS|FAIL) — (.+)', lambda m: f'{SPANISH[m[1]]}: ' + _part(m[2])),
    (r'it could not be downloaded \((.+)\)', r'no se pudo descargar (\1)'), (r'(\d+) MB from (.+)', r'\1 MB desde \2'), (r'(.+) is absent on this machine', r'\1 no está en este equipo'),
    (r'(\d+) steps passed in Python service with SQLite (.+)', r'\1 pasos superados en el servicio Python con SQLite \2'),
    (r'\(worker completion tokens ÷ worker \+ Director output tokens\): (.+?)\. Director rows are .*', lambda m: 'parte de los tokens de salida que escribieron los empleados: ' + ('sin medir' if 'not measured' in m[1] else m[1]) + '. No es una factura y no cuenta la caché.'),
    (r'by its name: (.+)', r'por su nombre: \1'),
    (r'(.+): (\d+) departments, (\d+) staff \(1 Director, (\d+) heads, (\d+) specialists\)\..*',
     r'\1: \2 departamentos y \3 personas (1 Director, \4 jefaturas y \5 especialistas).'),
    (r'Worker: (.+) \(.+?\)\. Prompt tokens (\d+), completion (\d+), .*', r'Trabajo de los empleados con \1: \2 tokens de entrada y \3 de salida. No incluye al Director.'),
    (r'For (.+)\. Decision:', r'Para \1. Decisión:'), (r'Venture stage (.+), verification (.+); full report in report\.html\.', r'El informe completo está en report.html.'),
)]
# sentences with a semicolon or a dot of their own: they are read whole before the text is taken as a list
SPANISH.update({pattern.pattern: text for pattern, text in SPANISH_RULES if isinstance(text, str) and re.fullmatch(r"[\w ,:'-]+", pattern.pattern)})
_WHOLE = {pattern for pattern, _ in SPANISH_RULES if len(pattern.pattern) > 80 or '; ' in pattern.pattern}
LANGUAGES = {'es': (SPANISH, SPANISH_RULES)}
_NAMES = {'es': ('spanish', 'español', 'espanol', 'castellano', 'castilian')}
_COMMON = {'es': frozenset('que una para con los las del por quiero crear contrata busca necesito nuestra skill esta proyecto'.split())}


def code(language=None, sample=''):
    """'es' when the founder's language is Spanish, or when their own words are; otherwise 'en'."""
    name = ' '.join(str(language or '').lower().split())
    if name:
        return next((key for key, names in _NAMES.items() if any(name.startswith(n) for n in names)), 'en')
    said = re.findall(r'\w+', sample.lower())
    return next((key for key, common in _COMMON.items() if len(common & set(said)) >= 2), 'en')


# A table is read by rows on a computer; on a phone every row becomes a card with the name of each column over its value.
CARDS = '''
td, th { overflow-wrap: break-word; } td p { margin: 0 0 .35rem; } td { min-width: 6.5rem; } code { overflow-wrap: anywhere; }
@media (max-width: 46rem) {
  .table-wrap { overflow-x: visible; }
  table, tbody, tr, td { display: block; min-width: 0; }
  thead { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); }
  tr { margin-block: 0 .9rem; border: 1px solid var(--edge); border-radius: .5rem; }
  td { border: 0; padding: .35rem .7rem; overflow-wrap: break-word; }
  td::before { content: attr(data-label); display: block; font-size: .85rem; font-weight: 600; opacity: .75; }
}'''


def _label(table):
    names = [' '.join(re.sub(r'<[^>]+>', '', name).split()) for name in re.findall(r'<th[^>]*>(.*?)</th>', table.partition('</thead>')[0], re.S)]

    def row(found):
        cells = iter(names)
        return re.sub(r'<td( translate="no")?>', lambda kind: f'<td{kind[1] or ""} data-label="{next(cells, "")}">', found[0])
    return re.sub(r'<tr.*?</tr>', row, table, flags=re.S)


# Criteria that the program adds to the ones of the Director. They are whole sentences of its own, so they are said in the language of the
# founder also inside the verdict of somebody.
CRITERIA = {'es': {
    'who needs it first, what they do today and why they would change': 'quién lo necesita primero, qué hace hoy y por qué cambiaría',
    'at least three alternatives that exist, by name, each with its source and what it lacks': 'al menos tres alternativas que existen, por su nombre, cada una con su fuente y lo que le falta',
    'a price or funding hypothesis and what one unit or one month costs, in ranges; every figure cites a source or says it is an assumption':
        'una hipótesis de precio o de financiación y lo que cuesta una unidad o un mes, en rangos; cada cifra cita una fuente o dice que es una suposición',
    'the first channel, and one experiment with its duration and the number that decides': 'el primer canal y un experimento con su duración y el número que decide',
    'how it reaches its users and keeps working: making, packing, shipping and returns of an object; hosting, monitoring and support of a program or model':
        'cómo llega a sus usuarios y sigue funcionando: fabricación, embalaje, envío y devoluciones de un objeto; alojamiento, vigilancia y soporte de un programa o un modelo',
    'the laws, licences, safety and personal data that apply, which professional has to look at them, and if the name of the product was checked':
        'las leyes, licencias, seguridad y datos personales que se aplican, qué profesional tiene que revisarlos y si se ha comprobado el nombre del producto',
    'the laws, licences, safety and personal data that apply, and which professional has to look at them':
        'las leyes, licencias, seguridad y datos personales que se aplican y qué profesional tiene que revisarlos'}}
# Sentences of the quality department that travel next to words of somebody, so they are replaced wherever they are.
QUALITY = {'es': {'Every source it cites is a recorded one.': 'Toda fuente que cita está registrada.', 'What passed before still passes: ': 'Lo que antes pasaba sigue pasando: '}}
AGREE = {'es': 'Los archivos coinciden entre sí y con sus fuentes: las mismas cifras, medidas, nombres y promesas en todos los sitios donde se repiten.'}


def finish(html, lang):
    """A report ready to be read: its fixed words in `lang` and tables that also fit a phone."""
    from .assessment import AGREE as agree
    for english, own in ({f'It states {text}.': f'Dice {said}.' for text, said in CRITERIA.get(lang, {}).items()} | ({agree: AGREE[lang]} if lang in AGREE else {}) | QUALITY.get(lang, {})).items():
        html = html.replace(escape(english), escape(own))
    return re.sub(r'<table>.*?</table>', lambda found: _label(found[0]), translate(html, lang), flags=re.S)


class Said(str):
    """A cell with words of somebody, which the report repeats as they are."""


def cell(value):
    """One escaped table cell."""
    return f'<td translate="no">{escape(value)}</td>' if isinstance(value, Said) else f'<td>{escape(str(value))}</td>'


def title(text):
    """A job title: the ones of the permanent staff are fixed words; the ones that somebody wrote for a project are theirs."""
    return text if text in SPANISH or text.startswith('Head of ') else Said(text)


def said(html):
    """Words of somebody inside a page, already escaped."""
    return f'<span translate="no">{html}</span>'


def _say(text, table, rules, depth=0):
    if text in table:
        return table[text]
    for pattern, put in rules if depth == 0 else ():
        if pattern in _WHOLE and (hit := pattern.fullmatch(text)):
            return put(hit) if callable(put) else hit.expand(put)
    if depth == 0 and text[:2] in (': ', '· '):
        return text[:2] + _say(text[2:], table, rules, depth + 1)
    if depth < 3:
        for mark in (' · ', ': ', '; ', ', '):  # a known sentence after a colon may have its own semicolon
            parts = text.split(mark)
            if len(parts) > 1 and mark in ('; ', ' · '):
                return mark.join(_say(part, table, rules, depth + 1) for part in parts)
            if len(parts) == 2 and (parts[0] in table) and mark == ': ':
                return parts[0].replace(parts[0], table[parts[0]]) + mark + _say(parts[1], table, rules, depth + 1)
    for pattern, put in rules:
        hit = pattern.fullmatch(text)
        if hit:
            return put(hit) if callable(put) else hit.expand(put)
    return text


def translate(html, lang):
    """The same page with its fixed words in `lang`. Code, addresses and styles stay as they are."""
    if lang not in LANGUAGES:
        return html
    table, rules = LANGUAGES[lang]
    out, closed, kept, title = [], True, None, False  # kept: [element, depth] of words that stay as somebody wrote them
    for part in re.split(r'(<[^>]+>)', html):
        if part.startswith('<'):
            name = re.match(r'</?\s*([a-z0-9]+)', part)
            if kept:
                kept[1] += (-1 if part.startswith('</') else 1) * bool(name and name[1] == kept[0])
                kept = kept if kept[1] else None
                out.append(part)
                continue
            if name and ' translate="no"' in part:
                kept = [name[1], 1]
                out.append(part)
                continue
            title = part == '<title>'
            if name and name[1] in ('style', 'code', 'script'):
                closed = part.startswith('</')
            part = re.sub(r'(aria-label|alt)="([^"]*)"', lambda m: f'{m[1]}="{escape(_say(unescape(m[2]), table, rules), quote=True)}"', part)
            out.append(part.replace('<html lang="en"', f'<html lang="{lang}"'))
        elif kept:
            out.append(part)
        elif title:  # the name of the product is not a fixed word; only what the program adds after it is
            out.append(re.sub(r': report\Z', ': informe', part) if lang == 'es' and part.endswith(': report') else re.sub(r' — organisation report\Z', ': informe de la empresa', part))
        elif closed and part.strip():
            text = ' '.join(unescape(part).split())
            said = _say(text, table, rules)
            # quotes stay as the writer left them when nothing changes
            out.append(part if said == text else part[:len(part) - len(part.lstrip())] + escape(said, quote=False) + part[len(part.rstrip()):])
        else:
            out.append(part)
    return ''.join(out)
