# Guía de operación: organizador modular de escritorio

Guía breve para la muestra: bandeja, vaso, llave de unión y página para componer el conjunto.

## 1. Estado y forma de leer la guía

La muestra no es el producto comercial entero. No hay ensayos, ventas ni presupuestos aportados, y el resultado de la galga está pendiente. **No se vende ni se envía nada hasta cerrar la lista de la sección 10.**

- **[Fuente: documento]**: dato recogido en el material aportado, con el documento al que se atribuye. No se ha vuelto a verificar aquí.
- **[Diseño]**: medida o límite elegido para la muestra. No es un resultado medido.
- **[Supuesto]**: propuesta o dato sin respaldo en el material. Se indica quién lo revisa.

Los pasos sin etiqueta son propuestas propias; los revisa el técnico de producto.

### Documentos citados

El material no trae títulos exactos ni enlaces, y esta guía no admite direcciones web. En su lugar se indica cómo localizar cada documento. **La atribución a cada norma y sus referencias son [Supuesto]: las confirma el abogado en el texto oficial vigente.**

| Documento | Qué respalda | Cómo localizarlo |
|---|---|---|
| Formlabs, recomendación de holguras | 0,2 mm en piezas pequeñas | Web de Formlabs; título exacto no aportado |
| Orbitkey, ficha de Grid y Grid Mini | Precios de referencia | Tienda de Orbitkey; fecha de consulta no aportada |
| Ley de consumidores: Real Decreto Legislativo 1/2007 | 14 días, reembolso y garantía | BOE, referencia BOE-A-2007-20555 |
| Reglamento (UE) 2023/988, de seguridad general de los productos | Identificación del fabricante y seguridad | EUR-Lex, número CELEX 32023R0988 |

El dueño archiva una copia fechada de cada documento antes de enviar la guía a revisión.

## 2. Avisos de seguridad

> **Pieza pequeña.** La llave es una pieza pequeña, no apta para menores de 3 años. Mantenla fuera de su alcance, también al montar, desmontar y guardar.

> **Desliza, no levantes.** El conjunto unido se desliza sobre la mesa; no se levanta. La llave es lisa y no retiene en vertical. Para trasladarlo, vacíalo y desmóntalo.

Los dos avisos deben aparecer en la página, en las instrucciones y en la caja **[Supuesto]**. El abogado revisa su texto y ubicación.

## 3. Medidas de referencia

| Parámetro | Valor | Condición | Origen |
|---|---|---|---|
| `paso` | 60 mm | Valor único de la muestra | [Diseño] |
| `cuerpo` | 59,6 mm por unidad | Deja 0,4 mm entre módulos | [Diseño] |
| `boca` | 8 mm | Tolerancia sin medir | [Diseño] |
| `fondo` | 12 mm | Tolerancia sin medir | [Diseño] |
| `hondo` | 4 mm | Tolerancia sin medir | [Diseño] |
| `alto` | 16 mm | Tolerancia sin medir | [Diseño] |
| `holgura` | 0,2 mm por lado | La galga prueba de 0,1 a 0,4 mm | [Fuente: Formlabs, recomendación de holguras]; aplicarla por lado es [Supuesto] |
| Entrada de la llave | 3,8 mm por ranura | No llega a los 4 mm de `hondo` | [Diseño] |
| Llave en la boca | 7,6 mm | Cambia con `holgura` | Cálculo |
| **Llave en el extremo real** | **11,4 mm** | Es lo que se mide | Cálculo |
| Llave a 4 mm de profundidad | 11,6 mm | Ancho teórico; no existe en la pieza | Cálculo |

**Al medir la llave:** se ensancha 1 mm por cada milímetro que entra y termina a 3,8 mm: 7,6 + 3,8 = 11,4 mm. **No rechaces una llave porque su extremo mida 11,4 mm** en vez de 11,6.

El técnico de producto revisa las medidas y fija la tolerancia admisible, aún sin definir. Todos los módulos llevan ranuras iguales, así que cualquier lado encaja con otro mediante la llave.

