"""Interval multipliers v4: |move| x time-to-expiry table times a horizon factor. Fit on early test days, judged on later ones. Also tests the settlement-average share.
Usage: calib4.py <bars_all> <lib>"""
import sys, json, numpy as np
sys.path.insert(0, sys.argv[2]); import q3
from wf3 import interval
B = sys.argv[1]; z = np.load(B + '/wf3.npz'); g = {k: z[k] for k in z.files}
act = g['f_act']; p = g['p']; K = g['f_K']; call = g['f_call'].astype(bool); F1 = g['F1']; h = g['f_h']
lo, hi = interval(K, call, F1, g['s1'], p, g['sy'], g['sb'])
ok = np.isfinite(p) & (act >= 1) & (g['U1'] > 0.02)
score = np.where(act >= p, (act - p) / np.maximum(hi - p, 1e-9), (p - act) / np.maximum(p - lo, 1e-9))
u = np.abs(g['u']); tte1 = (g['f_exp0'] - g['f_t1']) / 60.0; zp = np.abs(np.log(K / F1) / g['satm'])
UB = [0.5, 1.0, 2.0]; TB = [1.0, 6.0]; HS = [15, 30, 60, 120, 240, 480, 960, 1440, 2880]
bu = np.digitize(u, UB); bt = np.digitize(tte1, TB); bh = np.searchsorted(HS, h); fd = g['f_fd0']; days = np.unique(fd[ok]); half = days[len(days) // 2]
def fit(m):
    T = np.full((4, 3), np.nan); mu = np.ones(len(HS))
    for it in range(4):
        for i in range(4):
            for j in range(3):
                s = m & (bu == i) & (bt == j)
                if s.sum() >= 150: T[i, j] = np.quantile(score[s] / mu[bh[s]], 0.8)
        for i in range(4):
            for j in range(3):
                if np.isnan(T[i, j]): row = T[i][~np.isnan(T[i])]; T[i, j] = row.max() if len(row) else np.nanmax(T)
        lam = T[bu, bt]
        for k in range(len(HS)):
            s = m & (bh == k)
            if s.sum() >= 300: mu[k] = np.quantile(score[s] / lam[s], 0.8)
    return T, mu
def cov(nm, m, lam, out=None):
    L = np.maximum(p - lam * (p - lo), 0); H = p + lam * (hi - p); c = float(np.mean((act[m] >= L[m]) & (act[m] <= H[m])))
    print('  %-24s n=%7d inside %5.1f%% below %5.1f%% above %5.1f%%  half-width %5.1f pts (%4.1f%%)' % (nm, m.sum(), 100 * c, 100 * np.mean(act[m] < L[m]), 100 * np.mean(act[m] > H[m]), np.median(((H - L) / 2)[m]), 100 * np.median(((H - L) / 2 / p)[m])))
    if out is not None: out[nm] = c
T1, mu1 = fit(ok & (fd < half)); te = ok & (fd >= half); lam = T1[bu, bt] * mu1[bh]; O = {}
print('fit on', (days < half).sum(), 'days, judged on', (days >= half).sum()); print(np.round(T1, 2)); print('horizon factor', dict(zip(HS, np.round(mu1, 2))))
cov('all', te, lam, O); cov('near', te & (zp <= 1.5), lam, O); cov('wings', te & (zp > 1.5), lam, O)
for hh in HS: cov('h=%d' % hh, te & (h == hh), lam, O)
for i, n in enumerate(['|u|<0.5', '0.5-1', '1-2', '2+']): cov(n, te & (bu == i), lam, O)
for j, n in enumerate(['tte<1h', '1-6h', '>6h']): cov(n, te & (bt == j), lam, O)
T, mu = fit(ok); print('FINAL table (all %d days)' % len(days)); print(np.round(T, 2)); print(dict(zip(HS, np.round(mu, 2))))
json.dump(dict(UB=UB, TB=TB, lam=T.tolist(), mu=mu.tolist(), HS=HS, oos=O, days_cal=int((days < half).sum()), days_oos=int((days >= half).sum()), n_oos=int(te.sum()), n_all=int(ok.sum())), open(B + '/lam4.json', 'w'))
# settlement-average share
N = g['f_exp0']; t0 = g['f_t0']; t1 = g['f_t1']; W = N - 30; i = t1 - t0; a = np.maximum(W, t0) - t0
acc = np.where(i > 0, (i * i - a * a) / (2.0 * np.maximum(i, 1)), 0); share = np.where(t1 <= W, 1.0, np.clip((acc + (N - t1)) / 30.0, 0, 1))
F1s = g['f_F0'] + (F1 - g['f_F0']) * share; m = np.isfinite(p) & (act >= 1) & (t1 > W)
pn = q3.black(F1s, K, g['s1'], call); zz = np.abs(np.log(K / F1) / g['satm'])
for nm, mm in [('all in last 30 min', m), ('near', m & (zz <= 1.5)), ('snapshot inside last 90 min', m & (t0 >= N - 90))]:
    if mm.sum() > 10: print('settlement window %-28s n=%5d  MAE without share %6.2f  with share %6.2f  median rel %5.1f%% -> %5.1f%%' % (nm, mm.sum(), np.abs(p - act)[mm].mean(), np.abs(pn - act)[mm].mean(), 100 * np.median((np.abs(p - act) / act)[mm]), 100 * np.median((np.abs(pn - act) / act)[mm])))
