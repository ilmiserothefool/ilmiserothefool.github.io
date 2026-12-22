"""Independent Python check of the v3 page model on a live snapshot. Usage: xcheck3.py <live.json> <bars3> <js_out.json> <lib_dir>"""
import sys, json, numpy as np, datetime as dt
sys.path.insert(0, sys.argv[4]); import q3, clock3
data = json.load(open(sys.argv[1], encoding='utf-8')); js = json.load(open(sys.argv[3])); _pc = json.load(open(sys.argv[2])); P, CLOCK = _pc['P'], _pc['CLOCK']
tick = lambda p: 0.1 if p < 10 else 0.5 if p < 50 else 1 if p < 500 else 5 if p < 1000 else 10
def calib(b, a, l):
    if b and a and b > 0 and a > 0 and a >= b:
        mid = (b + a) / 2
        if a - b <= max(0.25 * mid, 3 * tick(mid)): return mid
        if l is not None and b <= l <= a: return l
    return np.nan
def tmin(s): d = dt.datetime.strptime(s, '%Y-%m-%dT%H:%M'); return int((d - dt.datetime(1970, 1, 1)).total_seconds() // 60)
wd = lambda b, a: max(a - b, tick(a)) if b and a else np.nan
class WSmile:
    """Independent spread-weighted parity and local-linear smile (numpy)."""
    def __init__(self, K, C, P, wc, wp):
        from scipy.optimize import brentq
        both = ~np.isnan(C) & ~np.isnan(P); y = K + C - P; F = np.median(y[both]); near = both & (np.abs(K - F) <= max(0.02 * F, 400))
        if near.sum() < 4: self.F0 = float(F)
        elif not np.all((wc[near] > 0) & (wp[near] > 0)): self.F0 = float(np.median(y[near]))
        else:
            v = y[near]; w = 1 / (wc[near] + wp[near]); o = np.argsort(v, kind='stable'); cs = np.cumsum(w[o]); m = v[o][np.argmax(cs >= w.sum() / 2)]; keep = np.abs(v - m) * w <= 1.5; self.F0 = float(np.sum(v[keep] * w[keep] ** 2) / np.sum(w[keep] ** 2))
        F0 = self.F0; dK = np.min(np.diff(np.sort(K))); X, S, W = [], [], []
        for k, c, p, a, b in zip(K, C, P, wc, wp):
            tc = c - max(F0 - k, 0); tp = p - max(k - F0, 0); cw, pw = a, b
            if abs(k - F0) <= dK / 2: t = np.nanmean([tc, tp]); sp = (a + b) / 2 if a > 0 and b > 0 else np.nan
            elif k < F0: t, sp = (tp, pw) if not np.isnan(tp) else (tc, cw)
            else: t, sp = (tc, cw) if not np.isnan(tc) else (tp, pw)
            if not t > 0: continue
            g = lambda s: float(q3.black(np.array([F0]), np.array([k]), np.array([s]), np.array([k >= F0]))[0]) - t
            if g(1e-7) > 0 or g(5) < 0: continue
            s = brentq(g, 1e-7, 5, xtol=1e-14, rtol=1e-14); w = 1.0
            if s >= 4.9: continue
            if sp > 0: d1 = (np.log(F0 / k) + .5 * s * s) / s; w = 1 / ((.5 * sp / (F0 * np.exp(-.5 * d1 * d1) / np.sqrt(2 * np.pi))) ** 2 + 1e-7)
            X.append(np.log(k / F0)); S.append(s); W.append(w)
        o = np.argsort(X); self.x = np.array(X)[o]; self.s = np.array(S)[o]; self.w = np.array(W)[o]; self.h = 2.5 * np.median(np.diff(self.x)); self.s0 = float(self.ll(np.array([0.0]))[0][0])
    def ll(self, q):
        q = np.clip(np.atleast_1d(q), self.x[0], self.x[-1]); out = []
        for z in q:
            w = self.w * np.exp(-.5 * ((self.x - z) / self.h) ** 2); A = np.vstack([np.ones_like(self.x), self.x - z]).T; G = A.T @ (w[:, None] * A); out.append(np.linalg.solve(G, A.T @ (w * self.s))[0])
        return np.array(out), None
class Clock2(clock3.Clock):
    """Averaging window as the exchange defines it: 13:00-13:25 every five seconds, plus the close."""
    def _rem(self, t, exp):
        ws = np.maximum(exp - 30, tq); we = np.maximum(exp - 5, tq); tin = np.clip(t, ws, we); r = (we - tin) / 25.0
        return np.where(t < ws, self._c(ws) - self._c(np.minimum(t, ws)), 0.0) + r * r * (self._c(we) - self._c(tin)) / 3.0
tq = tmin(data['fetched']); worst = 0; worst_b = 0
hol = {q3.day_of(dt.date.fromisoformat(s)) for s in CLOCK['holidays']}
class PageCal(q3.Cal):
    def is_tday(self, d): return (int(d) + 3) % 7 < 5 and int(d) not in hol
cal = PageCal([], -1); prof = dict(CLOCK)
for c in data['contracts']:
    if 'error' in js.get(c['code'], {'error': 1}): print(c['code'], 'skipped:', js.get(c['code'])); continue
    rows = [(r[0], calib(r[1], r[2], r[3]), calib(r[4], r[5], r[6]), wd(r[1], r[2]), wd(r[4], r[5])) for r in c['rows']]
    rows = [r for r in rows if not (np.isnan(r[1]) and np.isnan(r[2]))]
    K = np.array([r[0] for r in rows], float); C = np.array([r[1] for r in rows]); Pp = np.array([r[2] for r in rows])
    if (~np.isnan(C) & ~np.isnan(Pp)).sum() < 3: continue
    sm = WSmile(K, C, Pp, np.array([r[3] for r in rows]), np.array([r[4] for r in rows])); F0 = sm.F0; ts = tmin(c['ts'])
    w = clock3.minute_weights(prof, cal, tq - 5, ts + 5, gap_nd_mult=P['gapNdMult'], us_closed_units=P['usClosedUnits']); ck = Clock2(w, tq - 5, kappa=P['kappa'])
    j = js[c['code']]; idx = np.array(j['idx']); U0 = float(ck.remaining(np.array([tq]), np.array([ts]))[0]); U = ck.remaining(tq + idx, np.full(len(idx), ts))
    wj = np.array(j['w']); tt = np.arange(tq, tq + 6000, 37); wpy = clock3.minute_weights(prof, cal, tq, tq + 6000, gap_nd_mult=P['gapNdMult'], us_closed_units=P['usClosedUnits'])[tt - tq]
    s0 = sm.s0; skew = float((sm.ll(np.array([s0]))[0][0] - sm.ll(np.array([-s0]))[0][0]) / (2 * s0)); Ks = np.array(j['Ks'], float)
    HS = np.array(P['HS'], float); py, lo_, hi_ = [], [], []
    def beat(t): m = t % 1440; return float(np.interp(m - 525 if 525 <= m <= 825 else m - 500 if m >= 900 else m + 940, P['rk'], P['rv']))      # daily rhythm of the level
    ds = j['ds']; wn = float(np.clip((12 - (ts - tq) / 1440.0) / 4, 0, 1)); gb = wn * j['dg'] * (P['gap'][0] * -np.expm1(-idx / 60.0) + P['gap'][1] * -np.expm1(-idx / 960.0)); assert np.max(np.abs(gb - np.array(j['gb']))) < 1e-10
    for dF in [-2500, -800, 0, 600, 2000]:
        F1 = F0 + dF
        for ii, Ui in zip(idx, U):
            for mode in ('model', 'flat'):
                frac = max(Ui / U0, 1e-9); u = float(np.clip(np.log(F1 / F0) / s0, -3, 3)); resp = 0.0 if mode == 'flat' else (P['g1'] + P['gb'] * skew) * u + P['g2'] * u * u
                hab = 0.0 if mode == 'flat' else wn * (beat(tq + ii) - beat(tq) + ds * (P['fade'][0] * -np.expm1(-ii / 60.0) + P['fade'][1] * -np.expm1(-ii / 960.0)))
                satm = s0 * np.sqrt(frac) * np.exp(resp + hab) * (1.1 if mode == 'flat' else 1.0); zz = np.clip(np.log(Ks / F1) / satm, -3, 3); wear = 0.0 if mode == 'flat' else min(np.log(1 / frac), 2.5)
                s1 = satm * sm.ll(np.log(Ks / F1) * s0 / satm)[0] / s0 * np.exp(wear * zz * np.where(zz > 0, P['tilt'][1], P['tilt'][0])); fl = 0.0 if mode == 'flat' else P['floor'][0] * -np.expm1(-ii / P['floor'][2]) * min((ts - tq - ii) / 15.0, 1.0)
                h = max(float(ii), 5.0); a = float(np.interp(np.log(max(h, 15.0)), np.log(HS), P['aTab'])) * np.sqrt(min(h, 15.0) / 15.0)
                sy = np.sqrt(a * a + P['cL'] * np.log(1 / frac) + P['cu'] * u * u); N = ts - tq; hx = max(min(ii, N) - max(0, N - 285), 0) / 60.0
                sb = np.sqrt(P['b0'] ** 2 * min(h, 15.0) / 15.0 + P['b1'] ** 2 * (h / 60.0 + (P['bx2'] - 1) * hx)) * F0; q = 1.2816
                tte = (N - ii) / 60.0; bu = int(np.digitize(abs(u), P['UB'])); bt = int(np.digitize(tte, P['TB'])); lam = P['lam'][bu][bt] * float(np.interp(np.log(max(h, 1e-9)), np.log(HS), P['mu']))
                for k_, s_ in zip(Ks, s1):
                    for call in (True, False):
                        bl = lambda F, s: float(q3.black(np.array([F]), np.array([k_]), np.array([s]), np.array([call]))[0])
                        b_ = bl(F1, s_); p = b_ + fl * np.exp(-b_ / P['floor'][1]); upv = bl(F1, s_ * np.exp(q * sy)) - b_; dnv = b_ - bl(F1, s_ * np.exp(-q * sy)); pu = bl(F1 + q * sb, s_) - b_; pd_ = bl(F1 - q * sb, s_) - b_
                        upb = max(pu, pd_, 0); dnb = max(-min(pu, pd_), 0); nz = max(0.01 * p, 0.3)
                        l0 = max(p - np.sqrt(dnv ** 2 + dnb ** 2 + nz ** 2), 0); h0 = p + np.sqrt(upv ** 2 + upb ** 2 + nz ** 2)
                        py.append(p); lo_.append(max(p - lam * (p - l0), 0)); hi_.append(p + lam * (h0 - p))
    d = np.max(np.abs(np.array(py) - np.array(j['prices']))); db = max(np.max(np.abs(np.array(lo_) - np.array(j['lo']))), np.max(np.abs(np.array(hi_) - np.array(j['hi']))))
    worst = max(worst, d); worst_b = max(worst_b, db)
    print('%-9s rows %d/%d | F0 %.2f/%.2f | s0 %.6f/%.6f | skew %.5f/%.5f | U0 %.4f/%.4f | frac diff %.1e | weights diff %.1e | %d prices: max diff %.2e, bands %.2e | TX-F0 %.0f'
          % (c['code'], len(rows), j['nrows'], F0, j['F0'], s0, j['s0'], skew, j['skew'], U0, j['U0'], np.max(np.abs(U / U0 - np.array(j['frac']))), np.max(np.abs(wpy - wj)), len(py), d, db, data['tx'] - F0))
print('WORST difference: prices %.2e pts, bands %.2e pts' % (worst, worst_b))
