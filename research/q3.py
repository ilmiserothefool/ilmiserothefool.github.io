"""v3 shared research library: calendar, TX as-of lookup, synchronized snapshots."""
import numpy as np, pandas as pd, datetime as dt, calendar
from scipy.special import ndtr

EPOCH = dt.date(1970, 1, 1)
def day_of(d): return (d - EPOCH).days
def fmt(m):
    d = EPOCH + dt.timedelta(days=int(m // 1440)); mod = int(m % 1440)
    return '%02d/%02d %02d:%02d' % (d.month, d.day, mod // 60, mod % 60)
def rule_date(code):
    y, m = int(code[:4]), int(code[4:6]); tail = code[6:]
    wd, n = (2, 3) if tail == '' else ((2, int(tail[1])) if tail[0] == 'W' else (4, int(tail[1])))
    days = [d for d in range(1, calendar.monthrange(y, m)[1] + 1) if dt.date(y, m, d).weekday() == wd]
    return dt.date(y, m, days[n - 1])

class Cal:
    """trading calendar inferred from the data: tdays = calendar day numbers that had a day session"""
    def __init__(self, tdays, last_known):
        self.tdays = np.array(sorted(tdays)); self.set = set(int(x) for x in self.tdays); self.last = last_known
    def is_tday(self, d):
        d = int(d)
        if d <= self.last: return d in self.set
        return (d + 3) % 7 < 5           # beyond the data: weekdays (no holiday knowledge)
    def expiry_min(self, code):
        d = day_of(rule_date(code))
        while not self.is_tday(d): d += 1
        return d * 1440 + 810
    def tradable(self, t):
        d, m = t // 1440, t % 1440
        if 525 <= m <= 825 or m >= 900: return self.is_tday(d)
        if m <= 300:                      # after midnight: belongs to the night session opened on the previous trading day
            return self.is_tday(d - 1)
        return False
    def state(self, mins):
        """vector: 0 closed-long (weekend/holiday), 1 day session, 2 night session, 3 short gap on a trading day"""
        mins = np.asarray(mins); d = mins // 1440; m = mins % 1440
        td = np.array([self.is_tday(x) for x in np.unique(d)]); lut = dict(zip(np.unique(d).tolist(), td.tolist()))
        isT = np.array([lut[int(x)] for x in d]); prevT = np.array([self.is_tday(int(x) - 1) for x in d])
        st = np.zeros(len(mins), int)
        st[isT & (m >= 525) & (m < 825)] = 1
        st[isT & (m >= 900)] = 2
        st[prevT & (m < 300)] = 2
        st[isT & (m >= 825) & (m < 900)] = 3
        st[isT & prevT & (m >= 300) & (m < 525)] = 3
        return st

def black(F, K, s, is_call):
    s = np.maximum(s, 1e-12)
    d1 = (np.log(F / K) + 0.5 * s * s) / s; d2 = d1 - s
    c = F * ndtr(d1) - K * ndtr(d2); p = K * ndtr(-d2) - F * ndtr(-d1)
    return np.where(is_call, c, p)
def implied_s(price, F, K, is_call):
    price, F, K = np.broadcast_arrays(np.asarray(price, float), np.asarray(F, float), np.asarray(K, float)); is_call = np.broadcast_to(is_call, K.shape)
    intr = np.where(is_call, np.maximum(F - K, 0), np.maximum(K - F, 0))
    ok = price > intr + 1e-9
    lo = np.full(K.shape, 1e-7); hi = np.full(K.shape, 5.0)
    for _ in range(60):
        mid = 0.5 * (lo + hi); v = black(F, K, mid, is_call); up = v < price
        lo = np.where(up, mid, lo); hi = np.where(up, hi, mid)
    s = 0.5 * (lo + hi); s = np.where(ok & (s < 4.9), s, np.nan)
    return s

class TxLookup:
    def __init__(self, ticks, cal):
        self.c = {}
        for code, g in ticks.groupby('exp'):
            self.c[code] = (g['tsec'].to_numpy(), g['price'].to_numpy())
        self.codes = sorted(self.c); self.exp = {c: cal.expiry_min(c) for c in self.codes}
    def front(self, minute):
        for c in self.codes:
            if self.exp[c] > minute: return c
        return None
    def asof(self, code, tsec, maxage=120):
        ts, px = self.c[code]; tsec = np.asarray(tsec)
        i = np.searchsorted(ts, tsec, 'right') - 1; ok = i >= 0; i = np.clip(i, 0, len(ts) - 1)
        out = np.where(ok & (tsec - ts[i] <= maxage), px[i], np.nan)
        return out

class Smile:
    """OTM time values -> total vols -> local-linear Gaussian smoothing in log-moneyness (same recipe as the page)"""
    def __init__(self, K, c, p, F0):
        self.F0 = F0
        dK = np.min(np.diff(K)) if len(K) > 1 else 50.0
        tvc = c - np.maximum(F0 - K, 0); tvp = p - np.maximum(K - F0, 0)
        atm = np.abs(K - F0) <= dK / 2
        tv = np.where(K < F0, np.where(np.isnan(tvp), tvc, tvp), np.where(np.isnan(tvc), tvp, tvc))
        if atm.any():
            with np.errstate(all='ignore'): tv = np.where(atm, np.nanmean(np.vstack([tvc, tvp]), axis=0), tv)
        ok = ~np.isnan(tv) & (tv > 0)
        K, tv = K[ok], tv[ok]
        s = implied_s(tv, F0, K, K >= F0) if len(K) else np.array([]); ok = ~np.isnan(s)
        self.Kp = K[ok]; self.x = np.log(K[ok] / F0); self.s = s[ok]; self.valid = len(self.x) >= 6 and self.x[0] < 0 < self.x[-1]
        if not self.valid: return
        self.h = 2.5 * float(np.median(np.diff(self.x)))
        v, b = self.ll(np.array([0.0])); self.s0, self.b = float(v[0]), float(b[0])
        if not (self.s0 > 0): self.valid = False
    def ll(self, xq):
        xq = np.clip(xq, self.x[0], self.x[-1])
        d = self.x[None, :] - xq[:, None]; w = np.exp(-0.5 * (d / self.h) ** 2)
        S0 = w.sum(1); S1 = (w * d).sum(1); S2 = (w * d * d).sum(1); T0 = (w * self.s).sum(1); T1 = (w * d * self.s).sum(1)
        den = S0 * S2 - S1 * S1
        den = np.where(np.abs(den) > 1e-30, den, np.nan)
        val = np.where(np.isnan(den), T0 / S0, (S2 * T0 - S1 * T1) / den); slope = np.where(np.isnan(den), 0.0, (S0 * T1 - S1 * T0) / den)
        return val, slope
    def s_hat(self, K): return self.ll(np.log(np.asarray(K, float) / self.F0))[0]

XG = np.round(np.arange(-0.35, 0.3501, 0.001), 3)

class Series:
    """one option series: per-minute last trades with the TX price at the second of each trade"""
    def __init__(self, bars, code, cal, txl, days_back=7):
        g = bars[bars['exp'] == code]
        self.code = code; self.exp_min = cal.expiry_min(code); self.txl = txl; self.cal = cal
        self.m_lo = self.exp_min - days_back * 1440 - 810; self.m_hi = min(self.exp_min, int(g['minute'].max()) + 1)
        g = g[(g['minute'] >= self.m_lo) & (g['minute'] < self.m_hi)].copy()
        fr = np.array([txl.front(int(m)) for m in np.unique(g['minute'])]); lut = dict(zip(np.unique(g['minute']).tolist(), fr.tolist()))
        g['front'] = g['minute'].map(lut); g['txat'] = np.nan
        for c, gg in g.groupby('front'):
            g.loc[gg.index, 'txat'] = txl.asof(c, gg['minute'].to_numpy() * 60 + gg['lsec'].to_numpy(), 120)
        self.g = g
        self.K = np.array(sorted(g['strike'].unique()), float); idx = pd.RangeIndex(self.m_lo, self.m_hi)
        def piv(cp, col):
            x = g[g['cp'] == cp].pivot(index='minute', columns='strike', values=col)
            return x.reindex(index=idx, columns=self.K.astype(int))
        self.raw = {(cp, col): piv(cp, col) for cp in 'CP' for col in ('last', 'txat')}
        self.ff = {}
    def filled(self, L):
        if L not in self.ff:
            self.ff[L] = {k: v.ffill(limit=L - 1).to_numpy() for k, v in self.raw.items()}
        return self.ff[L]
    def snap(self, t, L=None):
        """synchronized snapshot at the end of minute t; returns dict or None"""
        if t < self.m_lo or t >= self.m_hi: return None
        if L is None: L = 3 if self.exp_min - t <= 1440 else 10
        f = self.filled(L); i = t - self.m_lo
        c, p, cx, px = f[('C', 'last')][i], f[('P', 'last')][i], f[('C', 'txat')][i], f[('P', 'txat')][i]
        front = self.txl.front(t)
        if front is None: return None
        txr = float(self.txl.asof(front, np.array([t * 60 + 59]), 180)[0])
        if not np.isfinite(txr): return None
        c = np.where(np.isnan(cx), np.nan, c); p = np.where(np.isnan(px), np.nan, p)
        K = self.K
        def fwd(ca, pa):
            both = ~np.isnan(ca) & ~np.isnan(pa)
            if both.sum() < 4: return None
            ff = K[both] + ca[both] - pa[both]; F = np.median(ff)
            near = np.abs(K[both] - F) <= max(0.02 * F, 400)
            return float(np.median(ff[near])) if near.sum() >= 4 else float(F)
        ca, pa = c + 0.5 * (txr - cx), p - 0.5 * (txr - px)          # pass 0: |delta| = 0.5 everywhere
        F = fwd(ca, pa)
        if F is None: return None
        sm = Smile(K, ca, pa, F)
        if not sm.valid: return None
        for _ in range(2):                                             # refine deltas from the fitted smile
            s = sm.s_hat(K); d1 = (np.log(F / K) + 0.5 * s * s) / s; dc = ndtr(d1)
            ca = np.maximum(c + dc * (txr - cx), 0.05); pa = np.maximum(p + (dc - 1) * (txr - px), 0.05)
            F2 = fwd(ca, pa)
            if F2 is None: return None
            sm2 = Smile(K, ca, pa, F2)
            if not sm2.valid: return None
            F, sm = F2, sm2
        grid = sm.ll(XG)[0]
        return dict(t=t, code=self.code, exp=self.exp_min, F=F, txr=txr, basis=txr - F, s0=sm.s0, b=sm.b, n=len(sm.x), xlo=float(sm.x[0]), xhi=float(sm.x[-1]),
                    grid=grid, K=K, ca=ca, pa=pa, front=front, sm=sm)
