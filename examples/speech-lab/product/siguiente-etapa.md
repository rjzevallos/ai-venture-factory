# Siguiente etapa: decisión de paso a producto

## 1. Decisión que se debe tomar

La muestra web permite a una comunidad crear su lengua, grabar pocas palabras con consentimiento y reconocerlas en el propio dispositivo. Este documento define qué medir con voces reales, cómo comparar el método actual con modelos preentrenados y cuándo continuar, corregir o parar.

**Propuesta:** no pasar a producto con la evidencia actual. Primero, hacer una evaluación pequeña con voces reales consentidas y decidir con reglas fijadas antes de ver los resultados.

Etiquetas usadas:

- **[Diseño]**: propuesta de los borradores de la muestra, pendiente de validar con voces reales.
- **[Hipótesis]**: umbral propuesto aquí, sin datos que lo respalden todavía.
- **[Supuesto]**: afirmación o elección que el material disponible no respalda.

## 2. Punto de partida

| Elemento | Propuesta actual [Diseño] |
|---|---|
| Entrada | Audio mono a 16 kHz con silencios recortados |
| Rasgos | 12 coeficientes cepstrales (c1-c12), ventanas de 25 ms cada 10 ms, media restada por grabación |
| Comparación | DTW con distancia euclídea, banda del 20 % y total dividido por la longitud del camino |
| Decisión | Palabra con la plantilla más cercana |
| Rechazo | «No reconocida» si se supera el umbral, si la segunda palabra queda a menos del 10 % o si hay silencio |
| Mínimo para reconocer | Tres grabaciones por palabra |

## 3. Lo que la muestra no demuestra

1. **Precisión con hablantes reales.** El audio sintético solo puede probar que el código funciona; no mide la precisión.
2. **Umbral de rechazo definitivo.** Debe fijarse con voces reales.
3. **Funcionamiento con ruido ambiental.**
4. **Funcionamiento con hablantes que no grabaron plantillas.**
5. **Equidad entre hablantes.** No se sabe si edad, acento o variedad de la lengua afectan al resultado.
6. **Validez para cualquier lengua.** Un buen resultado en una lengua no se extiende a las demás.
7. **Habla continua o espontánea.** El método solo cubre palabras aisladas.
8. **Vocabularios grandes.** No se conoce el tamaño a partir del cual aumentan las confusiones.
9. **Ventaja frente a modelos preentrenados.** No hay comparación realizada.
10. **Rendimiento en dispositivos modestos.** No hay mediciones aportadas.
11. **Demanda o disposición a pagar.** El promotor como usuario es un supuesto por validar.
12. **Suficiencia del consentimiento.** Un botón bloqueado hasta aceptar no demuestra que la persona comprenda el uso de su voz ni que el tratamiento cumpla la normativa.

## 4. Evaluación con voces reales

### 4.1 Tamaño propuesto

Todas las cantidades son **[Supuesto]**: buscan una primera señal, no una estimación concluyente.

| Elemento | Por hablante | 10 hablantes |
|---|---:|---:|
| Plantillas: 20 palabras × 3 tomas | 60 | 600 |
| Prueba conocida: las mismas 20 palabras × 3 tomas nuevas | 60 | 600 |
| Prueba desconocida: 10 palabras ajenas × 2 tomas | 20 | 200 |
| Silencio o ruido sin habla | 5 | 50 |
| **Total** | **145** | **1450** |

Se empieza con una sola lengua. El promotor elige las palabras antes de grabar e incluye algunas que suenen parecido. Una palabra que falle no se sustituye por otra más fácil.

### 4.2 Separación de datos

- **Desarrollo, 4 hablantes:** ajuste de umbrales y corrección de errores.
- **Prueba final, 6 hablantes:** 360 tomas conocidas, 120 desconocidas y 30 sin habla. Se evalúa una sola vez, con el método ya congelado.
- Ninguna toma de prueba se usa como plantilla.
- Las tomas de prueba se graban en una sesión distinta de las plantillas, para no medir solo la similitud dentro de una sesión.
- Al menos una de las tres tomas conocidas se graba con ruido cotidiano, anotando la condición.

### 4.3 Dos condiciones que no se mezclan

| Condición | Plantillas | Pregunta |
|---|---|---|
| **Hablante inscrito** | Del propio hablante | ¿Funciona para quien grabó sus palabras? |
| **Hablante nuevo** | Solo de los 4 hablantes de desarrollo | ¿Funciona para otra persona de la comunidad? |

Para ajustar el umbral de hablante nuevo, se excluyen por turnos las plantillas de cada hablante de desarrollo al evaluar su voz.

### 4.4 Ajuste del umbral

El punto de partida es el punto medio entre la mayor distancia intrapalabra y la menor distancia entre palabras. Si ambas se solapan, se documenta y se revisa el método con datos de desarrollo. Nunca se ajusta con la prueba final.