## 4. Prueba de encaje con la galga, antes de fabricar

Esta prueba es obligatoria antes de imprimir módulos. La galga tiene cuatro ranuras y todas se prueban con la misma llave.

| Ranura | Holgura por lado | Boca calculada | Fondo calculado, a 4 mm |
|---|---|---|---|
| 1 | 0,1 mm | 7,8 mm | 11,8 mm |
| 2 | 0,2 mm | 8,0 mm | 12,0 mm |
| 3 | 0,3 mm | 8,2 mm | 12,2 mm |
| 4 | 0,4 mm | 8,4 mm | 12,4 mm |

Las holguras son **[Diseño]**. Boca y fondo son un cálculo propio que debe contrastarse con el archivo de la galga.

1. Imprime la galga y una llave con el material, la impresora y los ajustes previstos para los módulos.
2. Deja enfriar las piezas y retira restos sueltos, sin lijar la zona de encaje.
3. Mide la llave y anota las medidas: unos 7,6 mm en la boca y 11,4 mm en el extremo. El encaje lo decide la galga.
4. Prueba la llave a mano en las ranuras, de la 1 a la 4, sin herramientas ni golpes.
5. Elige **la menor holgura que entre a mano sin forzar**.
6. Comprueba que el techo de la ranura sale limpio sin soportes. Es un **[Supuesto]** por validar.
7. Anota fecha, material, impresora, ajustes y ranura elegida.

**Decisión:**

- **La menor es la ranura 2:** se mantiene `holgura` = 0,2 mm.
- **La menor es otra:** se cambia `holgura`, se regenera la llave y se prueba en una ranura de módulo antes de seguir.
- **No entra en ninguna:** no se fabrica. El técnico de producto revisa ajustes y diseño, y se repite la prueba.

**Para recalcular la llave:** resta dos veces la `holgura` a la `boca` y al `fondo`. Para el extremo real, suma al ancho en la boca los milímetros que entra la llave. Si cambia `holgura`, confirma esa entrada en el archivo de la llave.

La galga se repite al cambiar de material, impresora o ajustes **[Supuesto; revisa el técnico de producto]**.

## 5. Fabricar y comprobar

Se propone imprimir bajo pedido solo módulos y llaves estándar, sin personalización **[Supuesto; revisa el técnico de producto]**.

1. Confirma que hay una prueba de galga válida para ese material, impresora y ajustes.
2. Imprime las piezas del pedido. El conjunto lleva una bandeja, un vaso y una llave.
3. Revisa que no haya grietas, deformaciones, rebabas ni bordes cortantes.
4. Comprueba a mano que cada llave entra en las ranuras que va a unir, sin forzar.
5. Une los módulos sobre una mesa y deslízalos. No deben separarse en horizontal.
6. Desmonta y aparta las piezas aprobadas. Una pieza que falla no se envía: se repite y se anota la causa.

## 6. Embalar y enviar

Se propone una caja de cartón reutilizable para la devolución **[Supuesto]**. El técnico de producto comprueba su resistencia con un envío de prueba.

**Contenido de la caja del conjunto:**

- Una bandeja y un vaso, desmontados e inmovilizados.
- Una llave contada, en su bolsa.
- Instrucciones de montaje con los dos avisos de la sección 2.
- Nombre o marca del fabricante, dirección postal y dirección electrónica.
- Pasos para devolver el pedido.

**Antes de cerrar:** compara el contenido con el pedido, cuenta las llaves y agita la caja con suavidad para detectar piezas sueltas.

**Al enviar:** entrega al transportista solo los datos necesarios, guarda el justificante y avisa al comprador. No prometas un plazo: no hay transportista ni plazo confirmado.

El envío está incluido solo en el conjunto. En piezas sueltas, su coste debe mostrarse antes de comprar **[Supuesto; revisa el abogado]**.

## 7. Devoluciones e incidencias

