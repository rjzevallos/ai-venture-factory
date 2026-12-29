// recognizer.mjs
// Reconocedor de palabras aisladas para un vocabulario pequeño, sin dependencias.
// Los umbrales son propuestas de diseño: deben validarse con voces reales y consentidas,
// usando grabaciones que no sirvan de plantilla.
// El audio sintético solo comprueba que el código funciona; no mide precisión con hablantes.

const TARGET_RATE = 16000;
const FRAME = 400; // 25 ms
const HOP = 160; // 10 ms
const FFT_SIZE = 512;
const MEL_BANDS = 26;
const COEFFS = 12;
const MIN_FRAMES = 10;
const MAX_FRAMES = 300;
const MAX_SECONDS = 30;
const MIN_RMS = 1e-3;
const MEL_FLOOR = 1e-5;
const BAND_RATIO = 0.2;
const MARGIN = 0.1;

// Umbral provisional para cuando las plantillas no permiten calcular uno propio.
export const DEFAULT_THRESHOLD = 5.5;

// ---------- Tablas precalculadas ----------

const hamming = Float64Array.from({ length: FRAME }, (_, i) =>
  0.54 - 0.46 * Math.cos((2 * Math.PI * i) / (FRAME - 1)));

const cosTable = Float64Array.from({ length: FFT_SIZE / 2 }, (_, i) =>
  Math.cos((2 * Math.PI * i) / FFT_SIZE));
const sinTable = Float64Array.from({ length: FFT_SIZE / 2 }, (_, i) =>
  Math.sin((2 * Math.PI * i) / FFT_SIZE));

const bitReverse = (() => {
  const table = new Uint16Array(FFT_SIZE);
  const bits = Math.log2(FFT_SIZE);
  for (let i = 0; i < FFT_SIZE; i++) {
    let reversed = 0;
    for (let b = 0; b < bits; b++) if (i & (1 << b)) reversed |= 1 << (bits - 1 - b);
    table[i] = reversed;
  }
  return table;
})();

const melFilters = (() => {
  const toMel = (hz) => 2595 * Math.log10(1 + hz / 700);
  const toHz = (mel) => 700 * (10 ** (mel / 2595) - 1);
  const top = toMel(TARGET_RATE / 2);
  const edges = Array.from({ length: MEL_BANDS + 2 }, (_, i) =>
    toHz((top * i) / (MEL_BANDS + 1)));
  const filters = [];
  for (let b = 0; b < MEL_BANDS; b++) {
    const [low, mid, high] = [edges[b], edges[b + 1], edges[b + 2]];
    const bins = [];
    const weights = [];
    for (let k = 0; k <= FFT_SIZE / 2; k++) {
      const hz = (k * TARGET_RATE) / FFT_SIZE;
      const weight = Math.min((hz - low) / (mid - low), (high - hz) / (high - mid));
      if (weight > 0) {
        bins.push(k);
        weights.push(weight);
      }
    }
    filters.push({ bins, weights });
  }
  return filters;
})();

const dctTable = Array.from({ length: COEFFS }, (_, c) =>
  Float64Array.from({ length: MEL_BANDS }, (_, b) =>
    Math.sqrt(2 / MEL_BANDS) * Math.cos((Math.PI * (c + 1) * (b + 0.5)) / MEL_BANDS)));

// ---------- Rasgos cepstrales ----------

function fft(re, im) {
  for (let i = 0; i < FFT_SIZE; i++) {
    const j = bitReverse[i];
    if (j > i) {
      const r = re[i]; re[i] = re[j]; re[j] = r;
      const m = im[i]; im[i] = im[j]; im[j] = m;
    }
  }
  for (let size = 2; size <= FFT_SIZE; size *= 2) {
    const half = size / 2;
    const step = FFT_SIZE / size;
    for (let start = 0; start < FFT_SIZE; start += size) {
      for (let k = 0; k < half; k++) {
        const c = cosTable[k * step];
        const s = sinTable[k * step];
        const a = start + k;
        const b = a + half;
        const tr = re[b] * c + im[b] * s;
        const ti = im[b] * c - re[b] * s;
        re[b] = re[a] - tr;
        im[b] = im[a] - ti;
        re[a] += tr;
        im[a] += ti;
      }
    }
  }
}

