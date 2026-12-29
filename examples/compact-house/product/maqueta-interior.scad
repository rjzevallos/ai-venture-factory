// ============================================================
// MAQUETA INTERIOR 1:100 - vivienda conceptual de dos plantas
// ============================================================
// Las dos plantas, abiertas por arriba y sin aleros, una junto a otra en x:
//   planta baja a la izquierda, planta alta a la derecha.
// Escala: 1 m real = 10 mm de maqueta.
// Ejes de cada planta: origen en la esquina suroeste, x al este,
//   y al norte, z hacia arriba desde la base.
// Medidas totales previstas: 220 x 60 x 30 mm.
//
// Criterios de maqueta:
//   - Muros y tabiques se cortan a "altura_corte" para ver el interior.
//     Los 30 mm de altura total los alcanza la escalera de la planta
//     baja, que conserva su altura a escala.
//   - Los huecos de puerta llegan hasta arriba, sin dintel, para verlos
//     en planta. Las hojas se muestran abiertas, como en los planos.
//   - Las ventanas con antepecho por encima del corte se indican con un
//     rebaje y una pieza de vidrio en la coronación del muro: señalan
//     posición y ancho, no la altura del antepecho.
//   - En la planta baja, el último peldaño queda recortado por la altura
//     total de la maqueta.
//   - En la planta alta, la escalera que baja es un relieve simbólico
//     dentro del canto del suelo: indica posición y huellas, no alturas.
//     La flecha señala el sentido de bajada.
//   - Altura y grosor de las hojas, altura recortada de la barandilla,
//     vidrios, rótulos y fondo del relieve son supuestos de
//     representación.
//
// Concepto, no proyecto técnico: debe validarlo un técnico colegiado.

// ---------- 1. MEDIDAS GENERALES (mm de maqueta) ----------
largo_planta      = 100;   // x exterior de cada planta
fondo_planta      = 60;    // y exterior de cada planta
separacion        = 20;    // distancia entre las dos plantas
canto_suelo       = 3;     // grosor del suelo
altura_libre      = 27;    // del suelo a la altura total
altura_corte      = 12;    // coronación de los muros, desde la base
grosor_muro       = 3;     // muros exteriores
grosor_tabique    = 1;     // tabiques interiores
rebaje_tabique    = 0.2;   // tabiques algo más bajos que los muros

// ---------- 2. ESCALERA Y BARANDILLA (mm) ----------
escalera_x0       = 46;    // extremo oeste, lado del desembarco
escalera_largo    = 42;    // desarrollo en x
escalera_ancho    = 9;     // ancho en y
num_tabicas       = 16;    // alturas entre planta y planta
alto_barandilla   = 3;     // recortada para no tapar los peldaños
fondo_relieve     = 0.6;   // base del relieve en la planta alta
flecha_ancho      = 0.8;   // trazo de la flecha de bajada
flecha_punta      = 4;     // largo y ancho de la punta
flecha_margen     = 2;     // distancia a los extremos de la escalera

// ---------- 3. PUERTAS (mm) ----------
ancho_puerta      = 8;     // puertas interiores
ancho_acceso      = 9;     // puerta de entrada
acceso_y          = 37.5;  // inicio del hueco en la fachada este
alto_hoja         = 21;    // altura de las hojas antes del corte
rebaje_hoja       = 0.5;   // hojas algo más bajas que los muros
grosor_hoja       = 0.8;   // engrosada para que se vea a esta escala
armario_puerta_x  = 89.5;  // inicio del hueco del armario
armario_puerta_l  = 7;     // ancho del hueco del armario
corredera_largo   = 3.7;   // cada hoja corredera
corredera_grosor  = 0.3;
corredera_margen  = 0.1;   // de la cara del tabique a la hoja

// ---------- 4. VENTANAS Y RÓTULOS (mm) ----------
rebaje_ventana    = 2;     // rebaje mínimo en la coronación del muro
margen_vidrio     = 1;     // de la cara del muro al vidrio
descenso_vidrio   = 0.3;   // vidrio por debajo de la coronación
alto_rotulo       = 0.6;   // relieve sobre el suelo

// ---------- 5. SOLAPES (mm) ----------
solape            = 0.5;   // penetración entre muros, tabiques y suelo
solape_fino       = 0.2;   // penetración de hojas y peldaños
holgura_corte     = 0.1;   // exceso de los cortes sobre las caras

