// recognizer.test.mjs
// Pruebas del reconocedor a través de su interfaz pública.
// El audio es sintético: comprueba el código, no la precisión con hablantes reales.

import test from "node:test";
import assert from "node:assert/strict";
import {
  DEFAULT_THRESHOLD,
  calibrateThreshold,
  cer,
  extractFeatures,
  recognize,
  synthesizeWord,
} from "./recognizer.mjs";

const RATE = 16000;
const WORDS = ["tamaku", "nirelo", "sopibe"];
const TEMPLATE_SEEDS = [1, 2, 3];
const TEST_SEEDS = [11, 12]; // Ninguna se usa como plantilla.

const featuresOf = (word, seed) => extractFeatures(synthesizeWord(word, seed, RATE), RATE);

const templates = WORDS.flatMap((word) =>
  TEMPLATE_SEEDS.map((seed) => ({ word, features: featuresOf(word, seed) })));

// Ruido uniforme reproducible: la semilla es fija y no interviene Math.random.
function noise(length, amplitude, seed) {
  let state = seed >>> 0;
  return Float32Array.from({ length }, () => {
    state = (Math.imul(state, 1664525) + 1013904223) >>> 0;
    return ((state / 4294967296) * 2 - 1) * amplitude;
  });
}

const tone = (length) =>
  Float32Array.from({ length }, (_, i) => 0.2 * Math.sin((2 * Math.PI * 440 * i) / RATE));

// Rasgos artificiales: 10 tramas iguales donde solo varía el primer coeficiente.
// La distancia entre flat(x) y flat(y) es |x - y|, fácil de calcular a mano.
const flat = (value) =>
  Array.from({ length: 10 }, () => [value, ...new Array(11).fill(0)]);

// Dentro de cada palabra la distancia es 1; entre palabras, la menor es 5 - 1 = 4.
const flatTemplates = [
  { word: "uno", features: flat(0) },
  { word: "uno", features: flat(1) },
  { word: "dos", features: flat(5) },
  { word: "dos", features: flat(6) },
];

function assertRecognized(word, samples, detail) {
  const result = recognize(extractFeatures(samples, RATE), templates);
  assert.equal(result.word, word, `${detail}: ${result.reason}`);
  assert.equal(result.reason, "Palabra reconocida.");
  assert.ok(Number.isFinite(result.distance));
  assert.ok(result.confidence > 0 && result.confidence <= 1);
}

function assertRejectedByStrictThreshold(word) {
  const result = recognize(featuresOf(word, TEST_SEEDS[0]), templates, { threshold: 1e-6 });
  assert.equal(result.word, null);
  assert.equal(result.confidence, 0);
  assert.equal(result.reason, "No se parece lo suficiente a ninguna palabra.");
}

// ---------- Requisito: reconocer cada palabra con semillas nuevas ----------

test("preparación: las semillas de prueba no son plantillas y todas las plantillas tienen rasgos", () => {
  assert.equal(TEST_SEEDS.some((seed) => TEMPLATE_SEEDS.includes(seed)), false);
  assert.equal(templates.length, 9);
  for (const { features } of templates) assert.ok(features.length >= 10);
});

test("tamaku: se reconoce con semillas que no son plantillas", () => {
  for (const seed of TEST_SEEDS) {
    assertRecognized("tamaku", synthesizeWord("tamaku", seed, RATE), `semilla ${seed}`);
  }
});

test("tamaku: se rechaza si el umbral es casi nulo", () => {
  assertRejectedByStrictThreshold("tamaku");
});

test("nirelo: se reconoce con semillas que no son plantillas", () => {
  for (const seed of TEST_SEEDS) {
    assertRecognized("nirelo", synthesizeWord("nirelo", seed, RATE), `semilla ${seed}`);
  }
});

test("nirelo: se rechaza si el umbral es casi nulo", () => {
  assertRejectedByStrictThreshold("nirelo");
});

test("sopibe: se reconoce con semillas que no son plantillas", () => {
  for (const seed of TEST_SEEDS) {
    assertRecognized("sopibe", synthesizeWord("sopibe", seed, RATE), `semilla ${seed}`);
  }
});

test("sopibe: se rechaza si el umbral es casi nulo", () => {
  assertRejectedByStrictThreshold("sopibe");
});

// ---------- Requisito: ruido ----------

test("ruido: las tres palabras se reconocen con ruido leve añadido", () => {
  for (const word of WORDS) {
    const clean = synthesizeWord(word, TEST_SEEDS[0], RATE);
    const extra = noise(clean.length, 0.001, 77);
    assertRecognized(word, clean.map((value, i) => value + extra[i]), `${word} con ruido`);
  }
});

test("ruido: un fondo muy débil sin voz se trata como silencio", () => {
  const features = extractFeatures(noise(RATE, 0.0005, 78), RATE);
  assert.deepEqual(features, []);
  assert.equal(recognize(features, templates).word, null);
});

// ---------- Requisito: palabra desconocida y silencio ----------

test("gulemo: una palabra fuera del vocabulario devuelve word null", () => {
  for (const seed of TEST_SEEDS) {
    const features = featuresOf("gulemo", seed);
    assert.ok(features.length >= 10, "gulemo debe tener rasgos: no es silencio");
    const result = recognize(features, templates);
    assert.equal(result.word, null, `semilla ${seed}`);
    assert.equal(result.confidence, 0);
  }
});

