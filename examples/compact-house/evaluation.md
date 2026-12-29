# A conceptual house of 120 m2 on two floors: records

Made automatically from the records of the project. Texts of employees and of the evaluator stay in the language of the request.

## Request

> Quiero diseñar conceptualmente una vivienda moderna de 120 metros cuadrados con dos plantas.

## Technology

| Option | Score | Blockers | Proof |
| --- | --- | --- | --- |
| OpenSCAD con planos SVG | 4.174 | - | La fábrica abre el modelo en OpenSCAD y mide sus dimensiones exteriores |
| FreeCAD BIM | 3.609 | No está instalado y la fábrica no tiene un tipo de entregable que abra o compruebe un modelo de FreeCAD; FreeCAD is absent on this machine | Ninguna disponible aquí |
| Recorrido 3D en Godot | 3.478 | - | La fábrica ejecuta el proyecto y sus pasos |
| Blender | 3.435 | - | Es instalable, pero la fábrica no tiene comprobación para sus escenas |

## Sources of the research

- e1: [Sección SUA 1 Seguridad frente al riesgo de caídas — CTE DB-SUA](https://normatia.com/es/normativa/cte-db-sua/2022/seccion-sua-1-seguridad-frente-al-riesgo-de-caidas)
- e2: [Escaleras seguras en el hogar / Consumer](https://www.consumer.es/?p=29588)
- e3: [Comprehensive guide to the schematic design phase in architecture](https://revizto.com/en/schematic-design-guide/)
- e4: [VIVIENDA UNIFAMILIAR DE 120 m2.DWG](https://montece.gumroad.com/l/rparn)
- e5: [Arquitectura bioclimática - Wikipedia, la enciclopedia libre](https://es.wikipedia.org/wiki/Arquitectura_bioclim%C3%A1tica)
- e6: [The Modern Home Design Process / Phase 02: Schematic Design](https://www.theupstudio.com/architectureprocess/schematicdesign)

## What the drafts decided

Each sentence cites a source of the list, or `idea` when it is an assumption.

| Task | Decision or claim | Based on |
| --- | --- | --- |
| programa | Planta baja (supuesto a validar): como familia de 3-4 personas, quiero salón-comedor, cocina, aseo, entrada y escalera, para convivir abajo. Comprobación: el plano rotula las cinco piezas y propone unos 60 m². | idea |
| programa | Planta alta (citado de un proyecto comparable): 60 m² con tres dormitorios, el principal con baño propio, y un baño compartido. Supuesto a validar: ese reparto sirve a 3-4 personas. Comprobación: las cinco piezas aparecen rotuladas. | e4 |
| programa | Como residente, quiero una escalera segura, para moverme entre plantas. Comprobación: contrahuella máxima de 20 cm, huella mínima de 22 cm y ancho mínimo de 80 cm, acotados en plano. | e1, e2 |
| programa | Como residente, quiero protección solar según la estación, para evitar sobrecalentamiento en verano y aprovechar el sol en invierno. Comprobación: una sección muestra ambos soles; la orientación de la parcela es un supuesto a validar. | e5 |
| programa | Como fundador, quiero una muestra pequeña, para juzgar el concepto. Comprobación: incluye dos plantas con distribución, puertas y ventanas, más una tabla de superficies propuesta que suma 120 m². | idea, e3 |
| programa | Fuera de alcance (propuesta): proyecto de ejecución, cálculo estructural, instalaciones, presupuesto, licencias y producto comercial completo. Comprobación: la muestra lista estas exclusiones y se rotula como conceptual. | idea |
| criterios | Propuesta de diseño: escalera interior recta de 16 contrahuellas para salvar 3,00 m entre plantas (altura supuesta, por validar) en la vivienda de dos plantas y 120 m² planteada por el fundador. | idea |
| criterios | Cálculo propio: 300 cm ÷ 16 = 18,75 cm por contrahuella, 1,25 cm por debajo del máximo citado de 20 cm. Comparación preliminar, no declaración de conformidad. | e1 |
| criterios | Propuesta: huella de 28 cm, 6 cm sobre el mínimo citado de 22 cm, medida según la dirección de la marcha. Cálculo propio: 15 huellas × 28 cm = 4,20 m de desarrollo horizontal. | e1, e2 |
| criterios | Propuesta: ancho útil de 90 cm, 10 cm sobre el mínimo de 80 cm que recomienda Consumer, fuente divulgativa. El extracto del CTE aportado no fija ancho; debe verificarse en la norma completa. | e2, e1 |
| criterios | Supuestos por validar por un técnico colegiado: altura real entre acabados, altura libre de paso, mesetas, barandillas, pasamanos, hueco de forjado y estructura. Los extractos no cubren estos límites; nada se declara conforme sin su revisión. | idea, e1 |
| distribucion | Propuesta: envolvente exterior 10,00×6,00 m por planta, 120 m² construidos en total. Origen en esquina suroeste, sur en y=0. Supuestos por validar: muros exteriores de 0,30 m y tabiques de 0,10 m; interior 9,40×5,40 m. | idea |
| distribucion | Propuesta, planta baja (x/y/ancho/fondo en m): salón-comedor 3,70/0,30/6,00/3,30=19,80 m²; cocina 0,30/0,30/3,30/3,30=10,89 m²; aseo 2,00/3,70/1,60/2,00=3,20 m²; lavadero 0,30/3,70/1,60/2,00=3,20 m². | idea |
| distribucion | Propuesta, planta baja (x/y/ancho/fondo): entrada-paso 3,70/3,70/6,00/1,00; escalera 4,60/4,80/4,20/0,90; arranque 8,80/4,70/0,90/1,00; rincón oeste 3,70/4,70/0,90/1,00. Acceso por fachada este. Cálculo: útil 48,67 + muros, tabiques y barandilla 11,33 = 60 m². | idea |
| distribucion | Propuesta, planta alta (x/y/ancho/fondo), con el programa del proyecto comparable: principal 0,30/0,30/4,30/3,30=14,19 m²; dormitorios 4,70/0,30/2,45/3,30 y 7,25/0,30/2,45/3,30=8,085 m² cada uno; baño propio 0,30/3,70/1,60/2,00 y compartido 2,00/3,70/1,60/2,00=3,20 m² cada uno. | e4, idea |
| distribucion | Propuesta, planta alta (x/y/ancho/fondo): pasillo 3,70/3,70/6,00/1,00; escalera 4,60/4,80/4,20/0,90; desembarco 3,70/4,70/0,90/1,00; armario 8,90/4,80/0,80/0,90. Cálculo: útil 48,16 + muros, tabiques y barandilla 11,84 = 60 m². | idea |
| distribucion | Propuesta: escalera idéntica en ambas plantas, x 4,60–8,80 e y 4,80–5,70, subiendo hacia el oeste. Baños superiores exactamente sobre lavadero y aseo. Por validar por técnico: estructura, hueco de forjado, instalaciones y dormitorios de 2,45 m. | idea |
| volumen | Propuesta, cotas z desde la base (m): forjado de suelo 0,00–0,30; intermedio 3,00–3,30; cubierta plana 6,00–6,30. Altura libre 2,70 por planta; suma 0,30+2,70+0,30+2,70+0,30=6,30. A 1:100: 63 mm de alto. Cantos por validar por técnico. | idea |
| volumen | Propuesta: volumen 10,00×6,00 m, muros exteriores 0,30 m y tabiques 0,10 m; a 1:100, 100×60 mm, 3 mm y 1 mm. Muros penetran 0,05 m en forjados para no dejar caras abiertas. Grosores por validar. | idea |
| volumen | Propuesta, huecos sur (x; z, en m). Baja: cocina 1,00–2,80; 1,30–2,50 y salón 4,70–8,70; 0,30–2,50. Alta, todos z 4,20–5,50: principal 1,40–3,50; dormitorios 5,20–6,60 y 7,80–9,20. | idea |
| volumen | Propuesta, huecos norte (x; z, en m). Baja, z 1,70–2,50: lavadero 0,80–1,40 y aseo 2,50–3,10. Alta, z 4,70–5,50: baños en las mismas x y escalera 5,70–7,70. | idea |
| volumen | Propuesta, fachada este (y; z, en m): puerta de acceso 3,75–4,65; 0,30–2,40 y ventana del pasillo superior 3,90–4,50; 4,20–5,50. Fachada oeste: ciega, sin huecos. Ventilación e iluminación por validar. | idea |
| volumen | Propuesta: dos aleros sur, x 0,00–10,00, vuelo 0,60 m (y −0,60 a 0,00), z 3,00–3,30 y 6,00–6,30, prolongando los forjados. Buscan bloquear sol alto estival y admitir el bajo invernal; eficacia por validar según latitud. | idea, e5 |

## Corrections of the plan before its approval

- Los planos deben recibir los huecos definidos en volumen para coincidir con la maqueta, y falta la seccion con sol de verano e invierno que promete el programa

## Team

| Employee | Work |
| --- | --- |
| startup-product-manager | programa |
| arquitectura-tecnico | criterios, superficies, memoria |
| arquitectura-proyectista | distribucion, plano-baja, plano-alta, seccion |
| arquitectura-maquetista | volumen, maqueta, maqueta-interior |

## Files

| File | Level | Evidence or problems |
| --- | --- | --- |
| planta-baja.svg | structure verified | opened in Chromium (drawings) 1248 without errors |
| planta-alta.svg | structure verified | opened in Chromium (drawings) 1248 without errors |
| seccion.svg | structure verified | opened in Chromium (drawings) 1248 without errors |
| maqueta-vivienda.scad | works: verified in its tool | 3 steps passed in OpenSCAD 2021.01 |
| maqueta-interior.scad | works: verified in its tool | 3 steps passed in OpenSCAD 2021.01 |
| cuadro-superficies.csv | structure verified | - |
| memoria-concepto.md | structure verified | - |

## Steps played in the real tool

| File | Step | Result | Measured |
| --- | --- | --- | --- |
| maqueta-vivienda.scad | size-x | passed | x measures 100.0 mm (expected 100 mm) |
| maqueta-vivienda.scad | size-y | passed | y measures 66.0 mm (expected 66 mm) |
| maqueta-vivienda.scad | size-z | passed | z measures 63.0 mm (expected 63 mm) |
| maqueta-interior.scad | size-x | passed | x measures 220.0 mm (expected 220 mm) |
| maqueta-interior.scad | size-y | passed | y measures 60.0 mm (expected 60 mm) |
| maqueta-interior.scad | size-z | passed | z measures 30.0 mm (expected 30 mm) |

## Every look of the evaluator

| Look | Corrected before it | Function | Visual | Experience | Not accepted |
| --- | --- | --- | --- | --- | --- |
| first-pass | - | 3 | 2 | 3 | maqueta-interior.scad: Desde arriba se ven los tabiques, puertas y escalera de cada planta. |
| after-repair | maqueta-interior, maqueta, plano-baja, plano-alta, memoria | 4 | 3 | 3 | nothing |

## Criteria, last look

| File | Criterion | Verdict | Proof |
| --- | --- | --- | --- |
| planta-baja.svg | Cada estancia muestra nombre y superficie legibles sin solaparse. | pass | planta-baja.png: las 8 zonas muestran nombre y superficie legibles, y ningún rótulo pisa a otro. Queda muy justo: 'Rincón oeste' roza el tabique y el inicio de la escalera, y 'Escalera · 3,78 m²' sobresale de su fondo blanco y toca una huella discontinua. |
| planta-baja.svg | Las cotas exteriores dicen 10,00 m y 6,00 m. | pass | planta-baja.png: cota inferior '10,00 m' y cota izquierda '6,00 m', ambas en negrita y entre caras exteriores. |
| planta-baja.svg | Se llega a todas las estancias desde la entrada. | pass | planta-baja.png: el acceso este abre a la entrada-paso. De ahí se pasa por hueco o puerta al aseo, al salón, a la cocina desde el salón y al lavadero desde la cocina. Arranque y rincón oeste están abiertos al paso. |
| planta-baja.svg | Ventanas y puertas exteriores están en las posiciones fijadas en volumen. | pass | Los huecos de planta-baja.svg coinciden con las listas de maqueta-vivienda.scad: cocina x 1,00-2,80 m, salón 4,70-8,70 m, lavadero 0,80-1,40 m, aseo 2,50-3,10 m y puerta este y 3,75-4,65 m. |
| planta-alta.svg | La escalera coincide con la de la planta baja. | pass | Ambos SVG usan el mismo rectángulo de escalera (x=610, y=180, 420 × 90) y la misma barandilla. En las imágenes ocupa la misma posición, con 'Sube' hacia el oeste y 'Baja' hacia el este. |
| planta-alta.svg | Cada dormitorio tiene ventana, nombre y superficie. | pass | planta-alta.png: Dormitorio principal 14,19 m² con ventana de 2,10 m; Dormitorio 2 y Dormitorio 3, 8,085 m² cada uno con ventana de 1,40 m. Todo rotulado y legible. |
| planta-alta.svg | Las cotas exteriores dicen 10,00 m y 6,00 m. | pass | planta-alta.png: cota inferior '10,00 m' y cota izquierda '6,00 m', legibles y en negrita. |
| planta-alta.svg | Ventanas y puertas exteriores están en las posiciones fijadas en volumen. | pass | Los siete huecos de planta-alta.svg coinciden con maqueta-vivienda.scad: sur 1,40-3,50, 5,20-6,60 y 7,80-9,20 m; norte 0,80-1,40, 2,50-3,10 y 5,70-7,70 m; este 3,90-4,50 m. No hay puertas exteriores en esta planta. |
| seccion.svg | Cotas: 6,30 m de alto total, 2,70 m libres por planta y alero de 0,60 m. | pass | seccion.png: '6,30 m alto total', '2,70 m libres' en cada planta y 'Alero 0,60 m', con sus líneas de cota. |
| seccion.svg | El sol alto y el bajo se distinguen y se rotulan como esquema según latitud supuesta. | pass | seccion.png: sol alto en líneas naranjas continuas (≈ 73°) y sol bajo en bandas azules discontinuas (≈ 27°), ambos con el texto 'Esquema según latitud supuesta (40° N)'. |
| maqueta-vivienda.scad | Se distinguen dos plantas, huecos, aleros al sur y cubierta plana. | pass | maqueta-vivienda.png: se ven dos plantas separadas por el alero intermedio, ventanas y puerta rehundidas, dos aleros terracota en la fachada sur y cubierta plana. |
| maqueta-vivienda.scad | Las medidas son parámetros con nombre al inicio del archivo. | pass | maqueta-vivienda.scad abre, tras la descripción, con bloques de parámetros con nombre: largo_cuerpo, fondo_cuerpo, altura_libre, vuelo_alero, listas de huecos y carpintería, antes de cualquier módulo. |
| maqueta-vivienda.scad | Muros, carpintería, aleros y cubierta se distinguen por color; no se usan los colores por defecto. | pass | maqueta-vivienda.png: muros gris cálido, carpintería antracita, aleros terracota y cubierta pizarra. El archivo define variables color_* para cada pieza. |
| maqueta-interior.scad | Desde arriba se ven los tabiques, puertas y escalera de cada planta. | pass | maqueta-interior.png: vista cenital con tabiques morados, hojas de puerta azules y escalera a franjas en ambas plantas. El hueco de la entrada apenas se lee, porque el umbral tiene el mismo gris que el muro. |
| maqueta-interior.scad | Los tabiques coinciden con los planos. | pass | Las caras de maqueta-interior.scad (central 36, baños 19, paso 36, principal 46, dormitorios 71,5, armario 88/47 mm) equivalen a las coordenadas de los tabiques en los dos SVG. La imagen muestra la misma distribución. |
| maqueta-interior.scad | Suelo, muros y escalera se distinguen por color. | pass | maqueta-interior.png: suelo beige, muros exteriores grises, tabiques morados y escalera en franjas rojas y naranjas. |
| cuadro-superficies.csv | Las superficies coinciden con los planos. | pass | Las 17 filas de estancia de cuadro-superficies.csv repiten las cifras de los planos. Los totales útiles de 48,67 y 48,16 m² también coinciden y cuadran con la suma. |
| cuadro-superficies.csv | La superficie construida suma 60 + 60 = 120 m2. | pass | cuadro-superficies.csv: 60.00 en planta baja, 60.00 en planta alta y total de vivienda 120.00 con el cálculo '60.00 + 60.00'. |
| memoria-concepto.md | Separa datos citados, decisiones de diseño y supuestos. | pass | memoria-concepto.md define y aplica las etiquetas [Dato citado], [Diseño], [Cálculo] y [Supuesto] en sus apartados. |
| memoria-concepto.md | Dice que no es un proyecto técnico ni sirve para construir. | pass | memoria-concepto.md, bloque Alcance: 'No es un proyecto técnico ni sirve para construir'. La conclusión lo repite: 'No debe usarse para construir'. |

## Scores, last look

| Axis | Score of 5 | Why |
| --- | --- | --- |
| experience | 3 | Norte, acceso, recorridos, escala gráfica y notas permiten entender la casa sin ayuda, y la memoria aclara sus límites. Restan claridad la entrada poco visible en la maqueta interior, los rótulos mínimos y unas referencias citadas sin localizar. |
| function | 4 | Las medidas de las dos maquetas pasan los seis controles, y huecos, tabiques, escalera y superficies coinciden entre archivos. Queda una incoherencia: el ventanal del salón tiene tres hojas en la maqueta exterior y dos en el plano. |
| visual | 3 | Los planos tienen jerarquía, mobiliario a escala y estilo común, y la maqueta exterior se entiende de un vistazo. Faltan retoques visibles: en la sección el título del perfil choca con 'Notas', 'Baño compartido' pisa el tabique, los textos secundarios son diminutos y la maqueta interior sale pequeña, con 'Sube' y 'Armario' casi ilegibles. |

## What the evaluator would still change

- `seccion.svg`: Separar el título 'Perfil longitudinal de la escalera (a mitad de escala)' del bloque 'Notas', que se solapan en la imagen: partirlo en dos líneas o desplazar las notas al menos 40 unidades a la derecha.
- `maqueta-interior.scad`: Acercar la cámara cenital (bajar $vpd de 640 a unos 400, comprobando el encuadre) y ampliar 'Sube', 'Baja' y 'Armario', sacándolos a una zona libre si no caben, para que se lean en la imagen.
- `maqueta-interior.scad`: Dar al umbral de la puerta de entrada el color del suelo y añadir el rótulo 'Acceso', porque desde arriba el muro este parece continuo y no se ve por dónde se entra.
- `planta-baja.svg`: Dibujar el ventanal de 4,00 m con dos montantes que marquen tres hojas iguales, como en maqueta-vivienda.scad, en lugar del único montante central.
- `planta-alta.svg`: Partir 'Baño compartido' en dos líneas y recolocar su superficie, porque el nombre invade el tabique del pasillo; dar también margen a '0,80 × 0,90 m' en el armario.
- `memoria-concepto.md`: Añadir título y enlace o referencia completa del proyecto comparable, del artículo de Consumer y del extracto del CTE, para que cada [Dato citado] se pueda comprobar.

## Consumption

| Who | Generations or turns | Input tokens | Output tokens |
| --- | --- | --- | --- |
| Employees and evaluator | 39 | 647,705 | 175,828 |
| Director, 2 sessions | 44 | 127,780 new, 1,548,353 from cache | 20,085 |

Duration of the Director sessions: 31 minutes. Model: Claude Opus 5.6 through Claude Code.
