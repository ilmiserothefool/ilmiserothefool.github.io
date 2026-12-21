"""True out-of-sample test: parameters frozen on 2026-11-11, scored on 11/12 .. 12/22. Usage: oos.py <bars_all> <lib> <old_bars3>"""
import sys, json, numpy as np, pandas as pd, datetime as dt
sys.path.insert(0, sys.argv[2]); import q3, clock3, m3, wf3
from wf3 import interval
B, OLD = sys.argv[1], sys.argv[3]; D = wf3.D
fin = json.load(open(OLD + '/final3.json')); lam = json.load(open(OLD + '/lam3.json')); par = fin['par']; ck = D.clock(fin['prof'], **fin['CK'])
z = np.load(B + '/wf3.npz'); g = {k: z[k] for k in z.files}
f = {k[2:]: g[k] for k in g if k.startswith('f_')}
cut = q3.day_of(dt.date(2026, 11, 12)); te = f['fd0'] >= cut
ft = {k: v[te] for k, v in f.items()}; r = wf3.predict(ft, par, ck)
act = ft['act']; K = ft['K']; call = ft['call'].astype(bool); h = ft['h']; p3 = r['p']; p2 = g['p2'][te]; pw = g['p'][te]
lo, hi = interval(K, call, r['F1'], r['s1'], p3, r['sy'], r['sb'])
u = np.abs(r['u']); tte1 = (ft['exp0'] - ft['t1']) / 60.0; lamv = np.array(lam['lam'])[np.digitize(u, lam['UB']), np.digitize(tte1, lam['TB'])]
L = np.maximum(p3 - lamv * (p3 - lo), 0); H = p3 + lamv * (hi - p3)
zp = np.abs(np.log(K / r['F1']) / r['satm']); ok = np.isfinite(p3) & np.isfinite(p2) & (act >= 1); core = ok & (r['U1'] > 0.3); near = core & (zp <= 1.5); wing = core & (zp > 1.5) & (act >= 2)
days = np.unique(ft['fd0'][ok]); print('OOS days', len(days), q3.fmt(days[0] * 1440)[:5], '->', q3.fmt(days[-1] * 1440)[:5], '| obs', int(ok.sum()), 'near', int(near.sum()), 'wing', int(wing.sum()))
R = {}
def line(nm, m, key=None):
    if m.sum() < 20: return
    e = {n: np.abs(p - act)[m] for n, p in (('v2', p2), ('v3', p3), ('wf', pw))}; a = act[m]
    s = {n: (e[n].mean(), 100 * np.median(e[n] / a)) for n in e}; b = {n: 100 * np.median(((p - act) / act)[m]) for n, p in (('v2', p2), ('v3', p3), ('wf', pw))}
    cov = 100 * np.mean((act[m] >= L[m]) & (act[m] <= H[m]))
    print('%-26s n=%7d | v2 MAE %6.2f rel %5.1f%% bias %+5.1f | frozen v3 MAE %6.2f rel %5.1f%% bias %+5.1f | refit daily MAE %6.2f rel %5.1f%% bias %+5.1f | coverage %4.1f%%' % (nm, m.sum(), s['v2'][0], s['v2'][1], b['v2'], s['v3'][0], s['v3'][1], b['v3'], s['wf'][0], s['wf'][1], b['wf'], cov))
    if key: R[key] = dict(n=int(m.sum()), v2_mae=float(s['v2'][0]), v2_rel=float(s['v2'][1]), v3_mae=float(s['v3'][0]), v3_rel=float(s['v3'][1]), wf_mae=float(s['wf'][0]), wf_rel=float(s['wf'][1]), v3_bias=float(b['v3']), cov=float(cov))
line('near ALL', near, 'near'); line('wing ALL', wing, 'wing')
for hh in sorted(np.unique(h)): line('near h=%d' % hh, near & (h == hh), 'near_h%d' % hh)
for hh in sorted(np.unique(h)): line('wing h=%d' % hh, wing & (h == hh), 'wing_h%d' % hh)
for a, b in [(0, .5), (.5, 1), (1, 2), (2, 9)]: line('near |u| %.1f-%.1f' % (a, b), near & (u >= a) & (u < b), 'near_u%.1f' % a)
nr = ok & (zp <= 1.5)
for a, b in [(0, .5), (.5, 1), (1, 3), (3, 6), (6, 24), (24, 72), (72, 300)]: line('near tte@t1 %.1f-%.1fh' % (a, b), nr & (tte1 >= a) & (tte1 < b), 'tte%.1f' % a)
line('all (coverage)', ok, 'all')
print('\nby day: near MAE v2 / frozen v3 / refit, coverage, TX day range')
for d in days:
    m = near & (ft['fd0'] == d)
    if m.sum() > 100: print('  %s n=%5d  %6.1f %6.1f %6.1f  cov %3.0f%%  bias %+5.1f%%' % (q3.fmt(d * 1440)[:5], m.sum(), np.abs(p2 - act)[m].mean(), np.abs(p3 - act)[m].mean(), np.abs(pw - act)[m].mean(), 100 * np.mean((act[m] >= L[m]) & (act[m] <= H[m])), 100 * np.median(((p3 - act) / act)[m])))
json.dump(R, open(B + '/oos.json', 'w'))