function cleanSamples(samples, rate) {
  const length = Math.min(samples.length, Math.floor(rate * MAX_SECONDS));
  const out = new Float64Array(length);
  let sum = 0;
  for (let i = 0; i < length; i++) {
    const value = Number(samples[i]);
    out[i] = Number.isFinite(value) ? value : 0;
    sum += out[i];
  }
  const mean = length ? sum / length : 0;
  for (let i = 0; i < length; i++) out[i] -= mean;
  return out;
}

// Remuestreo con sinc enventanado; filtra antes de reducir la frecuencia.
function resample(input, rate) {
  if (rate === TARGET_RATE) return input;
  const ratio = rate / TARGET_RATE;
  const cutoff = Math.min(1, 1 / ratio);
  const half = 8 / cutoff;
  const out = new Float64Array(Math.floor(input.length / ratio));
  for (let i = 0; i < out.length; i++) {
    const center = i * ratio;
    const from = Math.max(0, Math.ceil(center - half));
    const to = Math.min(input.length - 1, Math.floor(center + half));
    let total = 0;
    let weightSum = 0;
    for (let j = from; j <= to; j++) {
      const x = j - center;
      const arg = Math.PI * x * cutoff;
      const sinc = Math.abs(arg) < 1e-9 ? 1 : Math.sin(arg) / arg;
      const weight = sinc * (0.5 + 0.5 * Math.cos((Math.PI * x) / half));
      total += input[j] * weight;
      weightSum += weight;
    }
    out[i] = Math.abs(weightSum) > 1e-9 ? total / weightSum : 0;
  }
  return out;
}

// Devuelve [primera, última] trama con voz, o null si solo hay silencio.
function findSpeech(audio) {
  const count = Math.floor((audio.length - FRAME) / HOP) + 1;
  if (count < MIN_FRAMES) return null;
  const energy = new Float64Array(count);
  let max = 0;
  for (let f = 0; f < count; f++) {
    let sum = 0;
    for (let i = f * HOP; i < f * HOP + FRAME; i++) sum += audio[i] * audio[i];
    energy[f] = sum / FRAME;
    if (energy[f] > max) max = energy[f];
  }
  if (!(max >= MIN_RMS * MIN_RMS)) return null;
  const background = Float64Array.from(energy).sort()[Math.floor(count * 0.1)];
  const limit = Math.max(max * 1e-3, Math.min(background * 4, max * 0.03));
  let first = 0;
  let last = count - 1;
  while (first < last && energy[first] < limit) first++;
  while (last > first && energy[last] < limit) last--;
  last = Math.min(last, first + MAX_FRAMES - 1);
  return last - first + 1 >= MIN_FRAMES ? [first, last] : null;
}

/**
 * Extrae entre 10 y 300 tramas de 12 coeficientes (c1-c12) con la media restada.
 * Devuelve [] si hay silencio, audio demasiado corto o una entrada inválida.
 */
export function extractFeatures(samples, rate = TARGET_RATE) {
  if (!samples || !Number.isFinite(samples.length) || !Number.isFinite(rate) || rate <= 0) {
    return [];
  }
  const audio = resample(cleanSamples(samples, rate), rate);
  const speech = findSpeech(audio);
  if (!speech) return [];

  const [first, last] = speech;
  const count = last - first + 1;
  const mel = new Float64Array(count * MEL_BANDS);
  const re = new Float64Array(FFT_SIZE);
  const im = new Float64Array(FFT_SIZE);
  let maxMel = 0;
  for (let f = 0; f < count; f++) {
    re.fill(0);
    im.fill(0);
    const offset = (first + f) * HOP;
    for (let i = 0; i < FRAME; i++) re[i] = audio[offset + i] * hamming[i];
    fft(re, im);
    for (let b = 0; b < MEL_BANDS; b++) {
      const { bins, weights } = melFilters[b];
      let sum = 0;
      for (let n = 0; n < bins.length; n++) {
        const k = bins[n];
        sum += weights[n] * (re[k] * re[k] + im[k] * im[k]);
      }
      mel[f * MEL_BANDS + b] = sum;
      if (sum > maxMel) maxMel = sum;
    }
  }
  if (!(maxMel > 0) || !Number.isFinite(maxMel)) return [];

  // El suelo relativo evita que el ruido débil domine el logaritmo.
  const floor = maxMel * MEL_FLOOR;
  for (let i = 0; i < mel.length; i++) mel[i] = Math.log(Math.max(mel[i], floor));

  const frames = [];
  const means = new Float64Array(COEFFS);
  for (let f = 0; f < count; f++) {
    const frame = new Array(COEFFS);
    for (let c = 0; c < COEFFS; c++) {
      let sum = 0;
      for (let b = 0; b < MEL_BANDS; b++) sum += mel[f * MEL_BANDS + b] * dctTable[c][b];
      frame[c] = sum;
      means[c] += sum / count;
    }
    frames.push(frame);
  }
  return frames.map((frame) =>
    frame.map((value, c) => Math.round((value - means[c]) * 1e4) / 1e4));
}

