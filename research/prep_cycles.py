import sys, json, numpy as np, pandas as pd
sys.path.insert(0, sys.argv[2]); import q3, clock3
B = sys.argv[1]; z = np.load(B + '/obs3.npz', allow_pickle=True); tk = pd.read_pickle(B + '/tx_ticks.pkl')
cal = q3.Cal(z['tdays'].tolist(), int(z['tdays'][-1])); cyc = clock3.build_cycles(tk, cal); pd.to_pickle(cyc, B + '/cycles.pkl')
prof = clock3.profile(cyc); json.dump(prof, open(B + '/clock3_all.json', 'w')); print('cycles', len(cyc), 'used', prof['ndays'], 'gap_nd %.3f gap_dn %.3f long %.4f (n=%d)' % (prof['gap_nd'], prof['gap_dn'], prof['long'], prof['n_long']))