El comprador dispone de **14 días naturales** para devolver y obtener el reembolso íntegro **[Fuente: Ley de consumidores, Real Decreto Legislativo 1/2007]**. Se propone aplicarlo también a lo fabricado bajo pedido **[Supuesto]**. El abogado revisa el inicio del plazo, los portes y el plazo de reembolso.

1. Recibe la solicitud por el contacto indicado en la caja y confirma por escrito que ha llegado.
2. Envía las instrucciones de devolución. No exijas un motivo para desistir **[Supuesto; revisa el abogado]**.
3. Al recibir la caja, cuenta los módulos y las llaves.
4. Revisa bordes, ranuras y encaje, y clasifica las piezas según la tabla.
5. Tramita el reembolso y avisa al comprador. No depende de que la pieza pueda revenderse **[Supuesto; revisa el abogado]**.

| Estado recibido | Destino propuesto [Supuesto] |
|---|---|
| Intacto y completo | Repetir la comprobación de la sección 5 y revender |
| Dañado o gastado | No revender; apartar y anotar la causa |
| Falta una pieza | Avisar al comprador y consultar al abogado antes de aplicar descuentos |
| Defecto o riesgo de seguridad | Parar las piezas afectadas y avisar al técnico de producto y al abogado |

Los productos defectuosos se tratan aparte del desistimiento, por la garantía legal de la sección 10.

## 8. Página para componer el conjunto

Todo este apartado es **[Supuesto]**; lo revisa el equipo técnico.

- **Alojamiento:** la página se enseña desde el equipo del dueño, en fotos o por videollamada. No se publica en Internet. Cualquier publicación requiere consultar antes en el equipo técnico.
- **Vigilancia:** antes de cada demostración, comprobar que abre, que compone bandeja, vaso y llave, y que muestra el precio y los avisos correctos.
- **Fallos:** usar fotos de la muestra, anotar el error y corregirlo antes de la siguiente demostración.
- **Soporte:** el dueño atiende las dudas en la misma conversación.

## 9. Precio y margen de trabajo

Los precios incluyen IVA y son hipótesis **[Supuesto]**; los revisa el dueño tras el experimento. Bandeja, 14 €; vaso, 10 €; llave, 2 €. **Conjunto: 24 €**, frente a 26 € por separado.

| Coste por conjunto [Supuesto] | Rango |
|---|---|
| Material | 1–2 € |
| Impresión | 2–5 € |
| Embalaje | 1–2 € |
| Envío | 4–6 € |
| Reserva para devoluciones | 1–2 € |
| **Total** | **9–17 €** |

Con un IVA del 21 %, 24 € dejan 19,83 €. Tras los costes quedan entre 2,8 y 10,8 € por conjunto. **Faltan comisiones de pago, atención y publicidad**, así que no es beneficio. El dueño pide presupuestos para sustituir los costes supuestos.

Como referencia, Orbitkey Grid cuesta 42 dólares y su Mini, 26, ambos con tapa y separadores **[Fuente: Orbitkey, ficha de Grid y Grid Mini]**. Eso muestra oferta, no demanda en España.

## 10. Obligaciones y revisión profesional

**Norma de consumo.** Los 14 días y la garantía se apoyan en el texto refundido de la Ley General para la Defensa de los Consumidores y Usuarios, **Real Decreto Legislativo 1/2007**. El abogado puede empezar por estos artículos **[Supuesto: el material no los cita]**:

- **Desistimiento:** artículos 102 a 108. Incluyen excepciones (103), plazo (104), reembolso (107) y portes de devolución (108).
- **Garantía legal:** artículos 114 y siguientes. El 120 fijaría tres años desde la entrega para productos nuevos.

