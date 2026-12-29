# Plan de optimización gráfica: escena con veinte guardias

**Estado: plan sin ejecutar.** No contiene mediciones. El código de los guardias se ha revisado por lectura, pero no se ha compilado ni ejecutado en Unity. Todas las cifras de tiempo son objetivos o supuestos que hay que contrastar con el Profiler.

## 1. Alcance y supuestos

Punto de partida según el material: Unity 6.3, URP, veinte guardias que patrullan, detectan, persiguen, buscan y regresan, y un frame de 16,6 ms.

El material no describe el arte, las luces ni el hardware. Por eso se supone lo siguiente:

- **Supuesto:** cada guardia es un personaje animado con `SkinnedMeshRenderer` y `Animator`.
- **Supuesto:** hay una luz direccional con sombras en tiempo real y un escenario mayormente estático.
- **Supuesto:** hay una sola cámara de juego.
- **Supuesto:** el equipo elegirá un dispositivo de referencia, el más modesto que quiera soportar.
- **Supuesto:** los nombres y el comportamiento de ajustes y marcadores proceden del conocimiento general de Unity. Hay que confirmarlos en la versión instalada.

Fuera de alcance: cambiar las decisiones de los guardias o rediseñar el arte.

## 2. Presupuesto del frame

CPU y GPU trabajan en paralelo, así que sus tiempos no se suman: cada una debe caber por separado en 16,6 ms. **Todas las cifras son objetivos supuestos, no mediciones.**

| Procesador | Partida | Objetivo (ms) |
|---|---|---|
| CPU, hilo principal | Guardias: `GuardController.Update`, con decisión y percepción | 1,0 |
| CPU, hilo principal | Navegación: `NavMeshAgent` y rutas | 1,5 |
| CPU, hilo principal | Física, sin los `Linecast` de percepción | 1,0 |
| CPU, hilo principal | Animación de los veinte guardias | 2,5 |
| CPU, hilo principal | Culling y preparación de URP | 3,0 |
| CPU, hilo principal | Resto: jugador, interfaz, audio | 2,0 |
| CPU, hilo principal | Reserva para picos | 5,6 |
| **CPU, hilo principal** | **Total** | **16,6** |
| GPU | Mapas de sombras | 2,5 |
| GPU | Skinning y profundidad previa | 1,0 |
| GPU | Opacos: escenario y guardias | 5,0 |
| GPU | Cielo y transparentes | 1,5 |
| GPU | Posprocesado | 2,0 |
| GPU | Interfaz y copia final | 0,6 |
| GPU | Reserva para picos | 4,0 |
| **GPU** | **Total** | **16,6** |

El hilo de render también va en paralelo. Objetivo supuesto: 8,0 ms como máximo, sin contar esperas.

Tras la primera línea base se puede redistribuir el tiempo entre partidas, pero no superar el total.

## 3. Identificar el cuello de botella antes de cambiar nada

No se aplica ninguna optimización hasta completar este diagnóstico en la build de desarrollo.

1. Desactivar VSync y el límite de fps. Si aparece `WaitForTargetFPS`, el límite sigue activo y la captura no sirve.
2. Comparar los tiempos de CPU y GPU en el Profiler o en el Rendering Debugger.
3. Abrir la vista Timeline de CPU Usage y clasificar el caso:

| Señal | Diagnóstico | Dónde actuar |
|---|---|---|
| El hilo principal está ocupado casi todo el frame y la GPU termina antes | CPU, hilo principal | Animación, scripts, navegación, culling |
| El hilo principal espera y el de render está ocupado enviando trabajo | CPU, hilo de render | Batching, renderers y sombras |
| El hilo principal espera en `Gfx.WaitForPresentOnGfxThread`, el de render está en `Gfx.PresentFrame` y el tiempo de GPU es el mayor | GPU | Sombras, overdraw, resolución, posprocesado |
| Ambos tiempos son parecidos | Equilibrado | Atacar el mayor y volver a diagnosticar |

