"""Synchronized snapshots + observation table. Usage: obs3.py <bars3_dir> <out_npz> <lib_dir>"""
import sys, time, numpy as np, pandas as pd
sys.path.insert(0, sys.argv[3]); import q3
B, OUT = sys.argv[1:3]
ob = pd.concat([pd.read_pickle(B + '/opt_bars.pkl'), pd.read_pickle(B + '/opt_far.pkl')], ignore_index=True); ob = ob[ob['exp'].isin(['202612', '202701'])].drop_duplicates(['exp', 'strike', 'cp', 'minute'], keep='last'); tk = pd.read_pickle(B + '/tx_ticks.pkl')
mod = ob['minute'] % 1440
import json; TD = json.load(open('/home/claude/data/work5/tdays.json'))
tdays = TD
cal = q3.Cal(tdays, tdays[-1]); txl = q3.TxLookup(tk, cal)
print('trading days', len(tdays), 'first', q3.fmt(tdays[0] * 1440), 'last', q3.fmt(tdays[-1] * 1440))
codes = ['202612', '202701']
H = [15, 60, 240, 480, 960, 1440, 2880]
S = dict(t=[], sid=[], F=[], txr=[], s0=[], b=[], n=[], xlo=[], xhi=[], grid=[])
O = dict(sid=[], i0=[], i1=[], h=[], t1=[], K=[], call=[], act=[], tx1=[], own0=[], qty=[])
t_start = time.time(); exps = []
for sid, code in enumerate(codes):
    ser = q3.Series(ob, code, cal, txl, 42); exps.append(ser.exp_min)
    bym = {m: g for m, g in ser.g.groupby('minute')}
    idx = {}
    for t in range(max(ser.m_lo, ser.exp_min - 40 * 1440), min(ser.m_hi, ser.exp_min - 7 * 1440)):
        if t % 15 or not cal.tradable(t): continue
        sn = ser.snap(t, 45)
        if sn is None: continue
        idx[t] = (len(S['t']), sn)
        for k in ('t', 'F', 'txr', 's0', 'b', 'n', 'xlo', 'xhi'): S[k].append(sn[k])
        S['sid'].append(sid); S['grid'].append(sn['grid'].astype(np.float32))
    nobs = 0
    for t0, (i0, sn) in idx.items():
        if t0 % 30 != 15: continue
        kpos = {int(k): j for j, k in enumerate(sn['K'])}
        for h in H:
            t1 = t0 + h
            if t1 >= ser.exp_min or t1 not in bym or sn['front'] != txl.front(t1): continue
            g = bym[t1]; g = g[np.isfinite(g['txat'])]
            if not len(g): continue
            K = g['strike'].to_numpy(float); call = (g['cp'] == 'C').to_numpy()
            F1 = g['txat'].to_numpy() - (sn['txr'] - sn['F'])
            keep = np.abs(np.log(K / F1)) <= 4.5 * sn['s0']
            if not keep.any(): continue
            K, call, g = K[keep], call[keep], g[keep]
            own = np.array([(sn['ca'] if c else sn['pa'])[kpos[int(k)]] if int(k) in kpos else np.nan for k, c in zip(K, call)])
            n = len(K); nobs += n
            O['sid'] += [sid] * n; O['i0'] += [i0] * n; O['i1'] += [idx[t1][0] if t1 in idx else -1] * n; O['h'] += [h] * n; O['t1'] += [t1] * n
            O['K'] += K.tolist(); O['call'] += call.tolist(); O['act'] += g['last'].tolist(); O['tx1'] += g['txat'].tolist(); O['own0'] += own.tolist(); O['qty'] += g['qty'].tolist()
    print('%-9s exp %s  snaps %4d  obs %7d  [%.0fs]' % (code, q3.fmt(ser.exp_min), len(idx), nobs, time.time() - t_start), flush=True)
out = {('s_' + k): np.array(v) for k, v in S.items()}; out.update({('o_' + k): np.array(v) for k, v in O.items()})
out['codes'] = np.array(codes); out['exps'] = np.array(exps); out['tdays'] = np.array(tdays); out['XG'] = q3.XG
np.savez_compressed(OUT, **out); print('snapshots', len(S['t']), 'observations', len(O['K']))
