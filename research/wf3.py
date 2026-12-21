"""Walk-forward estimation and evaluation of the v3 model. Usage: wf3.py <bars3> <lib> [first_test_index]"""
import sys, json, numpy as np, pandas as pd
from scipy.optimize import nnls
sys.path.insert(0, sys.argv[2]); import q3, clock3, m3
B = sys.argv[1]; D = m3.Data(B); START = 10
O = D.O; S = D.S
i = np.arange(len(S)); s0s = S['s0'].to_numpy(); S['br1'] = (D.interp(i, 1.0 * s0s) - D.interp(i, -1.0 * s0s)) / (2.0 * s0s)
HS = [15, 30, 60, 120, 240, 480, 960, 1440, 2880]
P = D.pairs(HS); P['x'] = np.log(P['F1'] / P['F0']); P['u'] = P['x'] / P['s00']; P['br10'] = S['br1'].to_numpy()[P['i0']]
P['dF'] = P['F1'] - P['F0']; P['dTX'] = P['txr1'] - P['txr0']
P['hexp'] = np.clip(np.minimum(P['t1'], P['exp']) - np.maximum(P['t0'], P['exp'] - 285), 0, None) / 60.0     # hours of the horizon inside the expiry-day session
tdays = [int(d) for d in D.tdays] + [int(D.tdays[-1]) + 1]            # last entry: the night session of 11/10 belongs to trading day 11/11
CK = dict(gap_nd_mult=0.35, us_closed_units=6.0, kappa=1.25)

def a_of_h(par, h):
    """level-noise sd component by horizon (minutes): table interpolated in log-horizon, sqrt scaling below 15 minutes"""
    h = np.asarray(h, float); tab = np.array(par['a_tab']); lh = np.log(np.array(HS, float))
    v = np.interp(np.log(np.maximum(h, 15.0)), lh, tab)
    return v * np.sqrt(np.minimum(h, 15.0) / 15.0)

def fit(d=None):
    """parameters from information available before trading day d (None = everything)"""
    prof = clock3.profile(D.cyc, upto_day=d)
    ck = D.clock(prof, **CK)
    tr = P if d is None else P[(P['fd1'] < d)]
    U0 = ck.remaining(tr['t0'].to_numpy(), tr['exp'].to_numpy()); U1 = ck.remaining(tr['t1'].to_numpy(), tr['exp'].to_numpy())
    ok = (U1 > 0.05) & np.isfinite(tr['s01'].to_numpy()) & (tr['u'].abs().to_numpy() < 4)
    tr = tr[ok]; U0, U1 = U0[ok], U1[ok]
    y = (np.log(tr['s01'] / tr['s00']) - 0.5 * np.log(U1 / U0)).to_numpy(); u = tr['u'].to_numpy(); br = tr['br10'].to_numpy(); hmin = tr['h'].to_numpy()
    core = U1 > 0.3
    wt = 1.0 / np.sqrt(np.maximum(hmin, 15) / 60.0)
    Xf = np.column_stack([u, br * u, u * u]); X = Xf[core] * wt[core, None]; yw = y[core] * wt[core]
    beta = np.linalg.lstsq(X, yw, rcond=None)[0]
    for _ in range(3):                                   # Huber-type reweighting
        r = yw - X @ beta; sc = 1.4826 * np.median(np.abs(r - np.median(r))) + 1e-9; hw = np.minimum(1.0, 2.0 * sc / np.maximum(np.abs(r), 1e-12))
        beta = np.linalg.lstsq(X * hw[:, None], yw * hw, rcond=None)[0]
    res = y - Xf @ beta
    # level uncertainty: var = a(h)^2 + cL * L + cu * u^2   (non-negative least squares on clipped squared residuals)
    L = np.log(U0 / U1); r2 = np.minimum(res ** 2, np.quantile(res ** 2, 0.99))
    A = np.column_stack([(hmin == h).astype(float) for h in HS] + [L, u * u]); coef, _ = nnls(A, r2)
    a_tab = np.sqrt(np.maximum(coef[:len(HS)], 1e-6)); a_tab = np.maximum.accumulate(a_tab)       # monotone in horizon
    # forward elasticity to TX; mapping noise var = b0^2 + b1^2 * (hours + (bx^2-1) * hours inside the expiry-day session), relative to F
    bf = float(np.sum(tr['dF'] * tr['dTX']) / np.sum(tr['dTX'] ** 2))
    eb = ((tr['dF'] - bf * tr['dTX']) / tr['F0']).to_numpy(); hh = hmin / 60.0; hx = tr['hexp'].to_numpy()
    eb2 = np.minimum(eb ** 2, np.quantile(eb ** 2, 0.99)); nx = hx <= 0
    cb, _ = nnls(np.column_stack([np.ones(nx.sum()), hh[nx]]), eb2[nx]); cb = np.maximum(cb, [1e-9, 1e-10])
    ex = ~nx
    m = 1.0 + (np.mean(eb2[ex]) - cb[0] - cb[1] * np.mean(hh[ex])) / (cb[1] * np.mean(hx[ex])) if ex.sum() > 30 else 4.0
    par = dict(g1=float(beta[0]), gb=float(beta[1]), g2=float(beta[2]), eta=1.0, bf=bf, a_tab=[float(x) for x in a_tab], cL=float(coef[len(HS)]), cu=float(coef[len(HS) + 1]),
               b0=float(np.sqrt(cb[0])), b1=float(np.sqrt(cb[1])), bx2=float(np.clip(m, 1.0, 25.0)), ntrain=int(len(tr)))
    return prof, ck, par

