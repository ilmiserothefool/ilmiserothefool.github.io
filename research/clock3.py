"""Variance clock v3: per-cycle standardised shares (Taylor-Xu style), holiday-aware.
import: cycles = build_cycles(tx_ticks, cal); prof = profile(cycles, upto_day=None); w = minute_weights(prof, cal, m_lo, m_hi)"""
import numpy as np, pandas as pd

DAY_BINS = [(525, 540)] + [(a, a + 15) for a in range(540, 825, 15)]                     # 08:45-13:45 in 15-minute bins
NIGHT_BINS = [(a, a + 30) for a in range(900, 1440, 30)] + [(a, a + 30) for a in range(0, 300, 30)]   # 15:00-05:00 in 30-minute bins

def build_cycles(ticks, cal):
    """one record per trading day D: squared 5-min log returns by bin for the night session before D and the day session of D, plus gap returns"""
    out = []
    prev_close = None   # (minute, price) of previous day-session close
    tdays = [int(d) for d in cal.tdays]
    code_exp = {}
    for code, g in ticks.groupby('exp'):
        code_exp[code] = (g['tsec'].to_numpy(), g['price'].to_numpy())
    from q3 import rule_date, day_of
    exp_day = {c: None for c in code_exp}
    for c in code_exp:
        d = day_of(rule_date(c))
        while not cal.is_tday(d): d += 1
        exp_day[c] = d
    def px_at(code, tsec):
        ts, px = code_exp[code]; i = np.searchsorted(ts, tsec, 'right') - 1
        return np.where(i >= 0, px[np.clip(i, 0, len(ts) - 1)], np.nan), np.where(i >= 0, ts[np.clip(i, 0, len(ts) - 1)], -10**12)
    for k, D in enumerate(tdays):
        code = min((c for c in code_exp if exp_day[c] >= D), key=lambda c: exp_day[c])
        pD = tdays[k - 1] if k > 0 else None
        rec = {'day': D, 'bins': {}, 'code': code}
        # night session before D: starts 15:00 on the previous trading day, ends 05:00 the next calendar day
        if pD is not None:
            n0 = pD * 1440 + 900; marks = np.arange(n0, n0 + 840 + 1, 5)          # 15:00 ... 05:00
            p, age = px_at(code, marks * 60 - 1); ok = (marks * 60 - 1 - age) <= 600
            p0, a0 = px_at(code, np.array([n0 * 60 + 30])); p[0] = p0[0]            # opening print ~ first 30 s
            ok[0] = a0[0] >= n0 * 60 - 1
            lr = np.diff(np.log(p)); good = ok[1:] & ok[:-1]
            rec['est'] = not us_dst(pD)
            for (a, b) in NIGHT_BINS:
                mm = marks[:-1] % 1440; sel = (mm >= a) & (mm < b)
                if good[sel].all() and sel.sum() == (b - a) // 5: rec['bins'][('N', a, b)] = float((lr[sel] ** 2).sum())
            rec['night_open'] = float(p[0]); rec['night_close'] = float(p[-1]); rec['night_end_min'] = n0 + 840
            ts, px = code_exp[code]; i0 = np.searchsorted(ts, n0 * 60, 'left'); rec['night_first'] = float(px[min(i0, len(px) - 1)])
        d0 = D * 1440 + 525; marks = np.arange(d0, d0 + 300 + 1, 5)
        p, age = px_at(code, marks * 60 - 1); ok = (marks * 60 - 1 - age) <= 600
        ts, px = code_exp[code]; i0 = np.searchsorted(ts, d0 * 60, 'left')
        if i0 >= len(ts) or ts[i0] > d0 * 60 + 120: out.append(rec); prev_close = None; continue
        day_first = float(px[i0]); p[0] = day_first
        lr = np.diff(np.log(p)); good = ok[1:]
        for (a, b) in DAY_BINS:
            mm = marks[:-1] % 1440; sel = (mm >= a) & (mm < b)
            if good[sel].all(): rec['bins'][('D', a, b)] = float((lr[sel] ** 2).sum())
        rec['day_first'] = day_first; rec['day_close'] = float(p[-1])
        if 'night_close' in rec:
            gap_min = d0 - rec['night_end_min']
            rec['gap_nd'] = (float(np.log(day_first / rec['night_close'])) ** 2, gap_min)
        if prev_close is not None and 'night_first' in rec and prev_close[2] == code:
            rec['gap_dn'] = (float(np.log(rec['night_first'] / prev_close[1])) ** 2, 75)
        prev_close = (d0 + 300, rec['day_close'], code)
        out.append(rec)
    return out

def us_dst(day):
    """US daylight time in effect on this calendar day (day number since 1970-01-01)"""
    import datetime as dt
    d = dt.date(1970, 1, 1) + dt.timedelta(days=int(day)); y = d.year
    mar = [x for x in range(1, 32) if dt.date(y, 3, x).weekday() == 6][1]; nov = [x for x in range(1, 31) if dt.date(y, 11, x).weekday() == 6][0]
    return dt.date(y, 3, mar) <= d < dt.date(y, 11, nov)

def align(a, b, est):
    """night bin in Taipei minutes -> bin of the US-summer-time-aligned profile (None = not used)"""
    if not est: return (a, b)
    if 900 <= a < 1080: return (a, b)                 # 15:00-18:00 Asia/Europe hours, keep Taipei time
    if 1080 <= a < 1140: return None                  # 18:00-19:00 has no summer-time counterpart
    return ((a - 60) % 1440, (b - 60) % 1440 or 1440)