4. Confirmar con dos pruebas temporales, que se revierten después:
   - **Bajar `Render Scale` a 0,5.** Si el tiempo de GPU cae con claridad, limita el coste por píxel. Si no cambia, mirar vértices, sombras o CPU.
   - **Ocultar los renderers de los guardias sin desactivar sus objetos.** La diferencia aproxima su coste gráfico. Poner los `Animator` en `Always Animate` durante la prueba para no mezclar el ahorro de animación.

Una espera en el hilo principal no es trabajo de CPU y no debe optimizarse como si lo fuera.

## 4. Optimizaciones propuestas

Se aplica una cada vez y solo si el diagnóstico apunta a su área.

| Id | Ajuste o técnica de Unity | Área | Coste visual | Métrica que la confirma |
|---|---|---|---|---|
| B1 | `SRP Batcher` activo y shaders compatibles | CPU render | Ninguno | Baja el tiempo del hilo de render |
| B2 | Materiales y variantes de shader compartidos entre guardias | CPU render | Menos variedad entre guardias | Bajan SetPass Calls y el tiempo del hilo de render |
| B3 | `GPU Resident Drawer` en `Instanced Drawing`, para el escenario | CPU | Ninguno esperado; revisar el fundido de LOD | Bajan el tiempo de CPU de render y los Draw Calls |
| S1 | Reducir `Max Distance` de sombras | GPU y CPU | Desaparecen las sombras lejanas | Bajan Shadow Casters y el tiempo de GPU de sombras |
| S2 | Reducir `Cascade Count` | GPU y CPU | Menor nitidez o transición visible | Bajan las llamadas del pase de sombras y su tiempo |
| S3 | Bajar resolución y calidad de `Soft Shadows` | GPU | Bordes más toscos | Baja el tiempo de GPU de sombras y opacos |
| S4 | Desactivar sombras de luces adicionales | GPU y CPU | Esas luces no proyectan sombra | Desaparece su pase en Frame Debugger; baja el tiempo de GPU |
| L1 | `LODGroup` con tres niveles por guardia | GPU y CPU | Silueta más simple a distancia; posible salto | Bajan los triángulos y el tiempo de GPU |
| L2 | `Animator` en `Cull Update Transforms` | CPU | Posible pose desfasada al reaparecer | Baja el tiempo de animación con guardias fuera de cámara |
| L3 | Menos huesos y `Skin Weights` en LOD lejanos | CPU y GPU | Deformación menos suave | Baja el tiempo de animación y skinning |
| O1 | Materiales opacos en lugar de transparentes | GPU | Se pierden bordes suaves | Menos capas en `Overdraw`; baja el tiempo de transparentes |
| O2 | `Depth Priming Mode` | GPU | Ninguno esperado; revisar recortes alfa | El tiempo de opacos baja más de lo que sube el de profundidad |
| O3 | `Render Scale` por debajo de 1 | GPU | Imagen más blanda | Baja el tiempo de GPU de los pases por píxel |
| P1 | Quitar posprocesado y texturas `Opaque` o `Depth` sin uso | GPU | Depende del efecto retirado | Desaparece el pase; baja el tiempo de GPU |

## 5. Aplicación a los veinte guardias

### 5.1 Batching

- Comprobar que los shaders de los guardias son compatibles con `SRP Batcher`. Reduce el coste de preparar cada llamada, no necesariamente el número de Draw Calls.
- Evitar `MaterialPropertyBlock` en los guardias: rompe esa compatibilidad. Para variar colores, usar pocos materiales con el mismo shader.
- No leer `renderer.material` durante la partida, porque crea una copia. Usar `sharedMaterial` sin modificarlo.
- Unir las piezas de cada guardia en una malla y un material si el arte lo permite. Cada material adicional por cuerpo añade hasta veinte llamadas en el pase principal, además de las de sombras. Es un cálculo, no una medición.
- `GPU Resident Drawer` ayuda a los `MeshRenderer` del escenario, no a los `SkinnedMeshRenderer`. Requiere un modo de render compatible, como `Forward+`; ese cambio de modo se mide por separado.

### 5.2 Sombras