| Tema | Qué se sabe | Qué falta | Quién revisa |
|---|---|---|---|
| Devolución | 14 días naturales y reembolso íntegro [Fuente: Real Decreto Legislativo 1/2007] | Plazos, portes, descuentos y efecto de fabricar bajo pedido | Abogado |
| Garantía | Tres años, según el mismo texto [Supuesto] | Plazo vigente, reparación, sustitución y texto para el comprador | Abogado |
| Identificación | La oferta muestra de forma clara y visible el nombre o marca del fabricante y sus direcciones postal y electrónica [Fuente: Reglamento (UE) 2023/988] | Quién figura como fabricante; repetirlo en la caja es propuesta | Abogado |
| Seguridad general | Se supone aplicable el Reglamento (UE) 2023/988 [Supuesto] | Documentación y advertencias | Abogado |
| Seguridad física | No hay ensayos aportados | Bordes, piezas pequeñas, estabilidad y material | Técnico de producto |
| Datos personales | Se suponen aplicables el RGPD y la LOPDGDD [Supuesto] | Privacidad, conservación y contratos de encargado | Abogado |
| Marca y licencias | Sin comprobación aportada | Uso de la marca y licencias de diseño | Abogado |
| IVA y precio | 21 % usado en el cálculo [Supuesto] | Tipo y tratamiento aplicables | Asesor fiscal |

**Datos personales [Supuesto; revisa el abogado].** Para vender, pedir solo nombre, dirección, contacto y pedido. El cobro se haría mediante un proveedor externo, sin guardar datos de tarjeta. En el experimento no se piden dirección ni datos de pago.

**Lista de salida: todo debe estar cerrado antes de vender**

1. Galga probada y holgura elegida.
2. Revisión del técnico de producto terminada.
3. Envío de prueba superado.
4. Revisión del abogado terminada, con normas y artículos confirmados.
5. IVA confirmado por el asesor fiscal.
6. Costes reales recogidos.
7. Experimento con resultado de seguir.

## 11. Experimento de lanzamiento

**Primer canal:** mensajes directos, uno a uno, a contactos propios y conocidos suyos que teletrabajan en casa en España. Sin publicidad ni segundo canal. El dueño decide y envía cada mensaje **[Supuesto]**.

**Hipótesis:** quien teletrabaja en casa reservará el conjunto a 24 €, IVA incluido, sin conocer la marca.

| Elemento | Definición |
|---|---|
| Duración | 14 días |
| Participantes | 20 personas que teletrabajan en casa |
| Qué ven | La muestra, en fotos o videollamada, con el precio de 24 € |
| Métrica | Reservas sin cobro, confirmadas por escrito con conjunto, precio y nombre |
| **Número que decide** | **Al menos 5 reservas entre las 20 personas, al día 14** |

Duración, participantes y umbral son **[Supuesto]**. Los revisa el dueño antes de empezar.

- **5 o más reservas:** seguir. El siguiente supuesto por validar es el pago real de desconocidos.
- **4 o menos:** parar y revisar precio u oferta antes de fabricar.
- **Menos de 20 personas han visto la oferta:** resultado incompleto; no se usa para aprobar la fabricación.

No cuentan los «me gusta» ni los «me interesa».

**Mensaje propuesto:**

> Hola. Estoy probando una idea: un organizador modular para el escritorio de casa, con bandeja, vaso y una llave que los une. El conjunto costaría 24 €, IVA y envío incluidos.
>
> ¿Te lo enseño en fotos o por videollamada? Después me dices si lo reservarías. No hay pago ni obligación de compra, y un «no» me ayuda igual.
>
> Aviso: la llave es una pieza pequeña, no apta para menores de 3 años. El conjunto se desliza sobre la mesa, no se levanta.

**Registro:** anota un código por persona, la fecha en que vio la oferta, su decisión y el motivo. Guarda aparte los nombres de las reservas, con acceso solo del dueño. Antes de empezar, el abogado revisa la información de privacidad y el plazo de borrado.

**Límite:** una reserva sin pago indica intención, no venta, y los conocidos pueden responder por cortesía.

## 12. Próximo paso

Imprimir la galga y una llave, y registrar la holgura elegida. En paralelo, enviar la sección 10 y la tabla de documentos citados al abogado, y sus puntos respectivos al técnico de producto y al asesor fiscal.