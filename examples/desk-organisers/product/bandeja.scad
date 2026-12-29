// Bandeja modular de escritorio, 2x1 unidades
// Abierta arriba, con seis ranuras de cola de milano abiertas por abajo:
// dos en cada lado largo y una en cada lado corto.
// Comparte con el vaso el radio de esquina y el chaflán superior.
// Todas las medidas están en milímetros.
//
// Impresión: apoyada en su base (z = 0), sin soportes.
// Por validar con una galga impresa: la holgura y el techo plano de las
// ranuras, que se imprime como un puente corto entre sus dos flancos.

/* [Retícula] */
unidades_x = 2;       // Unidades a lo largo
unidades_y = 1;       // Unidades a lo ancho
paso = 60;            // Distancia entre centros de unidades vecinas
separacion = 0.4;     // Hueco total entre dos módulos vecinos

/* [Bandeja] */
altura = 24;          // Altura total
pared = 3.6;          // Pared perimetral, medida bajo el chaflán
pared_minima = 2;     // Mínimo en el borde superior y alrededor de las ranuras
base = 2;             // Grosor del suelo
radio_esquina = 8;    // Radio exterior de las esquinas, igual que en el vaso
chaflan = 1.6;        // Chaflán exterior del borde superior, a 45 grados

/* [Ranura en cola de milano] */
boca = 8;             // Anchura en la cara exterior
fondo = 12;           // Anchura en la parte más profunda
hondo = 4;            // Profundidad desde la cara exterior
alto = 16;            // Altura desde la base

/* [Ajuste con la llave] */
// La ranura lleva la medida nominal. La holgura se resta en la llave,
// por lo que cambiarla aquí no modifica la bandeja: solo los avisos.
holgura = 0.2;        // Holgura por lado

/* [Calidad] */
segmentos = 64;       // Segmentos por círculo completo

/* [Hidden] */
corte = 1;            // Exceso de los cortes, para obtener caras limpias
redondeo = 0.001;     // Margen numérico de las comprobaciones

// Medidas derivadas
cuerpo = paso - separacion;                 // Lado de una unidad: 59,6
largo = unidades_x * paso - separacion;     // Eje x: 119,6
ancho = unidades_y * paso - separacion;     // Eje y: 59,6
borde = pared - chaflan;                    // Pared en el borde superior: 2
refuerzo_ancho = fondo + 2 * pared_minima;  // Refuerzo interior por ranura
refuerzo_hondo = hondo + pared_minima;
refuerzo_alto = alto + pared_minima;
llave_boca = boca - 2 * holgura;            // Medidas previstas de la llave
llave_fondo = fondo - 2 * holgura;

// Comprobaciones de los parámetros
assert(pared_minima >= 2, "La pared mínima debe medir 2 mm o más.");
assert(chaflan > 0, "El chaflán debe ser mayor que cero.");
assert(borde >= pared_minima - redondeo,
       "El chaflán deja el borde superior por debajo de la pared mínima.");
assert(base >= 2, "La base debe medir 2 mm o más.");
assert(radio_esquina > pared,
       "El radio de esquina debe ser mayor que la pared.");
assert(fondo > boca, "El fondo debe ser más ancho que la boca.");
assert(holgura > 0 && 2 * holgura < boca, "La holgura no es válida.");
assert(refuerzo_hondo > pared,
       "El refuerzo debe sobresalir de la pared hacia el interior.");
assert(refuerzo_alto <= altura - chaflan,
       "La ranura es demasiado alta para la bandeja.");
assert(radio_esquina + refuerzo_ancho / 2 <= cuerpo / 2,
       "La ranura invade la esquina redondeada.");
assert(refuerzo_ancho + 2 * refuerzo_hondo < cuerpo,
       "Los refuerzos de las ranuras chocan entre sí.");

echo(str("Exterior (mm): ", largo, " x ", ancho, " x ", altura));
echo(str("Hueco entre paredes (mm): ", largo - 2 * pared, " x ",
         ancho - 2 * pared, " x ", altura - base));
echo(str("Hueco libre entre refuerzos (mm): ", largo - 2 * refuerzo_hondo,
         " x ", ancho - 2 * refuerzo_hondo));
echo(str("Pared en el borde superior (mm): ", borde));
echo(str("Llave prevista (mm): boca ", llave_boca, ", fondo ", llave_fondo));

// Centro de la unidad i, medido desde el borde: 29,8 y 89,8
function centro(i) = cuerpo / 2 + i * paso;

// Contorno en planta con esquinas redondeadas, metido hacia dentro "margen"
module contorno(margen = 0) {
    radio = max(radio_esquina - margen, 0.01);
    translate([margen + radio, margen + radio])
        offset(r = radio, $fn = segmentos)
            square([largo - 2 * (margen + radio),
                    ancho - 2 * (margen + radio)]);
}

// Coloca la pieza hija en cada unidad de los cuatro lados.
// En la pieza hija, y = 0 es la cara exterior e y > 0 va hacia dentro.
module en_cada_lado() {
    // Lados largos
    for (i = [0 : unidades_x - 1]) {
        translate([centro(i), 0, 0])
            children();
        translate([centro(i), ancho, 0])
            rotate([0, 0, 180])
                children();
    }
    // Lados cortos
    for (j = [0 : unidades_y - 1]) {
        translate([0, centro(j), 0])
            rotate([0, 0, -90])
                children();
        translate([largo, centro(j), 0])
            rotate([0, 0, 90])
                children();
    }
}

// Volumen que se resta para abrir una ranura, abierta por abajo
module ranura() {
    translate([0, 0, -corte])
        linear_extrude(height = alto + corte)
            polygon(points = [
                [-boca / 2, -corte],
                [boca / 2, -corte],
                [boca / 2, 0],
                [fondo / 2, hondo],
                [-fondo / 2, hondo],
                [-boca / 2, 0]
            ]);
}

// Bloque interior que conserva la pared mínima detrás, a los lados y
// encima de la ranura. Nace del suelo, así que no necesita soportes.
module refuerzo() {
    translate([-refuerzo_ancho / 2, pared / 2, base / 2])
        cube([refuerzo_ancho,
              refuerzo_hondo - pared / 2,
              refuerzo_alto - base / 2]);
}

// Volumen exterior macizo con el chaflán superior.
// La envolvente une el contorno completo, que termina donde empieza el
// chaflán, con el contorno reducido, que llega hasta la altura total.
module exterior() {
    hull() {
        linear_extrude(height = altura - chaflan)
            contorno();
        linear_extrude(height = altura)
            contorno(chaflan);
    }
}

// Caja abierta por arriba, todavía sin ranuras
module caja() {
    difference() {
        exterior();
        translate([0, 0, base])
            linear_extrude(height = altura - base + corte)
                contorno(pared);
    }
}

// Pieza completa
module bandeja() {
    difference() {
        union() {
            caja();
            en_cada_lado() refuerzo();
        }
        en_cada_lado() ranura();
    }
}

bandeja();