// ---------- Comparación y decisión ----------

function validFeatures(features) {
  if (!Array.isArray(features) || features.length < MIN_FRAMES) return false;
  return features.every((frame) => {
    if (!frame || frame.length !== COEFFS) return false;
    for (let c = 0; c < COEFFS; c++) if (!Number.isFinite(frame[c])) return false;
    return true;
  });
}

// DTW con dos filas y banda del 20 %; coste total dividido por la longitud del camino.
function dtw(a, b) {
  const n = a.length;
  const m = b.length;
  const slope = (m - 1) / (n - 1);
  const radius = Math.max(2, Math.ceil(m * BAND_RATIO), Math.ceil(slope) + 1);
  let prevCost = new Float64Array(m).fill(Infinity);
  let prevLength = new Float64Array(m);
  let cost = new Float64Array(m);
  let length = new Float64Array(m);
  for (let i = 0; i < n; i++) {
    cost.fill(Infinity);
    length.fill(0);
    const center = i * slope;
    const from = Math.max(0, Math.floor(center - radius));
    const to = Math.min(m - 1, Math.ceil(center + radius));
    for (let j = from; j <= to; j++) {
      let best = i === 0 && j === 0 ? 0 : Infinity;
      let steps = 0;
      if (i > 0 && j > 0 && prevCost[j - 1] < best) {
        best = prevCost[j - 1];
        steps = prevLength[j - 1];
      }
      if (i > 0 && prevCost[j] < best) {
        best = prevCost[j];
        steps = prevLength[j];
      }
      if (j > 0 && cost[j - 1] < best) {
        best = cost[j - 1];
        steps = length[j - 1];
      }
      if (best === Infinity) continue;
      let sum = 0;
      for (let c = 0; c < COEFFS; c++) {
        const diff = a[i][c] - b[j][c];
        sum += diff * diff;
      }
      cost[j] = best + Math.sqrt(sum);
      length[j] = steps + 1;
    }
    [prevCost, cost] = [cost, prevCost];
    [prevLength, length] = [length, prevLength];
  }
  return prevCost[m - 1] / Math.max(1, prevLength[m - 1]);
}

function groupTemplates(templates) {
  const groups = new Map();
  if (!Array.isArray(templates)) return groups;
  for (const item of templates) {
    if (!item || typeof item.word !== "string" || !item.word) continue;
    if (!validFeatures(item.features)) continue;
    if (!groups.has(item.word)) groups.set(item.word, []);
    groups.get(item.word).push(item.features);
  }
  return groups;
}

function thresholdFromGroups(groups) {
  const lists = [...groups.values()];
  let intra = null;
  let inter = null;
  for (const list of lists) {
    const few = list.slice(0, 3);
    for (let i = 0; i < few.length; i++) {
      for (let j = i + 1; j < few.length; j++) {
        intra = Math.max(intra ?? 0, dtw(few[i], few[j]));
      }
    }
  }
  // Con muchas palabras se usa una plantilla de cada una para limitar el cálculo.
  const perWord = lists.length <= 10 ? 3 : 1;
  for (let a = 0; a < lists.length; a++) {
    for (let b = a + 1; b < lists.length; b++) {
      for (const x of lists[a].slice(0, perWord)) {
        for (const y of lists[b].slice(0, perWord)) {
          inter = Math.min(inter ?? Infinity, dtw(x, y));
        }
      }
    }
  }
  const overlap = intra !== null && inter !== null && intra >= inter;
  let threshold = DEFAULT_THRESHOLD;
  if (overlap) threshold = Math.min(DEFAULT_THRESHOLD, inter);
  else if (intra !== null && inter !== null) threshold = (intra + inter) / 2;
  else if (inter !== null) threshold = Math.min(DEFAULT_THRESHOLD, inter * 0.75);
  return { threshold, intra, inter, overlap };
}

