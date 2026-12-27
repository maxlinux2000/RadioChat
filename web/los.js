/* Adaptado de «Línea de visión», de max. Solo la fórmula: no depende de nada. */
// Geometría del enlace. Sin dependencias: también se prueba fuera del móvil.
(function (g) {
  var R = 6371000, C = 299792458;
  // h: alturas del terreno equiespaciadas; d: distancia (m); ha/hb: antena sobre el suelo; ghz: 0 = visual
  function analyze(h, d, ha, hb, ghz, k) {
    var n = h.length, i, miss = -1;
    for (i = 0; i < n; i++) if (h[i] === null) { miss = i; break; }
    if (miss >= 0) return { missing: miss };
    var za = h[0] + ha, zb = h[n - 1] + hb, lam = ghz ? C / (ghz * 1e9) : 0;
    var t = [], l = [], f = [], worst = 0, wv = Infinity, minC = Infinity, blocked = false, tight = false, upA = 0, upB = 0, both = 0;
    for (i = 0; i < n; i++) {
      var d1 = d * i / (n - 1), d2 = d - d1;
      t[i] = h[i] + d1 * d2 / (2 * k * R);
      l[i] = za + (zb - za) * i / (n - 1);
      f[i] = Math.sqrt(lam * d1 * d2 / d);
      if (i === 0 || i === n - 1) continue;
      var c = l[i] - t[i], def = 0.6 * f[i] - c, score = lam ? c / f[i] : c;
      if (c < 0) blocked = true;
      if (def > 0) {
        tight = true;
        upA = Math.max(upA, def * d / d2); upB = Math.max(upB, def * d / d1); both = Math.max(both, def);
      }
      if (score < wv) { wv = score; worst = i; minC = c; }
    }
    return {
      status: blocked ? 'blocked' : tight ? 'marginal' : 'clear', terrain: t, line: l, fresnel: f,
      worst: worst, worstD: d * worst / (n - 1), clearance: minC, ratio: lam ? wv : null,
      upA: upA, upB: upB, both: both, horA: horizon(ha, k), horB: horizon(hb, k),
      fspl: ghz ? 92.45 + 20 * Math.log10(d / 1000) + 20 * Math.log10(ghz) : null
    };
  }
  function horizon(h, k) { return Math.sqrt(2 * k * R * Math.max(0, h)); }
  g.LOS = { analyze: analyze, horizon: horizon };
  if (typeof module !== 'undefined') module.exports = g.LOS;
})(typeof window !== 'undefined' ? window : globalThis);
