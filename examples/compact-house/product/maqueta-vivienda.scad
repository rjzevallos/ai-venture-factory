// === DESCRIPCIÓN ===
// Maqueta volumétrica de una vivienda moderna de dos plantas, escala 1:100.
// Muestra conceptual: 60 m2 construidos por planta, 120 m2 en total.
//
// Unidades: milímetros de maqueta (10 mm de maqueta = 1 m real).
// Ejes: X = oeste a este, Y = sur a norte, Z = altura desde la base.
// Origen: esquina suroeste del cuerpo; la fachada sur está en y = 0.
// Envolvente prevista: X de 0 a 100, Y de -6 a 60, Z de 0 a 63.
//
// Alcance: volumen exterior montado, sin terreno. El interior queda hueco:
// no se modelan tabiques ni escalera.
//
// Encuentros entre piezas: los muros marcan la cara exterior del cuerpo.
// Los cantos de forjados y cubierta quedan retranqueados respecto a ellos,
// y los aleros respecto a los forjados. Así, dos piezas de distinto color
// no comparten caras vistas y no aparecen bordes dentados.
//
// Guía de cambios:
//   "tamaño de la casa"  -> largo_cuerpo, fondo_cuerpo
//   "altura de planta"   -> altura_libre, canto_forjado
//   "aleros"             -> vuelo_alero, aleros()
//   "ventanas y puerta"  -> listas huecos_* y puerta_este
//   "juntas entre piezas"-> retranqueo_canto, retranqueo_alero, rebaje_alero
//   "colores"            -> variables color_*
// Las cotas z de los huecos son absolutas: si cambia la altura de planta,
// hay que revisar también esas listas.
//
// Por validar por técnico: cantos, grosores de muro, estructura,
// ventilación, iluminación y eficacia solar de los aleros.

// === PARÁMETROS: CUERPO (mm) ===
largo_cuerpo  = 100;  // dimensión este-oeste
fondo_cuerpo  = 60;   // dimensión sur-norte
grosor_muro   = 3;    // muro exterior
canto_forjado = 3;    // suelo, forjado intermedio y cubierta
altura_libre  = 27;   // altura libre de cada planta
vuelo_alero   = 6;    // saliente de los aleros hacia el sur

// === PARÁMETROS: HUECOS (mm) ===
// Cada hueco: [inicio, fin, z inferior, z superior].
// En las fachadas sur y norte, inicio y fin se miden en X; en la este, en Y.
// La fachada oeste es ciega.
huecos_sur_baja = [
    [10, 28, 13, 25],   // cocina
    [47, 87,  3, 25]    // salón-comedor
];
huecos_sur_alta = [
    [14, 35, 42, 55],   // dormitorio principal
    [52, 66, 42, 55],   // dormitorio central
    [78, 92, 42, 55]    // dormitorio este
];
huecos_norte_baja = [
    [ 8, 14, 17, 25],   // lavadero
    [25, 31, 17, 25]    // aseo
];
huecos_norte_alta = [
    [ 8, 14, 47, 55],   // baño propio
    [25, 31, 47, 55],   // baño compartido
    [57, 77, 47, 55]    // escalera
];
huecos_este_alta = [
    [39, 45, 42, 55]    // pasillo superior
];
puerta_este = [37.5, 46.5, 3, 24];  // acceso a la vivienda

// === PARÁMETROS: CARPINTERÍA (mm) ===
// Valores gráficos de maqueta, no detalle constructivo.
ancho_marco      = 0.8;  // cara vista del marco
fondo_marco      = 1.2;  // profundidad del marco
retranqueo_marco = 1;    // distancia desde la cara exterior del muro
grosor_vidrio    = 0.5;
grosor_puerta    = 0.8;
ancho_hoja_max   = 14;   // a partir de este ancho se añaden montantes

// === PARÁMETROS: UNIONES (mm) ===
penetracion      = 0.5;  // entrada de los muros en los forjados
retranqueo_canto = 0.2;  // canto de forjados y cubierta, por dentro del muro
retranqueo_alero = 0.4;  // extremos este y oeste de los aleros
rebaje_alero     = 0.2;  // caras superior e inferior de los aleros
solape_alero     = 0.5;  // entrada de los aleros en el cuerpo
solape_marco     = 0.5;  // entrada del marco en el muro
solape_vidrio    = 0.4;  // entrada del vidrio y los montantes en el marco
exceso_corte     = 1;    // lo que sobresale cada corte de la cara cortada