## 5. Métricas

| Métrica | Definición |
|---|---|
| Acierto | Palabras conocidas reconocidas correctamente / total de conocidas |
| Confusión | Palabras conocidas aceptadas como otra / total de conocidas |
| Rechazo indebido | Palabras conocidas rechazadas / total de conocidas |
| Rechazo correcto | Palabras desconocidas rechazadas / total de desconocidas |
| Falsa activación | Tomas sin habla aceptadas como palabra / total sin habla |
| CER | Distancia de edición en caracteres / longitud de referencia, tras normalizar en NFC |
| Latencia p95 | Tiempo bajo el que queda el 95 % de los reconocimientos en el dispositivo |

Acierto, confusión y rechazo indebido suman el 100 % de las palabras conocidas. Si un grupo no tiene tomas, su tasa se informa como «sin datos», nunca como cero. El CER se calcula sobre respuestas aceptadas y los rechazos se cuentan aparte. Se prefiere a WER porque este es poco informativo en lenguas aglutinantes como el quechua.

Cada resultado se registra con numerador, denominador, desglose por hablante y un intervalo de incertidumbre que agrupe las tomas por hablante. Con seis hablantes, el intervalo puede ser amplio: 360 tomas no equivalen a 360 personas.

## 6. Comparación con modelos preentrenados

### 6.1 Alternativas

| Opción | Descripción | Qué aclara |
|---|---|---|
| **A. Plantillas** | Método actual | Línea base |
| **B. Preentrenado sin adaptar** | Modelo multilingüe cuya transcripción se asigna a la palabra más cercana del vocabulario, con rechazo | Si basta un modelo existente |
| **C. Representaciones preentrenadas** | Rasgos internos del modelo en lugar de los cepstrales, con las mismas plantillas y DTW | Si unos rasgos mejores bastan con pocas grabaciones |

**[Supuesto]** Existe un modelo candidato con licencia compatible y ejecutable en un entorno controlado. Ingeniería de voz debe comprobar licencia, tamaño y cobertura de la lengua antes de elegirlo. Que un modelo sea multilingüe no implica que cubra la lengua evaluada.

El reentrenamiento queda fuera de esta fase: el conjunto propuesto es pequeño y añadiría otra variable a la comparación.

### 6.2 Reglas de comparación justa

1. Mismas grabaciones de prueba, vocabulario y condiciones para A, B y C.
2. Umbrales de cada opción ajustados solo con desarrollo.
3. Configuración y versión congeladas antes de abrir la prueba final.
4. Resultados por hablante, no solo el promedio.
5. Transcripción libre de B informada aparte mediante CER, sin mezclarla con la elección dentro del vocabulario.
6. Memoria, tamaño de descarga y latencia medidos en el mismo dispositivo.
7. Audios sin envío a servicios de terceros. Si una opción no cabe en el dispositivo, se evalúa en un entorno interno autorizado y se anota que incumple el requisito de reconocimiento local.

### 6.3 Regla de elección

**[Hipótesis]** Se cambia de A a B o C solo si la alternativa mejora el acierto con hablantes nuevos en **al menos 10 puntos porcentuales**, no empeora la confusión en más de 1 punto, cumple la latencia de C7 y funciona en el propio dispositivo. Si la ventaja depende de un solo hablante, no se considera suficiente. En caso de empate, se mantiene la opción más sencilla.

## 7. Criterios de aceptación

Todos los umbrales son **[Hipótesis]** y se confirman o modifican antes de abrir la prueba final. Los responsables son roles propuestos **[Supuesto]**; el fundador debe asignarlos a personas.

| ID | Métrica | Umbral propuesto [Hipótesis] | Responsable |
|---|---|---|---|
| C1 | Acierto, hablante inscrito | ≥ 85 % | Ingeniería de voz |
| C2 | Acierto, hablante nuevo | ≥ 70 % | Ingeniería de voz |
| C3 | Confusión, hablante inscrito | ≤ 5 % | Ingeniería de voz |
| C4 | Rechazo correcto de desconocidas, hablante inscrito | ≥ 80 % | Ingeniería de voz |
| C5 | Falsa activación sin habla | ≤ 5 % | Ingeniería de voz |
| C6 | Acierto del hablante inscrito con peor resultado | ≥ 70 % | Ingeniería de voz |
| C7 | Latencia p95 en un dispositivo modesto acordado | ≤ 1 segundo | Ingeniería web |
| C8 | Grabaciones con consentimiento registrado y vigente | 100 % | Protección de datos |
| C9 | Solicitudes de retirada de prueba que eliminan audio y plantillas derivadas | 100 % | Ingeniería web |
| C10 | Participantes que completan grabación y reconocimiento sin ayuda | ≥ 8 de 10 | Producto |
| C11 | Promotores entrevistados que confirman un uso concreto y aceptan un piloto | ≥ 3 de 5 | Fundador |

