# Word recognition for low-resource languages: records

Made automatically from the records of the project. Texts of employees and of the evaluator stay in the language of the request.

## Request

> Quiero desarrollar una plataforma de reconocimiento de voz para lenguas de bajos recursos.

## Technology

| Option | Score | Blockers | Proof |
| --- | --- | --- | --- |
| Servicio propio y cliente web que reconoce en el dispositivo | 4.462 | - | Pruebas con audio sintético, servicio con dos cuentas y reinicio, y página en Chromium |
| Servidor con modelo preentrenado (Omnilingual ASR, MMS o Whisper) | 3.115 | PyTorch y los pesos no están instalados y ningún tipo de entregable los comprueba; Faltan grabaciones reales con consentimiento para afinar y medir | Aquí solo quedaría código sin comprobar |
| Aplicación Android nativa sin conexión | 2.808 | Android Studio no está instalado y su licencia la acepta el fundador; Android Studio is absent on this machine | Aquí no se podría compilar ni abrir |
| Aplicación de escritorio para Windows | 2.577 | - | La fábrica guarda el código, pero no lo compila |

## Sources of the research

- e1: [Automatic Speech Recognition for African Low-Resource Languages: Challenges and Future Directions](https://arxiv.org/html/2505.11690v1)
- e2: [Omnilingual ASR: Open-Source Multilingual Speech Recognition for 1600+ Languages](https://arxiv.org/abs/2511.09690)
- e3: [Building Community-Centred NLP Resources for Puno Quechua](https://arxiv.org/html/2605.28253)
- e4: [How I Built ASR for Endangered Languages with a Spoken Dictionary](https://arxiv.org/html/2510.04832v1)
- e5: [Breaking the Transcription Bottleneck: Fine-tuning ASR Models for Extremely Low-Resource Fieldwork Languages](https://arxiv.org/abs/2506.17459)

## What the drafts decided

Each sentence cites a source of the list, or `idea` when it is an assumption.

| Task | Decision or claim | Based on |
| --- | --- | --- |
| sample-scope | Como promotor de una lengua sin soporte (usuario supuesto, por validar), quiero crear mi lengua, para empezar su vocabulario. Comprobación: aparece en mi lista; con el nombre vacío, se muestra un error y no se crea. | idea, e2 |
| sample-scope | Como promotor, quiero añadir palabras aisladas a un vocabulario pequeño, para no depender de transcripciones comunitarias difíciles. Comprobación: la palabra aparece en su lengua; si está duplicada, se rechaza con un aviso. | e3, e4 |
| sample-scope | Como hablante, quiero dar mi consentimiento antes de grabar, para decidir sobre el uso de mi voz (supuesto por validar). Comprobación: sin aceptación, el botón de grabar está bloqueado; al aceptar, se habilita. | idea |
| sample-scope | Como hablante, quiero grabar con el micrófono y repetir una muestra, para descartar tomas con ruido. Comprobación: al guardar, el contador de la palabra sube uno; una grabación vacía se rechaza y permite reintentar. | e1, e5 |
| sample-scope | Como hablante, quiero decir una palabra y ver cuál se reconoce, para probar la muestra. Comprobación: aparece una palabra del vocabulario o «no reconocida». Propuesta de diseño: exigir tres grabaciones por palabra antes de reconocer. | idea, e4 |
| sample-scope | Como promotor, quiero una cuenta propia, para mantener separados mis datos (supuesto por validar). Comprobación: otra cuenta no ve mis lenguas ni grabaciones. Fuera de alcance: transcribir habla continua, subir audios y el producto comercial completo. | idea, e5 |
| language-protocol | Propuesta de diseño: cada muestra exige lengua, variedad con su lugar, palabra, significado, seudónimo, consentimiento, fecha y finalidad. Comprobación: si falta un campo, no se guarda y se indica cuál. | idea |
| language-protocol | Propuesta: cada colección admite una sola variedad, nombrada con su lugar, nunca solo la lengua general. Comprobación: una muestra de otra variedad se rechaza y se ofrece crear otra colección. | idea, e1 |
| language-protocol | Propuesta: antes de grabar, el hablante escucha en una lengua que comprende la finalidad, los datos guardados, quién accede, el plazo, la voluntariedad y cómo retirarse. Sin aceptación, no se graba. Supuesto: requiere revisión legal. | idea |
| language-protocol | El hablante retira el consentimiento con su seudónimo y se borran todas sus muestras y los datos derivados. Comprobación: buscar ese seudónimo devuelve cero muestras. Supuesto por validar: cómo evitar retiradas por terceros. | idea |
| language-protocol | Muchos hablantes de quechua de Puno no escriben su lengua. Propuesta: mostrar una imagen o un modelo oral; otra persona escribe y un hablante confirma escuchando. Supuesto: sirve para otras lenguas. | e3 |
| language-protocol | Propuesta: grabar palabras aisladas en un lugar silencioso, porque el ruido ambiental dificulta las grabaciones de campo. La comunidad elige la grafía y se conservan las variantes sin corregirlas; supuesto por validar con hablantes. | e5 |
| recognition-method | Propuesta de diseño: audio mono a 16 kHz, silencios recortados, ventanas Hamming de 25 ms cada 10 ms y 12 coeficientes cepstrales (c1-c12, sin c0) con media restada por grabación. Valores por validar con voces reales. | idea |
| recognition-method | Propuesta de decisión: comparar con cada plantilla mediante DTW, distancia euclídea, banda del 20 % y total dividido por la longitud del camino; gana la palabra con la plantilla más cercana dentro del vocabulario pequeño. | idea, e4 |
| recognition-method | Propuesta de umbral: punto medio entre la mayor distancia intrapalabra y la menor entre palabras; si se solapan, revisar el método. Responder «no reconocida» si se supera, si la segunda palabra queda a menos del 10 % o si hay silencio. | idea, e5 |
| recognition-method | Tasa de error por carácter: distancia de edición dividida por la longitud de referencia, tras normalizar en NFC. Se prefiere a WER, poco informativa en lenguas aglutinantes como el quechua. Los rechazos se cuentan aparte. | e3 |
| recognition-method | El audio sintético solo puede probar que el código funciona: extracción, alineación, rechazo y cálculo del error, con semillas nunca usadas como plantilla. No demuestra precisión con hablantes ni debe presentarse como tal. | idea |
| recognition-method | Exigen voces reales consentidas, con grabaciones ajenas a las plantillas: precisión, umbral definitivo, ruido ambiental y variación entre hablantes. Límite: solo palabras aisladas de un vocabulario pequeño; el habla espontánea queda fuera. | idea, e5 |
| system-contract | Propuesta: POST /api/languages exige nombre, variedad y lugar (1-80 caracteres cada uno); GET devuelve solo las lenguas de la cuenta. Errores: 400 indica el campo inválido, 401 sin sesión, 409 si esa variedad ya existe. | idea |
| system-contract | Propuesta: POST /api/languages/{id}/words exige texto en NFC y significado (1-80 caracteres), máximo 50 palabras por lengua; GET las lista. Errores: 400 campo inválido, 401 sin sesión, 404 lengua ajena, 409 repetida o límite. | idea |
| system-contract | Propuesta: POST /api/words/{id}/samples exige seudónimo, consentimiento, fecha, finalidad y rasgos (10-300 tramas de 12 números), nunca audio; GET las lista. Errores: 400 inválido, 401 sin sesión, 404 ajena, 409 tras 20 muestras, 413 sobre 256 KB. | idea |
| system-contract | Propuesta: DELETE /api/speakers/{speaker} borra en una transacción las muestras y rasgos de ese seudónimo, solo dentro de la cuenta. Devuelve 200 con el número borrado, cero si no había; 400 seudónimo inválido, 401 sin sesión. | idea |
| system-contract | Propuesta en navegador: extractFeatures(samples, rate) remuestrea a 16 kHz y devuelve tramas de 12 coeficientes, vacías si hay silencio. recognize(features, templates) devuelve palabra, distancia y motivo; palabra nula si hay silencio, ambigüedad o distancia excesiva, previsible con ruido. | idea, e5 |
| system-contract | Propuesta: synthesizeWord(word, seed, rate) genera muestras idénticas con igual semilla, solo para probar código. cer(reference, hypothesis) normaliza en NFC y divide la distancia de edición por la longitud de referencia; ambas lanzan error si word o reference están vacías. | idea |

## Corrections of the plan before its approval

- El alcance pedia transcribir audios largos y excluia cuentas, y el contrato usaba rutas y funciones distintas de las que se prueban. Se fija palabra aislada, cuentas y un unico contrato con retirada por hablante.
- Las pruebas del servicio y la pagina no seguian el contrato: lugar obligatorio, minimo de 10 tramas y retirada con 200 y numero de borradas. Se alinean entregables y pruebas; los borradores no cambian.

## Team

| Employee | Work |
| --- | --- |
| startup-product-manager | sample-scope |
| speech-language-steward | language-protocol, community-guide |
| speech-engineer | recognition-method, recognizer, next-stage |
| software-architect | system-contract |
| software-qa-lead | recognizer-tests |
| software-backend-developer | voice-service |
| software-frontend-developer | voice-app |

## Files

| File | Level | Evidence or problems |
| --- | --- | --- |
| recognizer.mjs | works: verified in its tool | verified by recognizer.test.mjs |
| recognizer.test.mjs | works: verified in its tool | 25 tests passed in isolation |
| voice_service.py | works: verified in its tool | 11 steps passed in Python service with SQLite 3.14.4 |
| voz.html | works: verified in its tool | inline scripts compiled in isolation; 10 steps passed in Chromium (headless) 1248 |
| guia-comunidad.md | structure verified | - |
| siguiente-etapa.md | structure verified | - |

## Steps played in the real tool

| File | Step | Result | Measured |
| --- | --- | --- | --- |
| voz.html | record-locked | passed | #record:disabled count: 1 -> 1 (expected: at-least) |
| voz.html | consent-unlocks | passed | #record:not(:disabled) count: 0 -> 1 (expected: at-least) |
| voz.html | load-demo | passed | #demo-words li count: 0 -> 3 (expected: at-least) |
| voz.html | known-word | passed | #result text: Sin probar -> tamaku (expected: contains) |
| voz.html | known-word-2 | passed | #result text: tamaku -> nirelo (expected: contains) |
| voz.html | unknown-word | passed | #result text: nirelo -> No reconocida (expected: contains) |
| voz.html | language-name | passed | #language-name value: -> Lengua Prueba (expected: contains) |
| voz.html | language-variety | passed | #language-variety value: -> Variedad Sur (expected: contains) |
| voz.html | language-place | passed | #language-place value: -> Valle Prueba (expected: contains) |
| voz.html | language-saved | passed | #languages text: Lengua ficticia de ejemploVariedad inventada · Valle imaginario -> Lengua ficticia de ejemploVariedad inventada · Valle imaginarioLengua PruebaVari (expected: contains) |
| voice_service.py | create-language | passed | one: POST /api/languages -> 201 {"id": 1, "name": "Lengua Demo", "variety": "Variedad Norte", "place": "Valle Demo"} |
| voice_service.py | variety-required | passed | one: POST /api/languages -> 400 {"error": "Falta la variedad (variety)."} |
| voice_service.py | create-word | passed | one: POST /api/languages/{id}/words -> 201 {"id": 1, "language_id": 1, "text": "tamaku", "meaning": "agua"} |
| voice_service.py | no-consent | passed | one: POST /api/words/{id}/samples -> 400 {"error": "Falta el consentimiento del hablante (consent): debe ser true para guardar la muestra."} |
| voice_service.py | with-consent | passed | one: POST /api/words/{id}/samples -> 201 {"id": 1, "word_id": 1, "speaker": "hablante-1", "consent": true, "consent_date": "2026-12-23", "purpose": "demostración", "features": [[-0.2, -0.1, 0.0, 0.1, 0 |
| voice_service.py | other-account | passed | two: GET /api/languages -> 200 {"languages": []} |
| voice_service.py | other-delete | passed | two: DELETE /api/speakers/hablante-1 -> 200 {"message": "borradas: 0"} |
| voice_service.py | restart | passed | stopped and started again with the same data |
| voice_service.py | persists | passed | one: GET /api/languages -> 200 {"languages": [{"id": 1, "name": "Lengua Demo", "variety": "Variedad Norte", "place": "Valle Demo"}]} |
| voice_service.py | withdraw | passed | one: DELETE /api/speakers/hablante-1 -> 200 {"message": "borradas: 1"} |
| voice_service.py | withdrawn-gone | passed | one: DELETE /api/speakers/hablante-1 -> 200 {"message": "borradas: 0"} |

## Every look of the evaluator

| Look | Corrected before it | Function | Visual | Experience | Not accepted |
| --- | --- | --- | --- | --- | --- |
| first-pass | - | 2 | 3 | 2 | voice-app: step "consent-unlocks" failed: #record:not(:disabled) count: 0 -> 0 (expected: at-least); voice-app: step "load-demo" failed: #demo-words li count: 0 -> 0 (expected: at-least); voice-app: step "language-saved" failed: #languages text: Lengua ficticia de ejemploVariedad inventada · Valle imaginario -> Lengua ficticia de ejemploVariedad inventada · Valle imaginario (expected: ; voice-service: step "create-language" failed: one: POST /api/languages -> 201 {"id": 1} ("Variedad Norte" is not in it); voice-service: step "create-word" failed: one: POST /api/languages/{id}/words -> 201 {"id": 1} ("tamaku" is not in it); voice-service: step "with-consent" failed: one: POST /api/words/{id}/samples -> 201 {"id": 1} ("hablante-1" is not in it); voice_service.py: POST y GET /api/languages usan name, variety y place; los tres son obligatorios y, si falta uno, 400.; voice_service.py: POST y GET /api/languages/{id}/words usan text y meaning.; voice_service.py: POST y GET /api/words/{id}/samples usan features (10-300 tramas de 12), speaker, consent, consent_date y purpose; si falta uno o consent no es true, 400.; voz.html: Lengua: #language-name, #language-variety, #language-place y #language-save; las guardadas salen en #languages, y de ahí se pasa a palabras y muestras.; voz.html: #record está desactivado hasta marcar #consent; se dice que el audio no sale del dispositivo y que solo se guardan rasgos numéricos.; voz.html: #demo-load lista tamaku, nirelo y sopibe en #demo-words li; #demo-known prueba tamaku, #demo-known-2 nirelo y #demo-unknown gulemo. |
| after-repair | voice-service, community-guide | 3 | 3 | 3 | nothing |

## Criteria, last look

| File | Criterion | Verdict | Proof |
| --- | --- | --- | --- |
| recognizer.mjs | Exporta extractFeatures(samples, rate), recognize(features, templates), synthesizeWord(word, seed, rate) y cer(reference, hypothesis). | pass | recognizer.mjs exporta con esos nombres y parámetros extractFeatures(samples, rate), recognize(features, templates, options), synthesizeWord(word, seed, rate) y cer(reference, hypothesis). |
| recognizer.mjs | recognize recibe plantillas {word, features} y devuelve {word, distance, confidence}; word es null si rechaza. | pass | groupTemplates lee item.word e item.features; recognize devuelve word, distance y confidence (más reason), y reject() fija word: null. En voz-06 «gulemo» sale rechazada. |
| recognizer.mjs | synthesizeWord devuelve Float32Array, varía con seed y distingue palabras por sus letras. | pass | synthesizeWord crea y devuelve un Float32Array; la semilla varía tono, formantes, ritmo y volumen, y la tabla PHONES asigna un sonido a cada letra. Los pasos known-word y known-word-2 distinguen tamaku de nirelo. |
| recognizer.mjs | Silencio o audio demasiado corto no provocan una excepción. | pass | findSpeech devuelve null con menos de 10 tramas o energía mínima, extractFeatures devuelve [] y recognize responde con reject("Silencio o audio demasiado corto.") sin lanzar una excepción. |
| recognizer.test.mjs | Hay una prueba para tamaku, otra para nirelo y otra para sopibe, con semillas que no son plantillas. | pass | recognizer.test.mjs tiene una prueba «se reconoce con semillas que no son plantillas» para tamaku, otra para nirelo y otra para sopibe; usa las semillas 11 y 12 frente a las plantillas 1, 2 y 3. No se aporta la ejecución de la suite. |
| recognizer.test.mjs | gulemo y el silencio devuelven word null. | pass | Las pruebas «gulemo: una palabra fuera del vocabulario devuelve word null» y «silencio: devuelve word null y distancia infinita» lo comprueban. El paso unknown-word confirma gulemo en la página; no se aporta la ejecución de la suite. |
| recognizer.test.mjs | cer da 0 en textos iguales y el valor exacto en un caso calculado a mano. | pass | La prueba de textos iguales exige 0 y la de casos a mano exige 1/6 (tamaku/tamiku), 2/6 (nirelo/nilo) y 1,5 (ab/abcde), con el cálculo explicado en comentarios. |
| voice_service.py | POST y GET /api/languages usan name, variety y place; los tres son obligatorios y, si falta uno, 400. | pass | create_language valida name, variety y place con read_text, que responde 400 si falta alguno; list_languages devuelve los tres. Los pasos create-language (201), variety-required (400) y persists (200) pasan; la falta de name o place solo consta en el código. |
| voice_service.py | POST y GET /api/languages/{id}/words usan text y meaning. | pass | El paso create-word devuelve 201 con text y meaning; list_words selecciona id, language_id, text y meaning en la misma ruta. El GET solo consta en el código. |
| voice_service.py | POST y GET /api/words/{id}/samples usan features (10-300 tramas de 12), speaker, consent, consent_date y purpose; si falta uno o consent no es true, 400. | pass | create_sample valida consent, speaker, consent_date, purpose y features; check_features exige de 10 a 300 tramas de 12 números. Los pasos no-consent (400) y with-consent (201) pasan; los demás campos ausentes solo constan en el código. |
| voice_service.py | DELETE /api/speakers/{speaker} borra las muestras de ese seudónimo solo en la cuenta y responde 200 con message «borradas: N», también si N es 0. | pass | Los pasos withdraw («borradas: 1»), withdrawn-gone («borradas: 0») y other-delete («borradas: 0» desde otra cuenta) responden 200; el DELETE filtra por account y speaker. |
| voice_service.py | Cada cuenta solo ve sus lenguas, palabras y muestras. | pass | El paso other-account devuelve una lista vacía de lenguas. En el código, todas las consultas de lenguas, palabras y muestras filtran por account, y require_language y require_word responden 404 para otra cuenta. |
| voz.html | Lengua: #language-name, #language-variety, #language-place y #language-save; las guardadas salen en #languages, y de ahí se pasa a palabras y muestras. | pass | Los cuatro identificadores existen; el paso language-saved muestra «Lengua Prueba» en #languages y voz-99-phone la enseña en la lista. Al pulsar una lengua, selectLanguage carga sus palabras y selectWord sus muestras. |
| voz.html | #record está desactivado hasta marcar #consent; se dice que el audio no sale del dispositivo y que solo se guardan rasgos numéricos. | pass | Los pasos record-locked y consent-unlocks pasan. En voz-02 se lee «El audio no sale del dispositivo» y que «solo se guardan rasgos numéricos», junto con seudónimo, fecha y finalidad. |
| voz.html | #demo-load lista tamaku, nirelo y sopibe en #demo-words li; #demo-known prueba tamaku, #demo-known-2 nirelo y #demo-unknown gulemo. | pass | El paso load-demo pasa de 0 a 3 elementos y voz-03 muestra tamaku, nirelo y sopibe. Los pasos known-word, known-word-2 y unknown-word confirman los tres botones. |
| voz.html | #result muestra la palabra, o exactamente «No reconocida» si se rechaza, y junto a la demostración se avisa de que la voz es sintética. | pass | voz-05 muestra «nirelo» y voz-06 «No reconocida» en #result; al lado se lee «La voz es sintética» y la etiqueta «Resultado con voz sintética». |
| voz.html | Sin micrófono o sin permiso, la página lo explica y la demostración sigue disponible. | pass | micError explica la falta de soporte, de permiso y de micrófono, y añade que la demostración sigue disponible; voz-02 muestra el enlace permanente a ella. La demostración no usa micrófono. Ningún paso medido deniega el permiso. |
| guia-comunidad.md | Incluye un texto de consentimiento para leer en voz alta y cómo retirarlo. | pass | La sección 5 incluye «Texto para leer en voz alta», que explica cómo retirarse con el seudónimo, y la sección 8 detalla el procedimiento de retirada y borrado. |
| guia-comunidad.md | Distingue la muestra sintética de una recogida real y pide revisión jurídica. | pass | La sección 1 compara en una tabla la muestra sintética y la recogida real, y ordena: «No inicie una recogida real sin una revisión jurídica previa». |
| siguiente-etapa.md | Cada criterio tiene métrica, umbral propuesto marcado como hipótesis y responsable. | pass | La tabla de la sección 7 da a C1-C11 métrica, umbral bajo la columna «Umbral propuesto [Hipótesis]» y responsable. |
| siguiente-etapa.md | Enumera lo que la muestra no demuestra. | pass | La sección 3, «Lo que la muestra no demuestra», enumera doce límites, entre ellos hablantes reales, ruido, equidad, habla continua y suficiencia del consentimiento. |

## Scores, last look

| Axis | Score of 5 | Why |
| --- | --- | --- |
| experience | 3 | Se entiende qué es y por dónde empezar, la demostración responde con claridad y los errores dicen qué hacer. Sin embargo, al abrir la página queda elegida la lengua ficticia con «talumi», de modo que se puede grabar en el ejemplo por error. Los resultados usan «distancia» y «límite» sin explicarlos, y la retirada del consentimiento queda escondida dentro del paso 4. |
| function | 3 | Pasan todos los pasos medidos de la página y del servicio: demostración, rechazo, consentimiento, persistencia, aislamiento de lenguas y retirada. Falta evidencia del recorrido central en el navegador: grabar, guardar rasgos y reconocer con micrófono. Tampoco se aporta la ejecución de las pruebas, y una muestra fallida ya guardada no puede borrarse por separado. |
| visual | 3 | Jerarquía clara, paleta contenida, buen contraste y una forma de onda propia del producto. En escritorio, las líneas superiores de los pasos 1 y 2 quedan pegadas a la banda oscura, sin margen (voz-03, voz-05 y voz-06). La mitad inferior es un formulario denso y genérico, y el paso 4 deja un gran hueco a la derecha (voz-02). |

## What the evaluator would still change

- `voz.html`: No preseleccionar la primera lengua en loadLanguages: recordar la última elegida y, si no hay ninguna, pedir que se elija o cree una. Marcar además la lengua ficticia como ejemplo, para que nadie grabe su voz en «talumi» por error.
- `voice_service.py`: Añadir DELETE /api/samples/{id} limitado a la cuenta, y un botón de borrado por muestra en la página. La guía pide eliminar la muestra fallida o con la voz de otra persona, pero hoy solo se pueden borrar todas las de un seudónimo.
- `voz.html`: En la regla de 54rem, cambiar «.wrap { padding: 0 var(--s3); }» por padding-inline: ahora anula el padding vertical de .steps y pega las líneas de los pasos 1 y 2 a la banda oscura.
- `voz.html`: Sacar «Retirar un consentimiento» del paso 4 a una sección propia con título del mismo nivel, y enlazarla desde el texto «Puede retirarlo cuando quiera» de la casilla de consentimiento.
- `voz.html`: Sustituir «Distancia 7,8; límite 2,64» por una frase comprensible, por ejemplo «Suena demasiado distinta de las palabras guardadas», y dejar las cifras en un detalle desplegable que explique que menos distancia es más parecido.
- `siguiente-etapa.md`: Aclarar que conservar y cifrar audio solo se aplicaría a una recogida de evaluación con consentimiento separado, y ajustar C9 («eliminan audio y plantillas derivadas») a la muestra actual, que descarta el audio y solo guarda rasgos.

## Consumption

| Who | Generations or turns | Input tokens | Output tokens |
| --- | --- | --- | --- |
| Employees and evaluator | 47 | 764,699 | 257,193 |
| Director, 2 sessions | 56 | 178,428 new, 2,772,749 from cache | 32,809 |

Duration of the Director sessions: 38 minutes. Model: Claude Opus 5.6 through Claude Code.