// ---------- 6. COLORES ----------
color_suelo       = [0.95, 0.90, 0.78];
color_muro        = [0.66, 0.69, 0.72];
color_tabique     = [0.55, 0.47, 0.66];
color_peldano_a   = [0.78, 0.25, 0.12];
color_peldano_b   = [1.00, 0.70, 0.42];
color_barandilla  = [0.55, 0.40, 0.20];
color_puerta      = [0.20, 0.58, 0.78];
color_vidrio      = [0.70, 0.90, 0.96];
color_rotulo      = [0.20, 0.22, 0.26];
color_titulo      = [0.10, 0.32, 0.50];

// ---------- 7. CÁMARA CENITAL ----------
$vpr = [0, 0, 0];
$vpt = [(2 * largo_planta + separacion) / 2, fondo_planta / 2, 0];
$vpd = 640;

// ---------- 8. MEDIDAS DERIVADAS ----------
altura_total      = canto_suelo + altura_libre;
largo_total       = 2 * largo_planta + separacion;
tope_tabique      = altura_corte - rebaje_tabique;
tope_hoja         = min(canto_suelo + alto_hoja, altura_corte - rebaje_hoja);
num_huellas       = num_tabicas - 1;
huella            = escalera_largo / num_huellas;
tabica            = altura_total / num_tabicas;
tabica_relieve    = (canto_suelo - fondo_relieve) / num_tabicas;
escalera_x1       = escalera_x0 + escalera_largo;
escalera_y1       = fondo_planta - grosor_muro;
escalera_y0       = escalera_y1 - escalera_ancho;
barandilla_y0     = escalera_y0 - grosor_tabique;
int_x0            = grosor_muro;
int_x1            = largo_planta - grosor_muro;
int_y0            = grosor_muro;
int_y1            = fondo_planta - grosor_muro;

// Caras oeste o sur de los tabiques, tomadas de los planos
central_y         = 36;    // tabique central, ambas plantas
central_y1        = central_y + grosor_tabique;
banos_x           = 19;    // lavadero-aseo y baño propio-compartido
paso_x            = 36;    // aseo-paso y baño compartido-pasillo
principal_x       = 46;    // dormitorio principal - dormitorio 2
dormitorios_x     = 71.5;  // dormitorio 2 - dormitorio 3
armario_x         = escalera_x1;
armario_y         = barandilla_y0;

// ---------- 9. TABLAS DE PLANTA ----------
// Tabique: [eje, cara, inicio, fin, prolonga_inicio, prolonga_fin]
//   eje "x": corre de oeste a este y cara es su y menor.
//   eje "y": corre de sur a norte y cara es su x menor.
//   prolonga: 1 si ese extremo penetra en otro muro, 0 si no.
tabiques_baja = [
    ["x", central_y, int_x0, int_x1, 1, 1],        // central
    ["y", paso_x, int_y0, int_y1, 1, 1],           // cocina y aseo
    ["y", banos_x, central_y1, int_y1, 1, 1]       // lavadero
];

tabiques_alta = [
    ["x", central_y, int_x0, int_x1, 1, 1],        // central
    ["y", banos_x, central_y1, int_y1, 1, 1],      // entre baños
    ["y", paso_x, central_y1, int_y1, 1, 1],       // baño y pasillo
    ["y", principal_x, int_y0, central_y, 1, 1],   // principal
    ["y", dormitorios_x, int_y0, central_y, 1, 1], // dormitorios
    ["y", armario_x, armario_y, int_y1, 0, 1],     // armario, lado oeste
    ["x", armario_y, armario_x, int_x1, 0, 1]      // armario, frente
];

// Puerta: [eje, cara, inicio, bisagra, sentido]
//   bisagra: 0 en el inicio del hueco, 1 en el final.
//   sentido: 1 abre hacia coordenadas mayores, -1 hacia menores.
puertas_baja = [
    ["x", central_y, 10.5, 1,  1],   // lavadero
    ["x", central_y, 39.5, 1, -1],   // salón-comedor
    ["y", paso_x,    38,   0, -1],   // aseo
    ["y", paso_x,    27,   1, -1]    // cocina
];

puertas_alta = [
    ["x", central_y, 10.5, 1,  1],   // baño propio
    ["x", central_y, 37.5, 1, -1],   // dormitorio principal
    ["x", central_y, 47.5, 0, -1],   // dormitorio 2
    ["x", central_y, 73,   0, -1],   // dormitorio 3
    ["y", paso_x,    38,   0, -1]    // baño compartido
];