test("silencio: devuelve word null y distancia infinita", () => {
  const features = extractFeatures(new Float32Array(RATE), RATE);
  assert.deepEqual(features, []);
  assert.deepEqual(recognize(features, templates), {
    word: null,
    distance: Infinity,
    confidence: 0,
    reason: "Silencio o audio demasiado corto.",
  });
});

// ---------- Requisito: extracción de rasgos ----------

test("extractFeatures: respeta los límites de 10 y 300 tramas de 12 coeficientes", () => {
  // 10 tramas necesitan 400 + 9 * 160 = 1840 muestras.
  const shortest = extractFeatures(tone(1840), RATE);
  assert.equal(shortest.length, 10);
  assert.ok(shortest.every((frame) => frame.length === 12 && frame.every(Number.isFinite)));
  assert.equal(extractFeatures(tone(4 * RATE), RATE).length, 300);
});

test("extractFeatures: devuelve [] con audio corto o entradas inválidas", () => {
  assert.deepEqual(extractFeatures(tone(1839), RATE), []);
  assert.deepEqual(extractFeatures([], RATE), []);
  assert.deepEqual(extractFeatures(null, RATE), []);
  assert.deepEqual(extractFeatures(tone(RATE), 0), []);
});

// ---------- Requisito: umbral y decisión, con valores calculados a mano ----------

test("calibrateThreshold: usa el punto medio entre las distancias", () => {
  // (1 + 4) / 2 = 2,5
  assert.deepEqual(calibrateThreshold(flatTemplates), {
    threshold: 2.5,
    intra: 1,
    inter: 4,
    overlap: false,
  });
});

test("calibrateThreshold: avisa si las palabras se solapan", () => {
  const result = calibrateThreshold([
    { word: "uno", features: flat(0) },
    { word: "uno", features: flat(5) },
    { word: "dos", features: flat(4) },
  ]);
  assert.deepEqual(result, { threshold: 1, intra: 5, inter: 1, overlap: true });
});

test("calibrateThreshold: sin plantillas usa el umbral provisional", () => {
  assert.equal(DEFAULT_THRESHOLD, 5.5);
  assert.deepEqual(calibrateThreshold([]), {
    threshold: 5.5,
    intra: null,
    inter: null,
    overlap: false,
  });
});

test("recognize: devuelve palabra, distancia y confianza exactas", () => {
  // Distancias 0,5 y 4,5; cercanía 1 - 0,5 / 2,5 = 0,8; confianza 0,4 + 0,5 = 0,9.
  const result = recognize(flat(0.5), flatTemplates);
  assert.equal(result.word, "uno");
  assert.equal(result.distance, 0.5);
  assert.ok(Math.abs(result.confidence - 0.9) < 1e-12);
});

test("recognize: rechaza una entrada lejana", () => {
  // La plantilla más cercana está a 10 - 6 = 4, por encima de 2,5.
  assert.deepEqual(recognize(flat(10), flatTemplates), {
    word: null,
    distance: 4,
    confidence: 0,
    reason: "No se parece lo suficiente a ninguna palabra.",
  });
});

test("recognize: rechaza un empate entre dos palabras", () => {
  // El valor 3 está a distancia 2 de ambas palabras.
  assert.deepEqual(recognize(flat(3), flatTemplates), {
    word: null,
    distance: 2,
    confidence: 0,
    reason: "Dos palabras se parecen demasiado.",
  });
});

test("recognize: rechaza si no hay plantillas válidas", () => {
  for (const invalid of [[], null, [{ word: "uno", features: [] }]]) {
    const result = recognize(flat(0), invalid);
    assert.equal(result.word, null);
    assert.equal(result.distance, Infinity);
    assert.equal(result.reason, "No hay plantillas válidas.");
  }
});

// ---------- Requisito: voz sintética reproducible ----------

test("synthesizeWord: la misma semilla repite el audio y otra lo cambia", () => {
  const first = synthesizeWord("tamaku", 11, RATE);
  assert.deepEqual(synthesizeWord("tamaku", 11, RATE), first);
  assert.notDeepEqual(synthesizeWord("tamaku", 12, RATE), first);
});

test("synthesizeWord: rechaza palabras vacías y frecuencias fuera de rango", () => {
  assert.throws(() => synthesizeWord("   ", 1, RATE), TypeError);
  assert.throws(() => synthesizeWord("tamaku", 1, 3999), RangeError);
  assert.throws(() => synthesizeWord("tamaku", 1, 192001), RangeError);
});

// ---------- Requisito: tasa de error por carácter ----------

test("cer: da 0 en textos iguales", () => {
  for (const word of WORDS) assert.equal(cer(word, word), 0);
  // La misma letra, compuesta y descompuesta, cuenta como igual.
  assert.equal(cer("\u00f1", "n\u0303"), 0);
});

test("cer: da el valor exacto en casos calculados a mano", () => {
  // tamaku -> tamiku: 1 sustitución entre 6 caracteres.
  assert.equal(cer("tamaku", "tamiku"), 1 / 6);
  // nirelo -> nilo: 2 eliminaciones entre 6 caracteres.
  assert.equal(cer("nirelo", "nilo"), 2 / 6);
  // ab -> abcde: 3 inserciones entre 2 caracteres; puede superar 1.
  assert.equal(cer("ab", "abcde"), 1.5);
});

test("cer: una hipótesis nula da 1 y una referencia vacía lanza un error", () => {
  assert.equal(cer("sopibe", null), 1);
  assert.throws(() => cer("", "sopibe"), TypeError);
  assert.throws(() => cer(null, "sopibe"), TypeError);
});