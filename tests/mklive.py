"""Turn a recording of the push channel into the cross-check input. Usage: mklive.py <rec.jsonl> <HH:MM:SS or end> <fetched ISO> <out.json>"""
import sys, json, re, time
rec, upto, fetched, out = sys.argv[1:5]; q = {}
for line in open(rec, encoding='utf-8'):
    t, m = json.loads(line); m = json.loads(m) if isinstance(m, str) else m
    if upto != 'end' and time.strftime('%H:%M:%S', time.gmtime(t + 28800)) > upto: break
    if m.get('type') == 'quote': q.setdefault(m['quote']['symbol'], {}).update(m['quote']['values'])
def num(v):
    try: x = float(v)
    except (TypeError, ValueError): return None
    return x if x > 0 and not re.match(r'^9{5,}(\.0+)?$', str(v)) else None
C = {}
for s, v in q.items():
    m = re.match(r'^(TX[1245OUVXYZ])(\d{5})([A-X])(\d)-[ON]$', s)
    if not m or not v.get('222'): continue
    mi = (ord(m[3]) - 65) % 12; e = v['222']; code = m[1] + str(mi) + m[4]; c = C.setdefault(code, dict(code=code, ts='%s-%s-%sT13:30' % (e[:4], e[4:6], e[6:8]), r={}))
    c['r'].setdefault(int(m[2]), {})['c' if m[3] < 'M' else 'p'] = [num(v.get('101')), num(v.get('102')), num(v.get('125'))]
fut = [q[s] for s in ('TXFA7-F', 'TXFA7-M') if s in q and num(q[s].get('125'))]; tx = float(max(fut, key=lambda v: (v.get('144', ''), v.get('143', '')))['125'])
D = dict(fetched=fetched, tx=tx, contracts=[dict(code=c['code'], ts=c['ts'], rows=[[k] + c['r'][k].get('c', [None] * 3) + c['r'][k].get('p', [None] * 3) for k in sorted(c['r'])]) for c in C.values() if len(c['r']) > 10])
json.dump(D, open(out, 'w')); print('tx', tx, [(c['code'], c['ts'], len(c['rows'])) for c in D['contracts']])
