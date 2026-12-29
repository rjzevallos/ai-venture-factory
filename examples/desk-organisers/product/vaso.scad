// Vaso modular para bolígrafos, 1x1 unidad
// Abierto arriba, con cuatro ranuras de cola de milano abiertas por abajo:
// una en el centro de cada lado, con las mismas medidas que la bandeja.
// Todas las medidas están en milímetros.
//
// Rasgos de familia: esquinas amplias y chaflán en el borde superior.
// La bandeja debe repetir los mismos valores de "radio_esquina" y "chaflan".
//
// Impresión: apoyado en su base (z = 0), sin soportes.
// Por validar con una galga impresa: la holgura y el techo plano de las
// ranuras, que se imprime como un puente corto entre sus dos flancos.

/* [Retícula] */
paso = 60;            // Distancia entre centros de unidades vecinas
separacion = 0.4;     // Hueco total entre dos módulos vecinos

/* [Rasgos de familia] */
// Mismos valores que en la bandeja: si cambian, deben cambiar en ambas.
radio_esquina = 8;    // Radio exterior de las esquinas verticales
chaflan = 1.6;        // Chaflán exterior a 45 grados del borde superior

/* [Vaso] */
altura = 96;          // Altura total
pared_minima = 2;     // Pared en el borde superior y alrededor de las ranuras
base = 2;             // Grosor del suelo

/* [Ranura en cola de milano] */
// Mismas medidas que en la bandeja: si cambian, deben cambiar en ambas.
boca = 8;             // Anchura en la cara exterior
fondo = 12;           // Anchura en la parte más profunda
hondo = 4;            // Profundidad desde la cara exterior
alto = 16;            // Altura desde la base

/* [Ajuste con la llave] */
// La ranura lleva la medida nominal. La holgura se resta en la llave,
// por lo que cambiarla aquí no modifica el vaso: solo los avisos.
holgura = 0.2;        // Holgura por lado

/* [Calidad] */
segmentos = 96;       // Segmentos por círculo completo (múltiplo de 4)

/* [Hidden] */
corte = 1;            // Exceso de los cortes, para obtener caras limpias

// Medidas derivadas
cuerpo = paso - separacion;                 // Lado del vaso: 59,6
pared = pared_minima + chaflan;             // El chaflán no adelgaza el borde
refuerzo_ancho = fondo + 2 * pared_minima;  // Refuerzo interior por ranura
refuerzo_hondo = hondo + pared_minima;
refuerzo_alto = alto + pared_minima;
caida = refuerzo_hondo - pared;             // Rampa superior a 45 grados
llave_boca = boca - 2 * holgura;            // Medidas previstas de la llave
llave_fondo = fondo - 2 * holgura;

// Comprobaciones de los parámetros
assert(pared_minima >= 2, "La pared debe medir 2 mm o más.");
assert(base >= 2, "La base debe medir 2 mm o más.");
assert(chaflan >= 0 && chaflan < hondo,
       "El chaflán debe ser menor que la profundidad de la ranura.");
assert(radio_esquina > pared,
       "El radio de esquina debe ser mayor que la pared.");
assert(fondo > boca, "El fondo debe ser más ancho que la boca.");
assert(holgura > 0 && 2 * holgura < boca, "La holgura no es válida.");
assert(refuerzo_alto + caida + chaflan <= altura,
       "La ranura es demasiado alta para el vaso.");
assert(refuerzo_ancho + 2 * refuerzo_hondo < cuerpo,
       "Los refuerzos de las ranuras chocan entre sí.");
assert(refuerzo_ancho + 2 * radio_esquina <= cuerpo,
       "El radio de esquina invade la zona de las ranuras.");

echo(str("Exterior (mm): ", cuerpo, " x ", cuerpo, " x ", altura));
echo(str("Pared (mm): ", pared, ", en el borde superior ", pared_minima));
echo(str("Hueco entre paredes (mm): ", cuerpo - 2 * pared, " x ",
         cuerpo - 2 * pared, " x ", altura - base));
echo(str("Hueco libre entre refuerzos (mm): ", cuerpo - 2 * refuerzo_hondo,
         " x ", cuerpo - 2 * refuerzo_hondo));
echo(str("Llave prevista (mm): boca ", llave_boca, ", fondo ", llave_fondo));

// Contorno en planta con esquinas redondeadas, metido hacia dentro "margen"
module contorno(margen = 0) {
    radio = max(radio_esquina - margen, 0.01);
    lado = cuerpo - 2 * (margen + radio);
    translate([margen + radio, margen + radio])
        offset(r = radio, $fn = segmentos)
            square([lado, lado]);
}

// Coloca la pieza hija en el centro de cada uno de los cuatro lados.
// En la pieza hija, y = 0 es la cara exterior e y > 0 va hacia dentro.
module en_cada_lado() {
    translate([cuerpo / 2, cuerpo / 2, 0])
        for (giro = [0, 90, 180, 270])
            rotate([0, 0, giro])
                translate([0, -cuerpo / 2, 0])
                    children();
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

// Bloque interior que conserva la pared detrás, a los lados y encima
// de la ranura. Nace del suelo, así que no necesita soportes. Su cara
// superior es una rampa hacia el centro, para que los bolígrafos no se
// queden apoyados en un escalón.
module refuerzo() {
    // El perfil se dibuja en (y, z) y se extruye a lo largo del eje x
    translate([-refuerzo_ancho / 2, 0, 0])
        rotate([90, 0, 90])
            linear_extrude(height = refuerzo_ancho)
                polygon(points = [
                    [pared / 2, base / 2],
                    [refuerzo_hondo, base / 2],
                    [refuerzo_hondo, refuerzo_alto],
                    [pared, refuerzo_alto + caida],
                    [pared / 2, refuerzo_alto + caida]
                ]);
}

// Volumen exterior macizo, con el chaflán en todo el borde superior.
// La envolvente une el contorno completo, que termina bajo el chaflán,
// con el contorno reducido, que llega hasta la altura total.
module exterior() {
    hull() {
        linear_extrude(height = altura - chaflan)
            contorno();
        linear_extrude(height = altura)
            contorno(chaflan);
    }
}

// Cuerpo hueco abierto por arriba, todavía sin ranuras
module cuerpo_hueco() {
    difference() {
        exterior();
        translate([0, 0, base])
            linear_extrude(height = altura - base + corte)
                contorno(pared);
    }
}

// Pieza completa
module vaso() {
    difference() {
        union() {
            cuerpo_hueco();
            en_cada_lado() refuerzo();
        }
        en_cada_lado() ranura();
    }
}

vaso();