// === PARÁMETROS: COLORES ===
color_muros    = [0.93, 0.90, 0.84];        // blanco cálido
color_forjados = [0.62, 0.61, 0.58];        // gris piedra
color_cubierta = [0.29, 0.33, 0.36];        // gris pizarra
color_aleros   = [0.72, 0.42, 0.24];        // terracota
color_marcos   = [0.13, 0.15, 0.17];        // antracita
color_vidrio   = [0.50, 0.72, 0.80, 0.55];  // azul translúcido
color_puerta   = [0.46, 0.28, 0.16];        // madera oscura

// === MEDIDAS DERIVADAS ===
altura_planta = canto_forjado + altura_libre;
z_suelo       = 0;
z_intermedio  = z_suelo + altura_planta;
z_cubierta    = z_intermedio + altura_planta;
altura_total  = z_cubierta + canto_forjado;
fondo_total   = fondo_cuerpo + vuelo_alero;

huecos_sur   = concat(huecos_sur_baja, huecos_sur_alta);
huecos_norte = concat(huecos_norte_baja, huecos_norte_alta);

// === COMPROBACIONES ===
// Un hueco es válido si no toca las esquinas y cabe en una sola planta.
// Puede arrancar en el suelo, pero debe dejar dintel bajo el techo.
function en_planta(h, z_forjado) =
    h[2] >= z_forjado + canto_forjado &&
    h[3] < z_forjado + altura_planta;

function hueco_valido(h, longitud) =
    h[0] >= grosor_muro &&
    h[1] <= longitud - grosor_muro &&
    h[1] - h[0] > 2 * ancho_marco &&
    h[3] - h[2] > 2 * ancho_marco &&
    (en_planta(h, z_suelo) || en_planta(h, z_intermedio));

// Indica si el hueco arranca a ras del suelo de su planta.
function a_ras_de_suelo(h) =
    h[2] == z_suelo + canto_forjado ||
    h[2] == z_intermedio + canto_forjado;

for (h = concat(huecos_sur, huecos_norte))
    assert(hueco_valido(h, largo_cuerpo),
           str("Hueco fuera de la fachada sur o norte: ", h));

for (h = concat(huecos_este_alta, [puerta_este]))
    assert(hueco_valido(h, fondo_cuerpo),
           str("Hueco fuera de la fachada este: ", h));

assert(retranqueo_marco + fondo_marco <= grosor_muro,
       "La carpintería no cabe en el grosor del muro");
assert(2 * penetracion + exceso_corte < canto_forjado,
       "El canto del forjado es insuficiente para las uniones y los cortes");
assert(retranqueo_canto > 0 && retranqueo_canto < retranqueo_marco,
       "El canto del forjado debe quedar entre la cara del muro y el marco");
assert(retranqueo_alero > retranqueo_canto,
       "Los extremos del alero coinciden con el canto del forjado");
assert(rebaje_alero > 0 && 2 * rebaje_alero < canto_forjado,
       "El rebaje del alero no es compatible con el canto del forjado");
assert(solape_alero > retranqueo_canto && solape_alero < grosor_muro,
       "El alero no queda bien unido al cuerpo");

echo(str("Envolvente calculada (mm): ", largo_cuerpo, " x ",
         fondo_total, " x ", altura_total));

// === MÓDULOS: COLOCACIÓN ===
// Sitúan una pieza en su hueco. En coordenadas locales, X recorre el ancho,
// Y entra desde la cara exterior del muro y Z sube desde el alféizar.
module en_sur(h) {
    translate([h[0], 0, h[2]])
        children();
}

module en_norte(h) {
    translate([h[1], fondo_cuerpo, h[2]])
        rotate([0, 0, 180])
            children();
}

module en_este(h) {
    translate([largo_cuerpo, h[0], h[2]])
        rotate([0, 0, 90])
            children();
}

// === MÓDULOS: CUERPO ===
// Losa con el canto retranqueado en las cuatro fachadas.
module losa(z_base) {
    translate([retranqueo_canto, retranqueo_canto, z_base])
        cube([largo_cuerpo - 2 * retranqueo_canto,
              fondo_cuerpo - 2 * retranqueo_canto,
              canto_forjado]);
}

