// Llave lisa de doble cola de milano
// Une dos módulos vecinos: cada mitad entra en la ranura de uno de ellos.
// Vista desde arriba tiene forma de pajarita simétrica.
// Todas las medidas están en milímetros.
//
// Ejes: x = ancho, y = largo (de un módulo al otro), z = alto.
//
// Impresión: de pie, apoyada en z = 0, sin soportes. La sección es igual
// en toda la altura, así que no hay voladizos.
// Por validar con una galga impresa: la holgura por lado.
//
// Límite del diseño: la llave no retiene en vertical. Impide que los módulos
// se separen en horizontal; para mover el conjunto, se desmonta.

/* [Retícula] */
paso = 60;            // Distancia entre centros de módulos vecinos
cuerpo = 59.6;        // Lado de un módulo de una unidad

/* [Ranura de los módulos] */
// Deben coincidir con las medidas de la bandeja.
boca = 8;             // Anchura en la cara exterior
fondo = 12;           // Anchura en la parte más profunda
hondo = 4;            // Profundidad desde la cara exterior
alto_ranura = 16;     // Altura desde la base del módulo

/* [Llave] */
holgura = 0.2;        // Holgura por lado, medida en el ancho
largo = 8;            // Largo total, de extremo a extremo
alto = 15;            // Altura total, menor que la de la ranura
pared = 2;            // Grosor mínimo admitido en el cuello macizo

// Medidas derivadas
separacion = paso - cuerpo;                  // Cuello recto central: 0,4
pendiente = (fondo - boca) / 2 / hondo;      // Avance por lado: 0,5
entrada = (largo - separacion) / 2;          // Entrada en cada ranura: 3,8
ancho_cuello = boca - 2 * holgura;           // Ancho del cuello: 7,6
ancho_extremo = ancho_cuello
              + 2 * pendiente * entrada;     // Ancho en los extremos: 11,4
hueco_fondo = hondo - entrada;               // Hueco tras cada extremo: 0,2
hueco_techo = alto_ranura - alto;            // Hueco sobre la llave: 1

// Comprobaciones de los parámetros
assert(separacion > 0, "El paso debe ser mayor que el cuerpo del módulo.");
assert(hondo > 0, "La profundidad de la ranura debe ser positiva.");
assert(fondo > boca, "El fondo debe ser más ancho que la boca.");
assert(holgura > 0, "La holgura debe ser positiva.");
assert(ancho_cuello >= pared, "El cuello de la llave es demasiado estrecho.");
assert(entrada > 0, "La llave es demasiado corta para entrar en las ranuras.");
assert(hueco_fondo > 0, "La llave es demasiado larga y toca el fondo.");
assert(alto > 0, "La altura de la llave debe ser positiva.");
assert(hueco_techo > 0, "La llave es demasiado alta para la ranura.");

echo(str("Llave (mm): ", ancho_extremo, " x ", largo, " x ", alto));
echo(str("Cuello (mm): ", ancho_cuello, " de ancho en ", separacion,
         " de largo"));
echo(str("Huecos (mm): ", holgura, " por lado, ", hueco_fondo,
         " en cada extremo, ", hueco_techo, " arriba"));

// Contorno en planta, centrado en el origen.
// El cuello ocupa el hueco entre módulos. Desde ahí, los flancos se abren
// con la misma pendiente que la ranura y quedan paralelos a los suyos.
module perfil_llave() {
    polygon(points = [
        [-ancho_extremo / 2, -largo / 2],
        [ancho_extremo / 2, -largo / 2],
        [ancho_cuello / 2, -separacion / 2],
        [ancho_cuello / 2, separacion / 2],
        [ancho_extremo / 2, largo / 2],
        [-ancho_extremo / 2, largo / 2],
        [-ancho_cuello / 2, separacion / 2],
        [-ancho_cuello / 2, -separacion / 2]
    ]);
}

// Pieza completa: maciza y lisa. Empieza en z = 0, a ras de la base
// de los módulos, por lo que no sobresale por abajo.
module llave() {
    linear_extrude(height = alto)
        perfil_llave();
}

llave();