def profile(cycles, upto_day=None, min_days=8, shrink_long=None):
    """weights per minute relative to an average day-session minute; each cycle is standardised by its own day-session variance"""
    use = [c for c in cycles if (upto_day is None or c['day'] < upto_day) and sum(1 for k in c['bins'] if k[0] == 'D') == len(DAY_BINS)]
    if len(use) < min_days: return None
    acc = {}; g_short, g_dn, g_long = [], [], []
    for c in use:
        vday = sum(v for k, v in c['bins'].items() if k[0] == 'D') / 300.0        # per-minute variance of this day session
        if not vday > 0: continue
        for k, v in c['bins'].items():
            kk = k
            if k[0] == 'N':
                al = align(k[1], k[2], c.get('est', False))
                if al is None: continue
                kk = ('N', al[0], al[1])
            acc.setdefault(kk, []).append(v / ((k[2] - k[1]) * vday))
        if 'gap_nd' in c:
            r2, mins = c['gap_nd']
            (g_short if mins <= 230 else g_long).append((r2 / vday, mins))
        if 'gap_dn' in c: g_dn.append(c['gap_dn'][0] / (75 * vday))
    w = {k: float(np.mean(v)) for k, v in acc.items()}
    prof = {'bins': {('%s,%d,%d' % k): w[k] for k in w}, 'ndays': len(use)}
    prof['gap_nd'] = float(np.mean([r for r, m in g_short]) / 225.0) if g_short else 0.15
    prof['gap_dn'] = float(np.mean(g_dn)) if g_dn else 0.15
    # long closures: subtract the ordinary 225-minute gap part, the rest is spread over the extra closed minutes
    if g_long:
        extra = [(r - prof['gap_nd'] * 225.0, m - 225.0) for r, m in g_long]
        prof['long'] = float(max(sum(e for e, m in extra) / sum(m for e, m in extra), 0.0)); prof['n_long'] = len(g_long)
    else: prof['long'] = 0.05; prof['n_long'] = 0
    return prof

def minute_weights(prof, cal, m_lo, m_hi, night_mult=1.0, gap_mult=1.0, long_w=None, gap_nd_mult=1.0, us_closed_units=0.0):
    mins = np.arange(m_lo, m_hi); st = cal.state(mins); mod = mins % 1440
    w = np.zeros(len(mins))
    dayw = np.zeros(1440); nightw = np.zeros(1440)
    for key, v in prof['bins'].items():
        s, a, b = key.split(','); a, b = int(a), int(b)
        (dayw if s == 'D' else nightw)[a:b] = v
    w[st == 1] = dayw[mod[st == 1]]
    n = st == 2
    sess_day = np.where(mod >= 900, mins // 1440, mins // 1440 - 1)          # calendar day on which this night session opened
    ud = np.unique(sess_day[n]); est_l = {int(d): (not us_dst(int(d))) for d in ud}
    est = np.zeros(len(mins), bool); est[n] = [est_l[int(d)] for d in sess_day[n]]
    mm = mod.copy(); sh = n & est & ((mod >= 1140) | (mod < 300)); mm[sh] = (mod[sh] - 60) % 1440
    q = n & est & (mod >= 1080) & (mod < 1140); mm[q] = 1070
    w[n] = nightw[mm[n]] * night_mult
    g = (st == 3); w[g & (mod >= 825) & (mod < 900)] = prof['gap_dn'] * gap_mult; w[g & (mod >= 300) & (mod < 525)] = prof['gap_nd'] * gap_mult * gap_nd_mult
    w[st == 0] = prof['long'] if long_w is None else long_w
    if us_closed_units > 0:
        # a US cash session that falls inside a long closure (Taiwan holiday on a US trading day) carries its own variance
        c = st == 0; days = mins // 1440
        dst = np.zeros(len(mins), bool); ud = np.unique(days[c]) if c.any() else []
        lut = {int(d): us_dst(int(d)) for d in ud}
        dst[c] = [lut[int(d)] for d in days[c]]
        et = mins - np.where(dst, 720, 780); et_day = et // 1440; et_mod = et % 1440
        us_open = c & ((et_day + 3) % 7 < 5) & (et_mod >= 570) & (et_mod < 960)
        w[us_open] += us_closed_units * 60.0 / 390.0
    # minutes between 05:00 and 08:45 before a trading day that follows a long closure belong to the closure (state 0) already
    return w

class Clock:
    """remaining variance units to expiry. The 30-minute settlement-averaging window counts one third (and shrinks with the cube of the
    time left once inside it); the final hour before expiry carries a premium kappa (measured from option prices)."""
    def __init__(self, w, m_lo, kappa=1.0, avg_len=30):
        self.m_lo = m_lo; self.cum = np.concatenate([[0.0], np.cumsum(w / 60.0)]); self.kappa = kappa; self.L = avg_len
    def _c(self, m): return self.cum[np.clip(np.asarray(m) - self.m_lo, 0, len(self.cum) - 1)]
    def _rem(self, t, exp):
        t = np.minimum(t, exp); L = self.L; ws = exp - L
        pre = np.where(t < ws, self._c(ws) - self._c(np.minimum(t, ws)), 0.0)
        tin = np.maximum(t, ws); r = (exp - tin) / float(L)
        win = (1.0 / 3.0) * r * r * (self._c(exp) - self._c(tin))
        return pre + win
    def remaining(self, t, exp):
        t = np.asarray(t); exp = np.asarray(exp)
        u = self._rem(t, exp)
        if self.kappa != 1.0: u = u + (self.kappa - 1.0) * self._rem(np.maximum(t, exp - 60), exp)
        return u
    def units(self, a, b, exp_min):
        return self.remaining(a, exp_min) - self.remaining(b, exp_min)
