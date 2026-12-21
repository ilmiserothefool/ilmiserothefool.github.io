"""v3 research framework: data access, clocks, snapshot pairs, vectorised model evaluation."""
import sys, json, numpy as np, pandas as pd
import q3, clock3

class Data:
    def __init__(self, bars_dir):
        z = np.load(bars_dir + '/obs3.npz', allow_pickle=True)
        self.z = {k: z[k] for k in z.files}
        self.codes = list(self.z['codes']); self.exps = self.z['exps']; self.tdays = self.z['tdays']
        self.cal = q3.Cal(self.tdays.tolist(), int(self.tdays[-1]))
        self.cyc = pd.read_pickle(bars_dir + '/cycles.pkl')
        self.m_lo = int(self.tdays[0]) * 1440 - 3 * 1440; self.m_hi = int(self.exps.max()) + 3 * 1440
        self.XG = self.z['XG']; self.grid = self.z['s_grid'].astype(float)
        s = self.z
        self.S = pd.DataFrame({k[2:]: s[k] for k in s if k.startswith('s_') and k != 's_grid'})
        self.S['exp'] = self.exps[self.S['sid']]; self.S['basis'] = self.S['txr'] - self.S['F']
        self.O = pd.DataFrame({k[2:]: s[k] for k in s if k.startswith('o_')})
        # trading-day label (fdate): night session belongs to the next trading day
        self.S['fd'] = self.fdate(self.S['t'].to_numpy())
    def fdate(self, mins):
        mins = np.asarray(mins); d = mins // 1440; m = mins % 1440
        nxt = {}; td = [int(x) for x in self.tdays]
        out = np.where(m >= 900, -1, d)
        need = np.unique(d[m >= 900])
        for x in need:
            y = int(x) + 1
            while not self.cal.is_tday(y): y += 1
            nxt[int(x)] = y
        out = np.where(m >= 900, np.array([nxt.get(int(x), 0) for x in d]), d)
        # after-midnight night minutes on a non-trading calendar day (e.g. Saturday 00:00-05:00) belong to the next trading day
        fix = (m < 525) & ~np.array([self.cal.is_tday(int(x)) for x in d])
        if fix.any():
            for i in np.where(fix)[0]:
                y = int(d[i])
                while not self.cal.is_tday(y): y += 1
                out[i] = y
        return out
    def clock(self, prof, kappa=1.0, **kw):
        w = clock3.minute_weights(prof, self.cal, self.m_lo, self.m_hi, **kw)
        return clock3.Clock(w, self.m_lo, kappa=kappa)
    def interp(self, i0, x):
        """smile of snapshot i0 at log-moneyness x (vectorised over observations)"""
        g = self.grid; XG = self.XG
        bad = ~np.isfinite(x); x = np.where(bad, 0.0, x)
        pos = np.clip((x - XG[0]) / 0.001, 0, len(XG) - 1 - 1e-9); j = np.floor(pos).astype(int); w = pos - j
        return np.where(bad, np.nan, g[i0, j] * (1 - w) + g[i0, j + 1] * w)
    def pairs(self, H=(15, 30, 60, 120, 240, 480, 960, 1440, 2880)):
        S = self.S; rows = []
        key = {(int(a), int(b)): i for i, (a, b) in enumerate(zip(S['sid'], S['t']))}
        for i, (sid, t) in enumerate(zip(S['sid'], S['t'])):
            for h in H:
                j = key.get((int(sid), int(t) + h))
                if j is not None: rows.append((i, j, h))
        P = pd.DataFrame(rows, columns=['i0', 'i1', 'h'])
        for c in ('t', 'F', 'txr', 's0', 'b', 'basis', 'fd'):
            P[c + '0'] = S[c].to_numpy()[P['i0']]; P[c + '1'] = S[c].to_numpy()[P['i1']]
        P['sid'] = S['sid'].to_numpy()[P['i0']]; P['exp'] = S['exp'].to_numpy()[P['i0']]
        return P

# ---------------------------------------------------------------- model evaluation
def frame(D, ck):
    """per-observation inputs (everything known at t0 plus outcome)"""
    O = D.O; S = D.S; i0 = O['i0'].to_numpy(); i1 = O['i1'].to_numpy()
    f = dict(i0=i0, i1=i1, h=O['h'].to_numpy(), t1=O['t1'].to_numpy(), K=O['K'].to_numpy(), call=O['call'].to_numpy().astype(bool), act=O['act'].to_numpy(),
             tx1=O['tx1'].to_numpy(), own0=O['own0'].to_numpy(), sid=O['sid'].to_numpy())
    for c in ('t', 'F', 'txr', 's0', 'b', 'basis', 'exp', 'fd', 'xlo', 'xhi'): f[c + '0'] = S[c].to_numpy()[i0]
    has1 = i1 >= 0; j = np.where(has1, i1, 0)
    for c in ('F', 's0', 'b', 'basis', 'txr'): f[c + '1a'] = np.where(has1, S[c].to_numpy()[j], np.nan)
    f['U0'] = ck.units(f['t0'], f['exp0'], f['exp0']); f['U1'] = ck.units(f['t1'], f['exp0'], f['exp0'])
    f['fd1'] = D.fdate(f['t1'])
    return f

def shape_lookup(D, f, F1, s_atm1, rho, eta):
    """smile shape transported from t0: returns s1(K)/s_atm1"""
    s0 = f['s00']; x01 = np.log(F1 / f['F0'])
    scale = (s_atm1 / s0) ** eta
    xi = (np.log(f['K'] / F1)) * (1.0 / scale) + (1 - rho) * x01            # log-moneyness coordinate on the t0 smile
    xa = (1 - rho) * x01
    return D.interp(f['i0'], xi) / D.interp(f['i0'], xa)

def predict(D, f, par, F1=None, s_atm1=None):
    """par: dict(g1, g2, rho, eta, lam, basis='rw'). Optional overrides F1 / s_atm1 give the 'perfect information' variants."""
    if F1 is None: F1 = f['tx1'] - f['basis0']
    frac = np.clip(f['U1'] / f['U0'], 1e-9, None)
    if s_atm1 is None:
        u = np.log(F1 / f['F0']) / f['s00']
        uc = np.clip(u, -par.get('ucap', 3.0), par.get('ucap', 3.0))
        s_atm1 = f['s00'] * np.sqrt(frac) * np.exp(par['g1'] * uc + par['g2'] * uc * uc)
    sh = shape_lookup(D, f, F1, s_atm1, par['rho'], par['eta'])
    s1 = s_atm1 * sh
    return q3.black(F1, f['K'], s1, f['call']), s1, s_atm1

def predict_v2(D, f, R=1.5, F1=None):
    if F1 is None: F1 = f['tx1'] - f['basis0']
    frac = np.clip(f['U1'] / f['U0'], 1e-9, None)
    sh = D.interp(f['i0'], np.log(f['K'] / f['F0']))
    s2 = np.maximum(sh + (R - 1) * f['b0'] * np.log(F1 / f['F0']), 0.25 * sh) * np.sqrt(frac)
    return q3.black(F1, f['K'], s2, f['call'])