- Cada guardia puede dibujarse otra vez en cada cascada que toca. Con cuatro cascadas, el peor caso teórico es de 80 dibujos por material; con dos, 40. Es un cálculo, no una medición.
- Punto de partida supuesto: `Max Distance` de 30 m, dos cascadas y mapa principal de 1024 o 2048.
- La percepción usa `viewDistance` de 15 m. Conviene que un guardia capaz de detectar al jugador conserve su sombra. Como la distancia de sombras se mide desde la cámara, hay que sumar la separación entre cámara y jugador.
- Reducir primero la distancia y después la resolución: así se concentra la misma resolución en menos superficie.
- Desactivar `Cast Shadows` en accesorios pequeños y en el LOD más lejano.

### 5.3 Nivel de detalle

Valores iniciales supuestos, que se ajustan mirando la escena:

| Nivel | Altura en pantalla | Triángulos respecto a LOD0 | Sombras |
|---|---|---|---|
| LOD0 | Más del 40 % | 100 % | Sí |
| LOD1 | Del 15 % al 40 % | 50 % | Sí |
| LOD2 | Del 3 % al 15 % | 20 % | No |
| Descartado | Menos del 3 % | 0 % | No |

- Si descartar un guardia oculta una amenaza relevante, bajar el último umbral.
- El fundido entre niveles suaviza el salto, pero dibuja dos niveles durante la transición. Activarlo solo si el salto molesta.
- El LOD afecta solo a renderers. No debe desactivar el objeto raíz: `OnDisable` detiene al agente y el guardia vuelve a empezar en `Return`.
- **Riesgo con `eyes`:** `GuardPerception` usa su posición y orientación. Si es un hueso animado, el culling del `Animator` puede congelarlo y alterar la detección. Debe colgar de un transform no animado, a la altura de la cabeza.

### 5.4 Overdraw

- Revisar la escena con el modo `Overdraw` del Rendering Debugger, con los guardias agrupados cerca de la cámara. Es el peor caso previsto.
- Mantener cuerpo, ropa y armas en materiales opacos. Usar recorte alfa solo donde la silueta lo exija.
- Si se añaden conos de visión, indicadores o partículas, limitar su superficie en pantalla y evitar capas superpuestas. El material no indica que existan.
- `Depth Priming Mode` añade trabajo de geometría: solo compensa si ahorra más en píxeles. Comprobar su compatibilidad con el MSAA y el modo de render.

### 5.5 Límites que debe respetar el código

- La animación solo lee `State` y `Velocity` de `GuardController`. Ninguna mejora gráfica modifica `GuardBrain` ni `GuardMovement`.
- Los parámetros del `Animator` se identifican con hashes calculados una vez, no con cadenas en cada frame.
- Objetivo: 0 B de `GC Alloc` por frame en los scripts de guardias tras la inicialización.
- Mantener el escalonado de `GuardSquad`, que reparte las percepciones entre frames.

## 6. Configuración inicial de URP

Valores supuestos para la primera prueba. Antes de editar, confirmar qué URP Asset usa el nivel de calidad activo en la build.

| Ajuste | Valor inicial | Motivo |
|---|---|---|
| `SRP Batcher` | Activado | Menor coste de CPU al dibujar |
| `Render Scale` | 1,0 | Referencia sin pérdida de nitidez |
| `MSAA` | 2x o desactivado | Limitar el coste de GPU |
| `HDR` | Solo si el posprocesado lo necesita | Reducir ancho de banda |
| `Depth Texture` y `Opaque Texture` | Desactivadas si nada las usa | Evitar pases y copias |
| `Max Distance` | 30 m | Limitar proyectores de sombra |
| `Cascade Count` | 2 | Reducir dibujos repetidos |
| Sombras de luces adicionales | Desactivadas | Evitar mapas adicionales |

La línea base se captura con la configuración **actual** del proyecto. Después, cada diferencia con esta tabla se trata como un cambio independiente.

## 7. Procedimiento de medición

### 7.1 Condiciones fijas

- `Development Build` con el mismo backend de scripting, versión de Unity y nivel de calidad. No comparar con el Editor.
- `Deep Profile` desactivado, porque distorsiona los tiempos.
- Mismo dispositivo, resolución, modo de pantalla y perfil de energía, sin otras aplicaciones abiertas.
- VSync desactivado y sin límite de fps.
- Misma escena, posiciones iniciales, rutas y valores de `GuardTuning`.
- Cámara y jugador con recorridos predefinidos, sin entrada manual.
- Calentamiento de 60 s y captura de 30 s en el mismo tramo. Son duraciones supuestas; si el búfer del Profiler no cubre el tramo, ampliarlo o acortar todas las capturas por igual.