// Ventana: [fachada, inicio, fin, z_inferior, z_superior]
//   z medida desde la base de su propia planta, antes del corte.
ventanas_baja = [
    ["sur",   10, 28,  13, 25],      // cocina
    ["sur",   47, 87,  canto_suelo, 25], // salón-comedor
    ["norte",  8, 14,  17, 25],      // lavadero
    ["norte", 25, 31,  17, 25]       // aseo
];

ventanas_alta = [
    ["sur",   14, 35,  12, 25],      // dormitorio principal
    ["sur",   52, 66,  12, 25],      // dormitorio 2
    ["sur",   78, 92,  12, 25],      // dormitorio 3
    ["norte",  8, 14,  17, 25],      // baño propio
    ["norte", 25, 31,  17, 25],      // baño compartido
    ["norte", 57, 77,  17, 25],      // escalera
    ["este",  39, 45,  12, 25]       // pasillo
];

// Rótulo: [texto, x_centro, y_centro, tamaño]
//   situados en zonas libres de tabiques y hojas de puerta.
titulo_baja = ["Planta baja", 67, 11, 5];
titulo_alta = ["Planta alta", 24.5, 12, 4.8];

rotulos_baja = [
    ["Cocina",        19.5, 20,  3.5],
    ["Salón-comedor", 67,   21,  3.5],
    ["Lavadero",      11,   50,  2.3],
    ["Aseo",          28,   49,  3],
    ["Paso",          67,   42,  3],
    ["Sube",          92.5, 52.5, 1.8]
];

rotulos_alta = [
    ["Dormitorio principal", 24.5,  22,   2.8],
    ["Dormitorio 2",         59.25, 18,   2.6],
    ["Dormitorio 3",         84.75, 18,   2.6],
    ["Baño",                 11,    52.5, 2.3],
    ["propio",               11,    48.5, 2.3],
    ["Baño",                 28,    51,   2.3],
    ["compartido",           28,    47,   2],
    ["Pasillo",              67,    42,   3],
    ["Armario",              93,    52.5, 1.4],
    ["Baja",                 41.5,  52.5, 1.8]
];

// ---------- 10. COMPROBACIONES ----------
tolerancia = 0.5;
assert(abs(largo_total - 220) <= tolerancia, "El largo total debe ser 220 mm");
assert(abs(fondo_planta - 60) <= tolerancia, "El fondo total debe ser 60 mm");
assert(abs(altura_total - 30) <= tolerancia, "La altura total debe ser 30 mm");
assert(altura_corte <= altura_total, "El corte supera la altura total");
assert(altura_corte - rebaje_ventana > canto_suelo,
       "El corte debe quedar por encima del suelo");
assert(canto_suelo + num_huellas * tabica >= altura_total,
       "La escalera de la planta baja debe alcanzar la altura total");
assert(fondo_relieve > 0 && fondo_relieve < canto_suelo,
       "El relieve de la escalera debe caber en el suelo");
assert(barandilla_y0 >= central_y1, "La escalera invade el tabique central");

// ---------- 11. MÓDULOS BÁSICOS ----------
// Prisma definido por sus límites en cada eje
module prisma(x0, x1, y0, y1, z0, z1) {
    translate([x0, y0, z0])
        cube([x1 - x0, y1 - y0, z1 - z0]);
}

// Prisma referido a un muro: u a lo largo, v a través
module prisma_muro(eje, u0, u1, v0, v1, z0, z1) {
    if (eje == "x")
        prisma(u0, u1, v0, v1, z0, z1);
    else
        prisma(v0, v1, u0, u1, z0, z1);
}

// ---------- 12. SUELO Y RÓTULOS ----------
// Penetra en los muros exteriores. En la planta alta lleva el hueco
// de la escalera.
module suelo(con_hueco) {
    color(color_suelo)
    difference() {
        prisma(int_x0 - solape, int_x1 + solape,
               int_y0 - solape, int_y1 + solape,
               0, canto_suelo);
        if (con_hueco)
            prisma(escalera_x0, escalera_x1,
                   escalera_y0, escalera_y1,
                   -holgura_corte, canto_suelo + holgura_corte);
    }
}

// Texto en relieve; penetra en el suelo
module rotulo(r, tono) {
    color(tono)
    translate([r[1], r[2], canto_suelo - solape_fino])
        linear_extrude(height = alto_rotulo + solape_fino)
            text(r[0], size = r[3], halign = "center", valign = "center");
}