/**
 * Calcula el umbral: punto medio entre la mayor distancia dentro de una palabra
 * y la menor entre palabras. Si overlap es true, conviene revisar las grabaciones.
 */
export function calibrateThreshold(templates) {
  return thresholdFromGroups(groupTemplates(templates));
}

/**
 * Compara los rasgos con plantillas {word, features}.
 * Devuelve {word, distance, confidence, reason}; word es null si se rechaza.
 * distance es Infinity si no hubo comparación posible.
 * confidence (0-1) es un índice orientativo, no una probabilidad.
 * options.threshold permite reutilizar un umbral ya calculado.
 */
export function recognize(features, templates, options = {}) {
  const reject = (reason, distance = Infinity) =>
    ({ word: null, distance, confidence: 0, reason });

  if (!validFeatures(features)) return reject("Silencio o audio demasiado corto.");
  const groups = groupTemplates(templates);
  if (groups.size === 0) return reject("No hay plantillas válidas.");

  let bestWord = null;
  let best = Infinity;
  let second = Infinity;
  for (const [word, list] of groups) {
    let nearest = Infinity;
    for (const template of list) nearest = Math.min(nearest, dtw(features, template));
    if (nearest < best) {
      second = best;
      best = nearest;
      bestWord = word;
    } else if (nearest < second) {
      second = nearest;
    }
  }
  if (!Number.isFinite(best)) return reject("No se pudo comparar el audio.");

  const custom = options?.threshold;
  const threshold = Number.isFinite(custom) && custom > 0
    ? custom
    : thresholdFromGroups(groups).threshold;
  if (best > threshold) return reject("No se parece lo suficiente a ninguna palabra.", best);

  const hasSecond = Number.isFinite(second);
  const separation = hasSecond ? (second > 0 ? (second - best) / second : 0) : 1;
  if (separation < MARGIN) return reject("Dos palabras se parecen demasiado.", best);

  const closeness = threshold > 0 ? 1 - best / threshold : 1;
  const confidence = hasSecond
    ? 0.5 * closeness + 0.5 * Math.min(1, separation * 2)
    : closeness;
  return {
    word: bestWord,
    distance: best,
    confidence: Math.min(1, Math.max(0, confidence)),
    reason: "Palabra reconocida.",
  };
}

// ---------- Voz sintética de demostración ----------

const voicedPhone = (f1, f2, f3, duration, level, trill = false) =>
  ({ type: "voiced", freqs: [f1, f2, f3], duration, level, trill });
const noisePhone = (center, width) =>
  ({ type: "noise", freqs: [center], width, duration: 0.11, level: 0.07 });
const stopPhone = (center, width, voiced = false) =>
  ({ type: "stop", freqs: [center], width, voiced, duration: 0.1, level: 0.08 });

const PHONES = {
  a: voicedPhone(800, 1300, 2500, 0.14, 0.14),
  e: voicedPhone(480, 1950, 2650, 0.14, 0.14),
  i: voicedPhone(290, 2350, 3100, 0.14, 0.13),
  o: voicedPhone(500, 900, 2500, 0.14, 0.14),
  u: voicedPhone(320, 680, 2300, 0.14, 0.13),
  m: voicedPhone(250, 1000, 2100, 0.09, 0.09),
  n: voicedPhone(260, 1500, 2600, 0.09, 0.09),
  l: voicedPhone(370, 1200, 2900, 0.09, 0.1),
  r: voicedPhone(450, 1350, 1750, 0.09, 0.09, true),
  w: voicedPhone(300, 600, 2050, 0.09, 0.1),
  y: voicedPhone(260, 2100, 3400, 0.09, 0.1),
  s: noisePhone(5600, 1300),
  z: noisePhone(4500, 900),
  f: noisePhone(3400, 3000),
  v: noisePhone(1100, 1500),
  h: noisePhone(1500, 700),
  j: noisePhone(2000, 600),
  x: noisePhone(2800, 700),
  p: stopPhone(800, 500),
  t: stopPhone(4200, 1200),
  k: stopPhone(2100, 500),
  q: stopPhone(1350, 350),
  c: stopPhone(3000, 700),
  b: stopPhone(650, 400, true),
  d: stopPhone(3700, 1000, true),
  g: stopPhone(1800, 450, true),
};