// Anillo de muros de una planta; entra en los forjados inferior y superior.
module anillo_muros(z_forjado) {
    alto = altura_libre + 2 * penetracion;
    translate([0, 0, z_forjado + canto_forjado - penetracion])
        difference() {
            cube([largo_cuerpo, fondo_cuerpo, alto]);
            translate([grosor_muro, grosor_muro, -exceso_corte])
                cube([largo_cuerpo - 2 * grosor_muro,
                      fondo_cuerpo - 2 * grosor_muro,
                      alto + 2 * exceso_corte]);
        }
}

// Volumen que perfora el muro de lado a lado. Si el hueco arranca en el
// suelo, el corte baja hasta eliminar también la parte de muro embebida en
// el forjado: el umbral queda formado solo por la losa.
module corte_hueco(h) {
    bajada = a_ras_de_suelo(h) ? penetracion + exceso_corte : 0;
    translate([0, -exceso_corte, -bajada])
        cube([h[1] - h[0],
              grosor_muro + 2 * exceso_corte,
              h[3] - h[2] + bajada]);
}

module muros() {
    color(color_muros)
        difference() {
            union() {
                anillo_muros(z_suelo);
                anillo_muros(z_intermedio);
            }
            for (h = huecos_sur)       en_sur(h)   corte_hueco(h);
            for (h = huecos_norte)     en_norte(h) corte_hueco(h);
            for (h = huecos_este_alta) en_este(h)  corte_hueco(h);
            en_este(puerta_este) corte_hueco(puerta_este);
        }
}

module forjados() {
    color(color_forjados) {
        losa(z_suelo);
        losa(z_intermedio);
    }
}

module cubierta() {
    color(color_cubierta)
        losa(z_cubierta);
}

// Prolongación de un forjado hacia el sur, algo más delgada y corta que él
// para que ninguna de sus caras coincida con las del cuerpo.
module alero(z_base) {
    translate([retranqueo_alero, -vuelo_alero, z_base + rebaje_alero])
        cube([largo_cuerpo - 2 * retranqueo_alero,
              vuelo_alero + solape_alero,
              canto_forjado - 2 * rebaje_alero]);
}

module aleros() {
    color(color_aleros) {
        alero(z_intermedio);
        alero(z_cubierta);
    }
}

// === MÓDULOS: CARPINTERÍA ===
module marco(ancho, alto) {
    difference() {
        translate([-solape_marco, 0, -solape_marco])
            cube([ancho + 2 * solape_marco,
                  fondo_marco,
                  alto + 2 * solape_marco]);
        translate([ancho_marco, -exceso_corte, ancho_marco])
            cube([ancho - 2 * ancho_marco,
                  fondo_marco + 2 * exceso_corte,
                  alto - 2 * ancho_marco]);
    }
}

// Reparte montantes verticales en los huecos anchos.
module montantes(ancho, alto) {
    hojas = ceil(ancho / ancho_hoja_max);
    borde = ancho_marco - solape_vidrio;
    if (hojas > 1)
        for (i = [1 : hojas - 1])
            translate([i * ancho / hojas - ancho_marco / 2, 0, borde])
                cube([ancho_marco, fondo_marco, alto - 2 * borde]);
}

// Vidrio u hoja de puerta, centrado en el fondo del marco.
module panel(ancho, alto, grosor) {
    borde = ancho_marco - solape_vidrio;
    translate([borde, (fondo_marco - grosor) / 2, borde])
        cube([ancho - 2 * borde, grosor, alto - 2 * borde]);
}

module ventana(h) {
    ancho = h[1] - h[0];
    alto  = h[3] - h[2];
    translate([0, retranqueo_marco, 0]) {
        color(color_marcos) {
            marco(ancho, alto);
            montantes(ancho, alto);
        }
        color(color_vidrio)
            panel(ancho, alto, grosor_vidrio);
    }
}

module puerta(h) {
    ancho = h[1] - h[0];
    alto  = h[3] - h[2];
    translate([0, retranqueo_marco, 0]) {
        color(color_marcos)
            marco(ancho, alto);
        color(color_puerta)
            panel(ancho, alto, grosor_puerta);
    }
}

module carpinteria() {
    for (h = huecos_sur)       en_sur(h)   ventana(h);
    for (h = huecos_norte)     en_norte(h) ventana(h);
    for (h = huecos_este_alta) en_este(h)  ventana(h);
    en_este(puerta_este) puerta(puerta_este);
}

// === MONTAJE ===
module vivienda() {
    forjados();
    muros();
    carpinteria();
    aleros();
    cubierta();
}

vivienda();