module rotulos(titulo, lista) {
    rotulo(titulo, color_titulo);
    for (r = lista) rotulo(r, color_rotulo);
}

// ---------- 13. MUROS EXTERIORES Y VENTANAS ----------
// Prisma en el hueco de una ventana.
//   margen: distancia a las caras del muro (negativa si sobresale)
//   extra: prolongación a cada lado del hueco
module prisma_ventana(v, margen, extra, z0, z1) {
    if (v[0] == "sur")
        prisma(v[1] - extra, v[2] + extra,
               margen, grosor_muro - margen, z0, z1);
    if (v[0] == "norte")
        prisma(v[1] - extra, v[2] + extra,
               int_y1 + margen, fondo_planta - margen, z0, z1);
    if (v[0] == "este")
        prisma(int_x1 + margen, largo_planta - margen,
               v[1] - extra, v[2] + extra, z0, z1);
}

// Nivel inferior del hueco: el antepecho o, si queda por encima del
// corte, el rebaje que marca la ventana en la coronación
function z_hueco(v) = min(v[3], altura_corte - rebaje_ventana);

module corte_ventana(v) {
    prisma_ventana(v, -holgura_corte, 0, z_hueco(v),
                   v[4] >= altura_corte ? altura_corte + holgura_corte : v[4]);
}

module vidrios(ventanas) {
    color(color_vidrio)
    for (v = ventanas)
        prisma_ventana(v, margen_vidrio, solape_fino,
                       z_hueco(v) - solape,
                       min(v[4] + solape_fino, altura_corte - descenso_vidrio));
}

module muros_exteriores(ventanas, con_acceso) {
    color(color_muro)
    difference() {
        prisma(0, largo_planta, 0, fondo_planta, 0, altura_corte);
        // Vaciado interior
        prisma(int_x0, int_x1, int_y0, int_y1,
               -holgura_corte, altura_corte + holgura_corte);
        for (v = ventanas) corte_ventana(v);
        // Puerta de entrada en la fachada este, con umbral a nivel de suelo
        if (con_acceso)
            prisma(int_x1 - holgura_corte, largo_planta + holgura_corte,
                   acceso_y, acceso_y + ancho_acceso,
                   canto_suelo, altura_corte + holgura_corte);
    }
}

// ---------- 14. TABIQUES ----------
module tabique(t) {
    prisma_muro(t[0],
                t[2] - t[4] * solape, t[3] + t[5] * solape,
                t[1], t[1] + grosor_tabique,
                canto_suelo - solape, tope_tabique);
}

module corte_puerta(eje, cara, inicio, ancho) {
    prisma_muro(eje,
                inicio, inicio + ancho,
                cara - holgura_corte, cara + grosor_tabique + holgura_corte,
                canto_suelo - solape - holgura_corte,
                altura_corte + holgura_corte);
}

module tabiques(lista, puertas, con_armario) {
    color(color_tabique)
    difference() {
        union() {
            for (t = lista) tabique(t);
        }
        for (p = puertas) corte_puerta(p[0], p[1], p[2], ancho_puerta);
        if (con_armario)
            corte_puerta("x", armario_y, armario_puerta_x, armario_puerta_l);
    }
}

// ---------- 15. HOJAS DE PUERTA ----------
// Hoja abierta a 90 grados; penetra en la jamba y en el suelo
module hoja(eje, cara, grosor, inicio, ancho, bisagra, sentido) {
    fin = inicio + ancho;
    u0 = bisagra == 0 ? inicio - solape_fino : fin - grosor_hoja;
    u1 = bisagra == 0 ? inicio + grosor_hoja : fin + solape_fino;
    v0 = sentido > 0 ? cara + grosor - solape_fino : cara - ancho;
    v1 = sentido > 0 ? cara + grosor + ancho : cara + solape_fino;
    color(color_puerta)
        prisma_muro(eje, u0, u1, v0, v1,
                    canto_suelo - solape, tope_hoja);
}

module hojas_interiores(puertas) {
    for (p = puertas)
        hoja(p[0], p[1], grosor_tabique, p[2], ancho_puerta, p[3], p[4]);
}

module hoja_acceso() {
    hoja("y", int_x1, grosor_muro, acceso_y, ancho_acceso, 0, -1);
}