C11 requiere entrevistar a cinco promotores, además de los hablantes que graban. Aceptar un piloto indica interés, no disposición a pagar.

## 8. Reglas para continuar o parar

Se aplican en este orden a la opción elegida según la sección 6.3.

1. **Bloqueo inmediato:** si falla C8 o C9, se detienen la recogida y el uso de los datos afectados. No se reanuda hasta corregir la causa, con revisión de protección de datos.
2. **Continuar:** se cumplen C1-C11. Se prepara un piloto limitado a palabras aisladas, vocabulario pequeño y la lengua evaluada.
3. **Continuar con alcance reducido:** solo falla C2. El piloto se limita a hablantes inscritos y la interfaz lo indica claramente.
4. **Parar el enfoque técnico:** **[Hipótesis]** en todas las opciones evaluadas, el acierto de C1 es inferior al 60 % o el rechazo de C4 inferior al 50 %.
5. **Parar por falta de necesidad:** **[Hipótesis]** ninguno de los cinco promotores confirma un uso concreto.
6. **Corregir una vez:** cualquier otro resultado. Se permite una sola ronda, centrada en las causas observadas.

Tras la corrección se necesitan **grabaciones de prueba nuevas**, porque la prueba anterior ya se conoce. Si el resultado sigue sin permitir continuar, se para o se redefine el objetivo como un proyecto distinto. Los umbrales no se rebajan después de ver los resultados.

## 9. Consentimiento y protección de datos

La voz de una persona identificable debe tratarse como dato personal. Medidas propuestas, pendientes de revisión por protección de datos **[Supuesto]**:

- Explicar finalidad, conservación, acceso y retirada en una lengua que el participante comprenda.
- Pedir por separado el permiso para usar la muestra y para conservar grabaciones con fines de evaluación.
- Usar códigos de hablante y guardar aparte la relación con su identidad, solo si es imprescindible.
- Recoger edad o variedad lingüística solo si se va a analizar, y en categorías amplias.
- Limitar el acceso, cifrar los audios y no incluir voz ni datos identificativos en los registros técnicos.
- Definir una fecha de borrado antes de grabar.
- No usar las voces para identificar personas ni para entrenar otros modelos sin un permiso específico.

Reunir grabaciones de varios hablantes exige un proceso de recogida autorizado y distinto del uso normal de la muestra, aunque el reconocimiento sea local.

## 10. Plan de trabajo

| Paso | Resultado verificable | Responsable |
|---|---|---|
| 1. Cerrar el protocolo | Umbrales, vocabulario y roles registrados | Fundador e ingeniería de voz |
| 2. Revisar el tratamiento | Consentimiento, conservación y borrado definidos | Protección de datos |
| 3. Ensayar la recogida | Un recorrido completo, incluida una retirada | Producto e ingeniería web |
| 4. Grabar desarrollo | Tomas de 4 hablantes con condición anotada | Promotor de la lengua |
| 5. Ajustar A, B y C | Configuraciones congeladas | Ingeniería de voz |
| 6. Grabar la prueba final | Tomas de 6 hablantes, sin usarlas para ajustar | Promotor de la lengua |
| 7. Evaluar una vez | Tabla C1-C11 con desglose e incertidumbre | Ingeniería de voz y producto |
| 8. Decidir | Regla aplicada y motivo registrados | Fundador |

No se fija un calendario: el material disponible no permite estimar el reclutamiento ni la disponibilidad de los participantes.

## 11. Riesgos principales

| Riesgo | Efecto | Respuesta |
|---|---|---|
| Pocos hablantes o perfiles similares | Conclusión demasiado optimista | Mostrar incertidumbre y limitar el alcance a lo evaluado |
| Palabras demasiado distintas entre sí | Acierto inflado | Incluir palabras parecidas desde el inicio |
| Ortografía variable | CER engañoso | Acordar la forma de referencia antes de evaluar |
| Fatiga por 145 tomas | Grabaciones de peor calidad | Dividir en sesiones y permitir pausas o abandono |
| Modelo preentrenado demasiado pesado | No funciona en el dispositivo | Medir recursos antes de elegirlo |

## 12. Decisión solicitada al fundador

1. Iniciar o no la evaluación con una sola lengua, condicionada a la revisión de protección de datos.
2. Aceptar o modificar los umbrales de las secciones 6, 7 y 8 como hipótesis previas a la prueba.
3. Asignar una persona a cada rol.
4. Comprometerse a no comunicar cifras de precisión basadas en audio sintético.

Hasta completar esta etapa, la descripción respaldada por el material es: **«muestra experimental de reconocimiento de palabras aisladas en un vocabulario pequeño, con precisión aún no medida con hablantes reales»**.