function hashText(text) {
  let hash = 2166136261;
  for (const char of text) hash = Math.imul(hash ^ char.codePointAt(0), 16777619);
  hash = Math.imul(hash ^ (hash >>> 15), 2246822507);
  return (hash ^ (hash >>> 13)) >>> 0;
}

function createRandom(seed) {
  let state = hashText(String(seed));
  return () => {
    state = (state + 0x6d2b79f5) >>> 0;
    let t = Math.imul(state ^ (state >>> 15), state | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function phoneFor(char) {
  if (Object.hasOwn(PHONES, char)) return PHONES[char];
  if (!/[\p{L}\p{N}]/u.test(char)) return { type: "pause", freqs: [], duration: 0.06 };
  // Las letras sin entrada propia reciben un sonido artificial estable.
  const hash = hashText(char);
  const low = 280 + (hash % 9) * 65;
  const mid = 950 + ((hash >>> 8) % 17) * 90;
  return voicedPhone(low, mid, 2700 + ((hash >>> 16) % 9) * 110, 0.12, 0.12);
}

function wordToPhones(word) {
  const phones = [];
  for (const char of word.toLowerCase().normalize("NFD")) {
    const previous = phones[phones.length - 1];
    if (/\p{M}/u.test(char) && previous) {
      // Los signos diacríticos desplazan las resonancias de la letra base.
      const shift = 1.12 + (char.codePointAt(0) % 7) * 0.03;
      previous.freqs = previous.freqs.map((hz, i) => (i === 0 && previous.freqs.length > 1
        ? hz * 0.88
        : hz * shift));
    } else {
      const phone = phoneFor(char);
      phones.push({ ...phone, freqs: [...phone.freqs] });
    }
  }
  return phones;
}

const envelope = (i, length, edge) => Math.min(1, (i + 1) / edge, (length - i) / edge);

function addVoiced(out, start, length, phone, voice, rate) {
  const amplitudes = [];
  let power = 0;
  for (let hz = voice.pitch; hz < Math.min(5500, rate * 0.46); hz += voice.pitch) {
    let amplitude = 0.002;
    phone.freqs.forEach((freq, i) => {
      const x = (hz - freq * voice.formants) / (90 + i * 35);
      amplitude += [1, 0.7, 0.4][i] / (1 + x * x);
    });
    amplitudes.push(amplitude);
    power += (amplitude * amplitude) / 2;
  }
  const gain = phone.level / Math.sqrt(power || 1);
  const edge = Math.max(1, rate * 0.006);
  for (let i = 0; i < length && start + i < out.length; i++) {
    const vibrato = 1 + 0.015 * Math.sin((2 * Math.PI * 4 * (start + i)) / rate);
    voice.phase = (voice.phase + (2 * Math.PI * voice.pitch * vibrato) / rate) % (2 * Math.PI);
    let value = 0;
    for (let k = 0; k < amplitudes.length; k++) {
      value += amplitudes[k] * Math.sin((k + 1) * voice.phase);
    }
    const trill = phone.trill ? 0.6 + 0.4 * Math.cos((2 * Math.PI * 28 * i) / rate) : 1;
    out[start + i] += value * gain * trill * envelope(i, length, edge);
  }
}

function addNoise(out, start, length, phone, voice, rate, random) {
  const center = Math.min(phone.freqs[0] * voice.formants, rate * 0.42);
  const radius = Math.exp((-Math.PI * Math.min(phone.width, rate * 0.25)) / rate);
  const feedback = 2 * radius * Math.cos((2 * Math.PI * center) / rate);
  const buffer = new Float64Array(length);
  let [x1, x2, y1, y2, power] = [0, 0, 0, 0, 0];
  for (let i = 0; i < length; i++) {
    const x = random() * 2 - 1;
    const y = x - x2 + feedback * y1 - radius * radius * y2;
    [x2, x1, y2, y1] = [x1, x, y1, y];
    buffer[i] = y;
    power += y * y;
  }
  const gain = phone.level / Math.sqrt(power / Math.max(1, length) || 1);
  const edge = Math.max(1, rate * 0.004);
  for (let i = 0; i < length && start + i < out.length; i++) {
    out[start + i] += buffer[i] * gain * envelope(i, length, edge);
  }
}

/**
 * Genera una señal artificial a partir de las letras; la misma semilla da el mismo audio.
 * Solo sirve para probar el código: no imita a hablantes ni demuestra precisión real.
 */
export function synthesizeWord(word, seed = 1, rate = TARGET_RATE) {
  if (typeof word !== "string" || !word.trim()) {
    throw new TypeError("La palabra no puede estar vacía.");
  }
  if (!Number.isFinite(rate) || rate < 4000 || rate > 192000) {
    throw new RangeError("La frecuencia de muestreo debe estar entre 4000 y 192000 Hz.");
  }
  const random = createRandom(seed);
  const vary = (amount) => 1 + (random() * 2 - 1) * amount;
  const voice = { pitch: 125 * vary(0.12), formants: vary(0.025), phase: 0 };
  const tempo = vary(0.1);
  const volume = vary(0.2);

  const phones = wordToPhones(word.trim());
  const nominal = phones.reduce((sum, phone) => sum + phone.duration, 0);
  const stretch = Math.max(1, 0.25 / nominal);
  const lengths = phones.map((phone) =>
    Math.max(1, Math.round(phone.duration * stretch * tempo * vary(0.06) * rate)));
  const padding = Math.round(0.06 * rate);
  const out = new Float32Array(lengths.reduce((sum, n) => sum + n, 0) + 2 * padding);

  let position = padding;
  phones.forEach((phone, index) => {
    const length = lengths[index];
    if (phone.type === "voiced") {
      addVoiced(out, position, length, phone, voice, rate);
    } else if (phone.type === "noise") {
      addNoise(out, position, length, phone, voice, rate, random);
    } else if (phone.type === "stop") {
      // Cierre breve (con murmullo si es sonora) seguido de una explosión de ruido.
      const gap = Math.floor(length * 0.42);
      if (phone.voiced) {
        const murmur = { freqs: [220, 700, 2000], level: 0.05 };
        addVoiced(out, position, gap, murmur, voice, rate);
      }
      addNoise(out, position + gap, length - gap, phone, voice, rate, random);
    }
    position += length;
  });

  let peak = 0;
  for (let i = 0; i < out.length; i++) {
    out[i] = out[i] * volume + (random() * 2 - 1) * 0.001;
    peak = Math.max(peak, Math.abs(out[i]));
  }
  if (peak > 0.95) for (let i = 0; i < out.length; i++) out[i] *= 0.95 / peak;
  return out;
}

// ---------- Tasa de error por carácter ----------

/**
 * Distancia de edición dividida por la longitud de la referencia, tras normalizar en NFC.
 * Puede superar 1 si la hipótesis es más larga. Los rechazos deben contarse aparte;
 * una hipótesis nula se trata como texto vacío.
 */
export function cer(reference, hypothesis) {
  if (typeof reference !== "string" || reference.length === 0) {
    throw new TypeError("La referencia no puede estar vacía.");
  }
  const ref = [...reference.normalize("NFC")];
  const hyp = [...String(hypothesis ?? "").normalize("NFC")];
  let previous = Array.from({ length: hyp.length + 1 }, (_, j) => j);
  for (let i = 1; i <= ref.length; i++) {
    const current = [i];
    for (let j = 1; j <= hyp.length; j++) {
      current[j] = Math.min(
        previous[j] + 1,
        current[j - 1] + 1,
        previous[j - 1] + (ref[i - 1] === hyp[j - 1] ? 0 : 1),
      );
    }
    previous = current;
  }
  return previous[hyp.length] / ref.length;
}