// Usage: node xcheck3.js <core3.js> <params.json> <live.json> <out.json>
const fs = require('fs'); const pc = JSON.parse(fs.readFileSync(process.argv[3], 'utf8')); const DATA = JSON.parse(fs.readFileSync(process.argv[4], 'utf8'));
const Core = new Function('P', 'CLOCK', fs.readFileSync(process.argv[2], 'utf8') + '\nreturn Core;')(pc.P, pc.CLOCK);
const out = {};
for (const c of DATA.contracts) {
  const wd = (b, a) => b != null && a != null ? Math.max(a - b, Core.tickOf(a)) : null;
  const rows = c.rows.map(r => ({k: r[0], c: Core.calib(r[1], r[2], r[3]), p: Core.calib(r[4], r[5], r[6]), wc: wd(r[1], r[2]), wp: wd(r[4], r[5])})).filter(r => r.c != null || r.p != null);
  let m; try { m = Core.buildModel(rows, Core.parseT(DATA.fetched), Core.parseT(c.ts)); } catch (e) { out[c.code] = {error: String(e)}; continue; }
  m.dg = 40; m.ds = 0.12;                                      // as if the level had risen 12 % since the last settlement
  const idx = [0, 7, 30, 60, 300, 915, 1100, m.N - 100, m.N - 45, m.N - 20, m.N - 5].filter(i => i >= 0 && i <= m.N);
  const o = {ds: m.ds, dg: m.dg, gb: idx.map(i => Core.gapBack(m, i)), F0: m.F0, s0: m.s0, skew: m.skew, N: m.N, U0: m.U0, nrows: rows.length, idx, frac: idx.map(i => m.frac(i)), prices: [], lo: [], hi: [], w: []};
  for (let t = Core.parseT(DATA.fetched); t < Core.parseT(DATA.fetched) + 6000; t += 37) o.w.push(Core.weightAt(t));
  const Ks = rows.filter(r => Math.abs(r.k - m.F0) <= 3000 && r.k % 100 === 0).map(r => r.k);
  for (const dF of [-2500, -800, 0, 600, 2000]) for (const i of idx) for (const mode of ['model', 'flat']) {
    const sn = Core.scenario(m, m.F0 + dF, i, {mode, ivMult: mode === 'flat' ? 1.1 : 1});
    for (const K of Ks) for (const cp of ['c', 'p']) { const p = Core.priceAt(m, sn, K, cp), b = Core.band(m, sn, K, cp, p); o.prices.push(p); o.lo.push(b.lo); o.hi.push(b.hi); }
  }
  o.Ks = Ks; out[c.code] = o;
}
fs.writeFileSync(process.argv[5], JSON.stringify(out));
