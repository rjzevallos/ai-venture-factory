// Galga de holguras para la llave de doble cola de milano
// Cuatro ranuras para probar la misma llave con distinta holgura por lado.
// Todas las medidas están en milímetros.
//
// Ejes: x = largo de la galga, y = profundidad, z = alto.
// Las ranuras se abren en la cara y = 0 y van de la más justa (izquierda)
// a la más floja (derecha).
//
// Marcas en la cara superior, detrás de cada ranura:
//   1 marca  = 0,1 por lado
//   2 marcas = 0,2 por lado
//   3 marcas = 0,3 por lado
//   4 marcas = 0,4 por lado
//
// Impresión: apoyada en z = 0, sin soportes. Las ranuras atraviesan toda
// la altura y las marcas se abren hacia arriba, así que no hay voladizos.
//
// Uso: desliza la llave desde arriba en cada ranura, empezando por la de
// una marca. Elige la menor holgura que entre a mano sin forzar.
// Resultado pendiente: hay que imprimir la galga y probarla.
//
// Límite de la prueba: estas ranuras están abiertas por arriba. La galga
// comprueba el ajuste lateral, no el techo de la ranura de los módulos.

/* [Ranura de los módulos] */
// Deben coincidir con las medidas de la bandeja y de la llave.
boca = 8;                 // Anchura nominal en la cara exterior
fondo = 12;               // Anchura nominal en la parte más profunda
hondo = 4;                // Profundidad desde la cara exterior

/* [Llave de prueba] */
holgura_llave = 0.2;      // Holgura por lado ya descontada en la llave

/* [Galga] */
holguras = [0.1, 0.2, 0.3, 0.4];  // Holgura por lado de cada ranura
paso_ranuras = 20;        // Distancia entre centros de ranuras
profundidad = 10;         // Medida total en y
alto = 16;                // Medida total en z
pared = 2;                // Grosor mínimo admitido en las paredes

/* [Marcas] */
marca_ancho = 1.2;        // Anchura de cada marca, en x
marca_largo = 3;          // Longitud de cada marca, en y
marca_hondo = 0.6;        // Profundidad del grabado, en z
marca_paso = 3;           // Distancia entre centros de marcas

/* [Oculto] */
exceso = 0.1;             // Prolongación de los cortes para que sean limpios

// Medidas derivadas
n = len(holguras);                                // Número de ranuras: 4
largo = n * paso_ranuras;                         // Medida total en x: 80
cuello_llave = boca - 2 * holgura_llave;          // Cuello de la llave: 7,6
ensanche = fondo - boca;                          // De boca a fondo: 4
fondo_mayor = cuello_llave + 2 * max(holguras)
            + ensanche;                           // Fondo más ancho: 12,4
pared_trasera = profundidad - hondo;              // Tras las ranuras: 6
pared_entre = paso_ranuras - fondo_mayor;         // Mínimo entre ranuras: 7,6
pared_extremo = (paso_ranuras - fondo_mayor) / 2; // Mínimo en extremos: 3,8
marcas_ancho = (n - 1) * marca_paso
             + marca_ancho;                       // Grupo mayor: 10,2
marcas_y = hondo + pared_trasera / 2;             // Centro de las marcas: 7

// Anchuras de una ranura según su holgura por lado.
// Se parte de la llave real, que es la misma en las cuatro pruebas.
function boca_ranura(h) = cuello_llave + 2 * h;
function fondo_ranura(h) = boca_ranura(h) + ensanche;

// Centro en x de la ranura i, contando desde 0.
function centro_ranura(i) = (i + 0.5) * paso_ranuras;

// Comprobaciones de los parámetros
assert(n > 1, "La galga necesita al menos dos ranuras.");
assert(min(holguras) > 0, "Todas las holguras deben ser positivas.");
assert(hondo > 0, "La profundidad de la ranura debe ser positiva.");
assert(fondo > boca, "El fondo debe ser más ancho que la boca.");
assert(cuello_llave > 0, "El cuello de la llave debe ser positivo.");
assert(alto > marca_hondo, "Las marcas son más hondas que la galga.");
assert(marca_hondo > 0, "La profundidad de las marcas debe ser positiva.");
assert(pared_trasera >= pared, "La pared trasera es demasiado fina.");
assert(pared_extremo >= pared, "Las paredes de los extremos son demasiado finas.");
assert(pared_entre >= pared, "Las paredes entre ranuras son demasiado finas.");
assert(marca_largo < pared_trasera, "Las marcas no caben tras las ranuras.");
assert(marca_paso > marca_ancho, "Las marcas se tocan entre sí.");
assert(marcas_ancho < paso_ranuras, "Las marcas invaden la ranura vecina.");
for (i = [1 : n - 1])
    assert(holguras[i] > holguras[i - 1],
           "Las holguras deben ir de más justa a más floja.");

echo(str("Galga (mm): ", largo, " x ", profundidad, " x ", alto));
for (i = [0 : n - 1])
    echo(str("Ranura con ", i + 1, " marca(s) (mm): holgura ", holguras[i],
             " por lado, boca ", boca_ranura(holguras[i]),
             ", fondo ", fondo_ranura(holguras[i])));

// Contorno en planta de una ranura, centrado en x = 0.
// La boca está en y = 0 y se prolonga hacia fuera para un corte limpio.
// Los flancos tienen la misma pendiente que los de la llave.
module perfil_ranura(h) {
    b = boca_ranura(h) / 2;
    f = fondo_ranura(h) / 2;
    polygon(points = [
        [-b, -exceso],
        [b, -exceso],
        [b, 0],
        [f, hondo],
        [-f, hondo],
        [-b, 0]
    ]);
}

// Corte de una ranura: atraviesa la galga de abajo arriba.
module corte_ranura(h) {
    translate([0, 0, -exceso])
        linear_extrude(height = alto + 2 * exceso)
            perfil_ranura(h);
}

// Grupo de marcas grabadas, centrado en x = 0.
module corte_marcas(cantidad) {
    for (j = [0 : cantidad - 1])
        translate([(j - (cantidad - 1) / 2) * marca_paso - marca_ancho / 2,
                   marcas_y - marca_largo / 2,
                   alto - marca_hondo])
            cube([marca_ancho, marca_largo, marca_hondo + exceso]);
}

// Pieza completa: un bloque con las ranuras y sus marcas.
module galga() {
    difference() {
        cube([largo, profundidad, alto]);
        for (i = [0 : n - 1])
            translate([centro_ranura(i), 0, 0]) {
                corte_ranura(holguras[i]);
                corte_marcas(i + 1);
            }
    }
}

galga();