// Dos hojas correderas paralelas, cada una unida a su jamba
module correderas_armario() {
    fin = armario_puerta_x + armario_puerta_l;
    norte = armario_y + grosor_tabique - corredera_margen;
    sur = armario_y + corredera_margen;
    color(color_puerta) {
        prisma(armario_puerta_x - solape_fino,
               armario_puerta_x + corredera_largo,
               norte - corredera_grosor, norte,
               canto_suelo - solape, tope_hoja);
        prisma(fin - corredera_largo, fin + solape_fino,
               sur, sur + corredera_grosor,
               canto_suelo - solape, tope_hoja);
    }
}

// ---------- 16. ESCALERA ----------
// Los peldaños se numeran desde el este y suben hacia el oeste.
// Cada uno penetra en el siguiente, que es más alto.
//   z_base: cara inferior; z_inicio: nivel de partida
//   alto: subida por peldaño; tope: altura máxima
//   extremo: penetración en los bordes este y oeste de la escalera
module peldanos(z_base, z_inicio, alto, tope, extremo) {
    for (i = [1 : num_huellas]) {
        x1 = escalera_x1 - (i - 1) * huella;
        x0 = escalera_x1 - i * huella;
        color(i % 2 == 0 ? color_peldano_a : color_peldano_b)
            prisma(x0 - (i == num_huellas ? extremo : solape_fino),
                   x1 + (i == 1 ? extremo : 0),
                   escalera_y0 - solape_fino, escalera_y1 + solape_fino,
                   z_base, min(z_inicio + i * alto, tope));
    }
}

// Planta baja: peldaños macizos con su altura a escala. Sobresalen del
// corte de los muros y dan la altura total de la maqueta.
module escalera_baja() {
    peldanos(canto_suelo - solape, canto_suelo, tabica, altura_total, 0);
}

// Planta alta: relieve descendente dentro del canto del suelo
module escalera_alta() {
    peldanos(0, fondo_relieve, tabica_relieve, canto_suelo, solape_fino);
}

// Flecha de bajada, del desembarco (oeste) al arranque (este);
// penetra en todos los peldaños del relieve
module flecha_bajada() {
    xa = escalera_x0 + flecha_margen;
    xb = escalera_x1 - flecha_margen;
    yc = (escalera_y0 + escalera_y1) / 2;
    color(color_rotulo)
    translate([0, 0, fondo_relieve / 2])
        linear_extrude(height = canto_suelo + alto_rotulo - fondo_relieve / 2)
            polygon([
                [xa, yc - flecha_ancho / 2],
                [xb - flecha_punta, yc - flecha_ancho / 2],
                [xb - flecha_punta, yc - flecha_punta / 2],
                [xb, yc],
                [xb - flecha_punta, yc + flecha_punta / 2],
                [xb - flecha_punta, yc + flecha_ancho / 2],
                [xa, yc + flecha_ancho / 2]
            ]);
}

// Barandilla escalonada que acompaña la subida
module barandilla_baja() {
    color(color_barandilla)
    for (i = [1 : num_huellas]) {
        x1 = escalera_x1 - (i - 1) * huella;
        x0 = escalera_x1 - i * huella;
        prisma(x0 - (i == num_huellas ? 0 : solape_fino), x1,
               barandilla_y0, escalera_y0,
               canto_suelo - solape,
               min(canto_suelo + i * tabica + alto_barandilla, altura_total));
    }
}

// Barandilla recta de protección del hueco; penetra en el armario
module barandilla_alta() {
    color(color_barandilla)
        prisma(escalera_x0, escalera_x1 + solape,
               barandilla_y0, escalera_y0,
               canto_suelo - solape, canto_suelo + alto_barandilla);
}

// ---------- 17. PLANTAS COMPLETAS ----------
module planta_baja() {
    suelo(false);
    rotulos(titulo_baja, rotulos_baja);
    muros_exteriores(ventanas_baja, true);
    vidrios(ventanas_baja);
    tabiques(tabiques_baja, puertas_baja, false);
    hojas_interiores(puertas_baja);
    hoja_acceso();
    escalera_baja();
    barandilla_baja();
}

module planta_alta() {
    suelo(true);
    rotulos(titulo_alta, rotulos_alta);
    muros_exteriores(ventanas_alta, false);
    vidrios(ventanas_alta);
    tabiques(tabiques_alta, puertas_alta, true);
    hojas_interiores(puertas_alta);
    correderas_armario();
    escalera_alta();
    flecha_bajada();
    barandilla_alta();
}

// ---------- 18. MONTAJE ----------
module maqueta_interior() {
    planta_baja();
    translate([largo_planta + separacion, 0, 0])
        planta_alta();
}

maqueta_interior();