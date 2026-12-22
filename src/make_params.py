"""Page parameters from the research outputs. Usage: make_params.py <bars_dir> <holidays.json> <out params.json>"""
import sys, json
B, hol, out = sys.argv[1:4]; fin = json.load(open(B + '/final3.json')); lam = json.load(open(B + '/lam4.json')); v4 = json.load(open(B + '/v4.json')); par = fin['par']; prof = fin['prof']; CK = fin['CK']
P = dict(g1=round(par['g1'], 5), gb=round(par['gb'], 4), g2=round(par['g2'], 5), bf=round(par['bf'], 4), kappa=CK['kappa'], gapNdMult=CK['gap_nd_mult'], usClosedUnits=CK['us_closed_units'],
         HS=fin['HS'], aTab=[round(x, 4) for x in par['a_tab']], cL=round(par['cL'], 5), cu=round(par['cu'], 5), b0=round(par['b0'], 6), b1=round(par['b1'], 6), bx2=round(par['bx2'], 3),
         UB=lam['UB'], TB=lam['TB'], lam=[[round(x, 2) for x in r] for r in lam['lam']], mu=[round(x, 3) for x in lam['mu']],
         rk=v4['KS'], rv=[round(x, 4) for x in v4['rhythm']], fade=[round(x, 4) for x in v4['fade']], tilt=[round(x, 4) for x in v4['tilt']], floor=v4['floor'], gap=[round(x, 4) for x in v4['gap']])
CLOCK = dict(bins={k: round(v, 4) for k, v in prof['bins'].items()}, gap_nd=round(prof['gap_nd'], 4), gap_dn=round(prof['gap_dn'], 4), long=round(prof['long'], 4), holidays=json.load(open(hol)))
json.dump(dict(P=P, CLOCK=CLOCK), open(out, 'w'), separators=(',', ':')); print(json.dumps(P)); print({k: v for k, v in CLOCK.items() if k != 'bins'})
