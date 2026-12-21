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
tq = tmin(data['fetched']); worst = 0; worst_b = 0
hol = {q3.day_of(dt.date.fromisoformat(s)) for s in CLOCK['holidays']}
class PageCal(q3.Cal):
    def is_tday(self, d): return (int(d) + 3) % 7 < 5 and int(d) not in hol
cal = PageCal([], -1); prof = dict(CLOCK)
for c in data['contracts']:
    if 'error' in js.get(c['code'], {'error': 1}): print(c['code'], 'skipped:', js.get(c['code'])); continue
    rows = [(r[0], calib(r[1], r[2], r[3]), calib(r[4], r[5], r[6])) for r in c['rows']]
    rows = [r for r in rows if not (np.isnan(r[1]) and np.isnan(r[2]))]
    K = np.array([r[0] for r in rows], float); C = np.array([r[1] for r in rows]); Pp = np.array([r[2] for r in rows])
    both = ~np.isnan(C) & ~np.isnan(Pp); f = K[both] + C[both] - Pp[both]; F0 = np.median(f)
    near = np.abs(K[both] - F0) <= max(0.02 * F0, 400)
    if near.sum() >= 4: F0 = float(np.median(f[near]))
    sm = q3.Smile(K, C, Pp, F0); ts = tmin(c['ts'])
    w = clock3.minute_weights(prof, cal, tq - 5, ts + 5, gap_nd_mult=P['gapNdMult'], us_closed_units=P['usClosedUnits']); ck = clock3.Clock(w, tq - 5, kappa=P['kappa'])
    j = js[c['code']]; idx = np.array(j['idx']); U0 = float(ck.remaining(np.array([tq]), np.array([ts]))[0]); U = ck.remaining(tq + idx, np.full(len(idx), ts))
    wj = np.array(j['w']); tt = np.arange(tq, tq + 6000, 37); wpy = clock3.minute_weights(prof, cal, tq, tq + 6000, gap_nd_mult=P['gapNdMult'], us_closed_units=P['usClosedUnits'])[tt - tq]
    s0 = sm.s0; skew = float((sm.ll(np.array([s0]))[0][0] - sm.ll(np.array([-s0]))[0][0]) / (2 * s0)); Ks = np.array(j['Ks'], float)
    HS = np.array(P['HS'], float); py, lo_, hi_ = [], [], []
    for dF in [-2500, -800, 0, 600, 2000]:
        F1 = F0 + dF
        for ii, Ui in zip(idx, U):
            for mode in ('model', 'flat'):
                frac = max(Ui / U0, 1e-9); u = float(np.clip(np.log(F1 / F0) / s0, -3, 3)); resp = 0.0 if mode == 'flat' else (P['g1'] + P['gb'] * skew) * u + P['g2'] * u * u
                satm = s0 * np.sqrt(frac) * np.exp(resp) * (1.1 if mode == 'flat' else 1.0)
                s1 = satm * sm.ll(np.log(Ks / F1) * s0 / satm)[0] / s0
                h = float(ii); a = float(np.interp(np.log(max(h, 15.0)), np.log(HS), P['aTab'])) * np.sqrt(min(h, 15.0) / 15.0)
                sy = np.sqrt(a * a + P['cL'] * np.log(1 / frac) + P['cu'] * u * u); N = ts - tq; hx = max(min(ii, N) - max(0, N - 285), 0) / 60.0
                sb = np.sqrt(P['b0'] ** 2 * min(h, 15.0) / 15.0 + P['b1'] ** 2 * (h / 60.0 + (P['bx2'] - 1) * hx)) * F0; q = 1.2816
                tte = (N - ii) / 60.0; bu = int(np.digitize(abs(u), P['UB'])); bt = int(np.digitize(tte, P['TB'])); lam = P['lam'][bu][bt] * float(np.interp(np.log(max(h, 1e-9)), np.log(HS), P['mu']))
                for k_, s_ in zip(Ks, s1):
                    for call in (True, False):
                        bl = lambda F, s: float(q3.black(np.array([F]), np.array([k_]), np.array([s]), np.array([call]))[0])
                        p = bl(F1, s_); upv = bl(F1, s_ * np.exp(q * sy)) - p; dnv = p - bl(F1, s_ * np.exp(-q * sy)); pu = bl(F1 + q * sb, s_) - p; pd_ = bl(F1 - q * sb, s_) - p
                        upb = max(pu, pd_, 0); dnb = max(-min(pu, pd_), 0); nz = max(0.01 * p, 0.3)
                        l0 = max(p - np.sqrt(dnv ** 2 + dnb ** 2 + nz ** 2), 0); h0 = p + np.sqrt(upv ** 2 + upb ** 2 + nz ** 2)
                        py.append(p); lo_.append(max(p - lam * (p - l0), 0)); hi_.append(p + lam * (h0 - p))
    d = np.max(np.abs(np.array(py) - np.array(j['prices']))); db = max(np.max(np.abs(np.array(lo_) - np.array(j['lo']))), np.max(np.abs(np.array(hi_) - np.array(j['hi']))))
    worst = max(worst, d); worst_b = max(worst_b, db)
    print('%-9s rows %d/%d | F0 %.2f/%.2f | s0 %.6f/%.6f | skew %.5f/%.5f | U0 %.4f/%.4f | frac diff %.1e | weights diff %.1e | %d prices: max diff %.2e, bands %.2e | TX-F0 %.0f'
          % (c['code'], len(rows), j['nrows'], F0, j['F0'], s0, j['s0'], skew, j['skew'], U0, j['U0'], np.max(np.abs(U / U0 - np.array(j['frac']))), np.max(np.abs(wpy - wj)), len(py), d, db, data['tx'] - F0))
print('WORST difference: prices %.2e pts, bands %.2e pts' % (worst, worst_b))