### 7.2 Escenarios

| Escenario | Preparación | Qué revela |
|---|---|---|
| E1, patrulla | Veinte guardias en cámara, sin detectar al jugador | Coste gráfico base |
| E2, persecución | Veinte guardias en cámara, persiguiendo y agrupados | Overdraw, sombras y navegación |
| E3, dispersos | Guardias a varias distancias, parte fuera de cámara | Eficacia del LOD y del culling |

Los guardias empiezan en `Return`. La captura comienza cuando se confirme el estado previsto.

### 7.3 Pasos antes y después

1. Comprobar que el proyecto compila y que los guardias completan sus transiciones. Sin esto no hay línea base válida.
2. Generar la build «antes» y capturar tres repeticiones de cada escenario.
3. Guardar las capturas, una imagen desde la misma cámara y el identificador de la versión.
4. Diagnosticar con la sección 3 y elegir una sola optimización.
5. Aplicarla, generar la build «después» y repetir las mismas capturas.
6. Comparar mediana y percentil 95. Profile Analyzer puede comparar los datos de CPU.
7. Volver a ejecutar la build «antes» una vez. Si sus tiempos han cambiado de forma apreciable, repetir la comparación: puede haber variación térmica.
8. Conservar o revertir según la sección 8. La versión aceptada es la nueva línea base.

### 7.4 Datos y herramientas

| Herramienta | Datos que se registran |
|---|---|
| Profiler, CPU Usage | Hilos principal y de render, animación, navegación, scripts, `GC Alloc` |
| Profiler, Rendering | SetPass Calls, Draw Calls, triángulos, Shadow Casters |
| Rendering Debugger | Tiempos totales de CPU y GPU; overdraw |
| Frame Debugger | Orden de pases, lotes y motivo de su ruptura |

El desglose de GPU por pase depende de la plataforma. Si Unity no lo ofrece, usar el perfilador del fabricante de la GPU. Sin él solo se puede validar el total de GPU, no cada partida.

Frame Debugger y Overdraw se usan en sesiones separadas, porque alteran los tiempos.

## 8. Criterios de decisión

Una optimización se conserva si cumple todo lo siguiente:

- La métrica de la sección 4 mejora en el escenario al que va dirigida.
- La mejora de tiempo supera la variación entre las tres repeticiones de la línea base.
- Los otros escenarios no empeoran más allá de esa variación.
- `GC Alloc` no aumenta y el comportamiento de los guardias no cambia.
- El responsable visual acepta la comparación de imágenes y una revisión en movimiento.

Si falla algún punto, se revierte. Una bajada de Draw Calls sin mejora de tiempo no basta.

El objetivo se alcanza cuando el percentil 95 de CPU y el de GPU quedan en 16,6 ms o menos en los tres escenarios. Como la build de desarrollo añade sobrecoste, se comprobará al final el tiempo de frame en una build sin opciones de desarrollo.

## 9. Orden de trabajo

1. Elegir el dispositivo, validar los guardias y capturar la línea base.
2. Diagnosticar el límite y seguir la rama correspondiente:
   - **CPU, hilo principal:** L2, L3 y B3.
   - **CPU, hilo de render:** B1, B2, S1, S2 y S4.
   - **GPU:** P1, S1, S3, S4, O1, L1 y O2. Dejar O3 para el final, porque afecta a toda la imagen.
3. Medir tras cada cambio y repetir el diagnóstico, ya que el límite puede desplazarse.
4. Detenerse al cumplir el objetivo: más recortes solo añadirían coste visual.

## 10. Pendiente de confirmar

- Dispositivo de referencia y resolución de salida.
- Triángulos, huesos y materiales por guardia.
- Luces, posprocesado y modo de render actuales.
- Distancia habitual entre cámara, jugador y guardias.

Estos datos pueden cambiar los valores iniciales y las prioridades, pero no el método de medición.