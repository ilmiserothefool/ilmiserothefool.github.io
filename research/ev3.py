"""Evaluate walk-forward output. Usage: ev3.py <bars3> <lib> [out_json]"""
import sys, json, numpy as np, pandas as pd, datetime as dt
sys.path.insert(0, sys.argv[2]); import q3, clock3, m3
from wf3 import interval
B = sys.argv[1]; z = np.load(B + '/wf3.npz'); g = {k: z[k] for k in z.files}
act = g['f_act']; p3 = g['p']; p2 = g['p2']; h = g['f_h']; K = g['f_K']; call = g['f_call'].astype(bool)
F1p = g['F1']; satm = g['satm']; zp = np.log(K / F1p) / satm
ok_all = np.isfinite(p3) & np.isfinite(p2) & (act >= 1)
ok = ok_all & (g['U1'] > 0.3)
near = ok & (np.abs(zp) <= 1.5); wing = ok & (np.abs(zp) > 1.5) & (act >= 2)
R = {'n_test': int(ok.sum()), 'n_days': int(len(np.unique(g['f_fd0'][ok]))), 'rows': {}}
print('walk-forward test observations: %d (near %d, wings %d); test days %d' % (ok.sum(), near.sum(), wing.sum(), R['n_days']))
def stats(m):
    e2 = np.abs(p2 - act)[m]; e3 = np.abs(p3 - act)[m]
    return dict(n=int(m.sum()), v2_mae=float(e2.mean()), v2_med=float(np.median(e2)), v2_rel=float(np.median(e2 / act[m])), v3_mae=float(e3.mean()), v3_med=float(np.median(e3)), v3_rel=float(np.median(e3 / act[m])),
                v2_bias=float(np.median(((p2 - act) / act)[m])), v3_bias=float(np.median(((p3 - act) / act)[m])))
def line(nm, m, key=None):
    if m.sum() < 5: return '%-28s n=%d' % (nm, m.sum())
    s = stats(m)
    if key: R['rows'][key] = s
    return '%-28s n=%6d | v2 MAE %6.2f med %5.2f rel %5.1f%% | v3 MAE %6.2f med %5.2f rel %5.1f%% | MAE %+5.1f%%  bias v2 %+5.1f%% v3 %+5.1f%%' % (
        nm, s['n'], s['v2_mae'], s['v2_med'], 100 * s['v2_rel'], s['v3_mae'], s['v3_med'], 100 * s['v3_rel'], 100 * (s['v3_mae'] / s['v2_mae'] - 1), 100 * s['v2_bias'], 100 * s['v3_bias'])
print(line('ALL near-the-money', near, 'near')); print(line('ALL wings', wing, 'wing'))
for hh in sorted(np.unique(h)): print(line('near h=%d' % hh, near & (h == hh), 'near_h%d' % hh))
for hh in sorted(np.unique(h)): print(line('wing h=%d' % hh, wing & (h == hh), 'wing_h%d' % hh))
u = np.abs(g['u'])
for lo, hi in [(0, 0.25), (0.25, 0.5), (0.5, 1), (1, 2), (2, 9)]: print(line('near |move| %.2f-%.2f sd' % (lo, hi), near & (u >= lo) & (u < hi), 'near_u%.2f' % lo))
tte1 = (g['f_exp0'] - g['f_t1']) / 60.0
nr_all = ok_all & (np.abs(zp) <= 1.5)
for lo, hi in [(0, 0.5), (0.5, 1), (1, 3), (3, 6), (6, 24), (24, 72), (72, 300)]: print(line('near tte@t1 %.1f-%.1fh' % (lo, hi), nr_all & (tte1 >= lo) & (tte1 < hi), 'near_tte%.1f' % lo))
d1110 = q3.day_of(dt.date(2026, 11, 10)); t0 = g['f_t0']; t1 = g['f_t1']
day_s = (t0 >= d1110 * 1440 + 525) & (t1 <= d1110 * 1440 + 825); night_s = (t0 >= d1110 * 1440 + 900) & (t1 <= (d1110 + 1) * 1440 + 300)
cross = (t0 >= d1110 * 1440 + 525) & (t0 <= d1110 * 1440 + 825) & (t1 >= d1110 * 1440 + 900)
print('\n11/10 day session:'); print(line('  near', near & day_s, 'd1110_near')); print(line('  wings', wing & day_s, 'd1110_wing'))
print('11/10 night session:'); print(line('  near', near & night_s, 'n1110_near')); print(line('  wings', wing & night_s, 'n1110_wing'))
print('11/10 day -> night:'); print(line('  near', near & cross, 'x1110_near')); print(line('  wings', wing & cross, 'x1110_wing'))
lo, hi = interval(K, call, F1p, g['s1'], p3, g['sy'], g['sb'])
print('\ninterval calibration (target 80% inside P10-P90)')
R['cov'] = {}
def cov(nm, m, key=None):
    if m.sum() < 5: return
    c = dict(n=int(m.sum()), inside=float(np.mean((act[m] >= lo[m]) & (act[m] <= hi[m]))), below=float(np.mean(act[m] < lo[m])), above=float(np.mean(act[m] > hi[m])), half=float(np.median((hi - lo)[m] / 2)), half_rel=float(np.median(((hi - lo) / 2 / p3)[m])))
    if key: R['cov'][key] = c
    print('  %-28s n=%6d  inside %5.1f%%  below %5.1f%%  above %5.1f%%   median half-width %5.1f pts (%4.1f%% of price)' % (nm, c['n'], 100 * c['inside'], 100 * c['below'], 100 * c['above'], c['half'], 100 * c['half_rel']))
cov('all', ok, 'all'); cov('near', near, 'near'); cov('wings', wing, 'wing')
for hh in sorted(np.unique(h)): cov('h=%d' % hh, ok & (h == hh), 'h%d' % hh)
for a, b in [(0, 1), (1, 3), (3, 6), (6, 24), (24, 72), (72, 300)]: cov('tte@t1 %d-%dh' % (a, b), ok_all & (tte1 >= a) & (tte1 < b), 'tte%d' % a)
for a, b in [(0, 0.5), (0.5, 1), (1, 2), (2, 9)]: cov('|move| %.1f-%.1f sd' % (a, b), ok & (u >= a) & (u < b), 'u%.1f' % a)
cov('11/10 day', ok & day_s, 'd1110'); cov('11/10 night', ok & night_s, 'n1110')
if len(sys.argv) > 3: json.dump(R, open(sys.argv[3], 'w'))
