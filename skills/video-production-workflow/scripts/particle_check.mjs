// Estudo de movimento. Posições XYZ, centro na origem e eixo Y para cima.
// start e end são quadros absolutos. A função aceita subquadros para motion blur.
export function particleCheck({ count = 2800, seed = 7, start = 12, end = 42 } = {}) {
  if (!Number.isInteger(count) || count < 1 || count > 1_000_000 ||
      !Number.isInteger(seed) || seed < 0 || seed > 0xffffffff ||
      !Number.isFinite(start) || !Number.isFinite(end) || end <= start) {
    throw new RangeError("Revise count, seed e os quadros start < end.");
  }
  const tau = 2 * Math.PI;
  let state = seed;
  const random = () => (state = (Math.imul(1664525, state) + 1013904223) >>> 0) / 4294967296;
  // O contorno começa à esquerda. Os dois arcos percorrem as pernas do visto.
  const points = new Float32Array(10 * count);
  for (let i = 0; i < count; i++) {
    const s = (i + random()) / count;
    const angle = Math.PI + tau * s;
    const phi = tau * random(), r = 0.078 * Math.sqrt(random());
    const radius = 0.73 + r * Math.cos(phi), z = r * Math.sin(phi);
    const x = radius * Math.cos(angle), y = radius * Math.sin(angle);
    const t = s < 1 / 3 ? 3 * s : 1.5 * (s - 1 / 3);
    const tx = s < 1 / 3 ? -0.76 + 0.50 * t : -0.26 + 1.02 * t;
    const ty = s < 1 / 3 ? 0.00 - 0.51 * t : -0.51 + 1.02 * t;
    const a = tau * random(), jitter = 0.082 * Math.sqrt(random());
    points.set([x, y, z, tx + jitter * Math.cos(a), ty + jitter * Math.sin(a), z * 0.65,
      0.15 * s + 0.12 * random(), -0.40 * y + random() * 0.28 - 0.14,
      0.40 * x + random() * 0.28 - 0.14, random() * 0.96 - 0.48], i * 10);
  }
  // Forneça o mesmo Float32Array em cada chamada ao atualizar um atributo de geometria.
  return function sample(frame, out = new Float32Array(3 * count)) {
    if (!Number.isFinite(frame) || !(out instanceof Float32Array) || out.length !== count * 3) {
      throw new RangeError("Informe um quadro finito e um Float32Array de count × 3 valores.");
    }
    const phase = (frame - start) / (end - start);
    for (let i = 0, j = 0; i < points.length; i += 10, j += 3) {
      const u = Math.max(0, Math.min(1, (phase - points[i + 6]) / 0.73));
      const w = u * u * u * (10 + u * (-15 + u * 6));
      const arc = 4 * w * (1 - w);
      for (let k = 0; k < 3; k++) {
        out[j + k] = (1 - w) * points[i + k] + w * points[i + k + 3] + arc * points[i + k + 7];
      }
    }
    return out;
  };
}