def predict(f, par, ck):
    U0 = ck.remaining(f['t0'], f['exp0']); U1 = ck.remaining(f['t1'], f['exp0']); frac = np.clip(U1 / U0, 1e-9, None)
    F1 = f['F0'] + par['bf'] * (f['tx1'] - f['txr0'])
    u = np.clip(np.log(F1 / f['F0']) / f['s00'], -3, 3)
    s_atm1 = f['s00'] * np.sqrt(frac) * np.exp((par['g1'] + par['gb'] * f['br10']) * u + par['g2'] * u * u)
    s1 = s_atm1 * D.interp(f['i0'], np.log(f['K'] / F1) / (s_atm1 / f['s00']) ** par['eta']) / f['s00']
    sy = np.sqrt(a_of_h(par, f['h']) ** 2 + par['cL'] * np.log(1.0 / frac) + par['cu'] * u * u)
    hx = np.clip(np.minimum(f['t1'], f['exp0']) - np.maximum(f['t0'], f['exp0'] - 285), 0, None) / 60.0
    sb = np.sqrt(par['b0'] ** 2 + par['b1'] ** 2 * (f['h'] / 60.0 + (par['bx2'] - 1.0) * hx)) * f['F0']
    return dict(p=q3.black(F1, f['K'], s1, f['call']), s1=s1, satm=s_atm1, F1=F1, frac=frac, U1=U1, sy=sy, sb=sb, u=u)

def interval(K, call, F1, s1, p, sy, sb, q=1.2816, lam=1.0):
    up_v = q3.black(F1, K, s1 * np.exp(q * lam * sy), call) - p; dn_v = p - q3.black(F1, K, s1 * np.exp(-q * lam * sy), call)
    pu = q3.black(F1 + q * lam * sb, K, s1, call) - p; pd_ = q3.black(F1 - q * lam * sb, K, s1, call) - p
    up_b = np.maximum(np.maximum(pu, pd_), 0); dn_b = np.maximum(-np.minimum(pu, pd_), 0)
    nz = np.maximum(0.01 * p, 0.3)
    intr = np.where(call, np.maximum(F1 - K, 0), np.maximum(K - F1, 0)) * 0
    return np.maximum(p - np.sqrt(dn_v ** 2 + dn_b ** 2 + nz ** 2), intr), p + np.sqrt(up_v ** 2 + up_b ** 2 + nz ** 2)

if __name__ == '__main__':
    prof_all, ck_all, par_all = fit(None); f = m3.frame(D, ck_all); f['br10'] = S['br1'].to_numpy()[f['i0']]
    n = len(f['K']); keys = ('p', 's1', 'satm', 'F1', 'frac', 'U1', 'sy', 'sb', 'u'); out = {k: np.full(n, np.nan) for k in keys}; out['p2'] = np.full(n, np.nan)
    ck_v2 = D.clock(clock3.profile(D.cyc))                    # the v2 rule keeps a plain realised clock (full sample: favours v2)
    U0v = ck_v2.remaining(f['t0'], f['exp0']); U1v = ck_v2.remaining(f['t1'], f['exp0'])
    log = []
    for k in range(START, len(tdays)):
        d = tdays[k]; te = f['fd0'] == d
        if not te.any(): continue
        prof, ck, par = fit(d)
        ft = {kk: v[te] for kk, v in f.items()}; r = predict(ft, par, ck)
        for kk in keys: out[kk][te] = r[kk]
        fv = dict(ft); fv['U0'] = U0v[te]; fv['U1'] = U1v[te]; out['p2'][te] = m3.predict_v2(D, fv, 1.5)
        log.append(dict(day=q3.fmt(d * 1440)[:5], n=int(te.sum()), **{kk: (round(v, 4) if isinstance(v, float) else v) for kk, v in par.items() if kk != 'a_tab'}, a15=round(par['a_tab'][0], 3), a240=round(par['a_tab'][4], 3), a1440=round(par['a_tab'][7], 3)))
    L = pd.DataFrame(log); print(L.to_string())
    np.savez_compressed(B + '/wf3.npz', **out, **{('f_' + k): v for k, v in f.items()})
    json.dump(dict(par=par_all, prof=prof_all, CK=CK, HS=HS), open(B + '/final3.json', 'w'))
    print('FINAL (all data):', json.dumps({k: (round(v, 5) if isinstance(v, float) else v) for k, v in par_all.items() if k != 'a_tab'}), 'a_tab', [round(x, 4) for x in par_all['a_tab']])
