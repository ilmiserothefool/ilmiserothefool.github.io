"""Local stand-in for the exchange's push channel, speaking the same protocol, for tests that need control over the quotes.
Usage: replay.py <port> <recording.jsonl> [--start HH:MM:SS] [--speed X] [--drop S] [--synthetic]
Subscriptions are answered at once with snapshots of the current state; changes go out in a digest every --digest seconds, as on the real server.
The state starts as the recording was at --start and then follows it; --synthetic perturbs the quotes instead. --drop S closes every connection every S seconds,
--mute S stops answering after S seconds, --dropfast S closes only small subscriptions every S seconds."""
import sys, json, asyncio, time, random, argparse
import websockets
ap = argparse.ArgumentParser(); ap.add_argument('--static', action='store_true', help='keep the strike and expiry fields, as before 12/31'); ap.add_argument('port', type=int); ap.add_argument('rec'); ap.add_argument('--start'); ap.add_argument('--speed', type=float, default=1); ap.add_argument('--drop', type=float, default=0); ap.add_argument('--synthetic', action='store_true'); ap.add_argument('--digest', type=float, default=5); ap.add_argument('--mute', type=float, default=0); ap.add_argument('--dropfast', type=float, default=0)
A = ap.parse_args(); msgs = []
for line in open(A.rec, encoding='utf-8'):
    t, m = json.loads(line); m = json.loads(m) if isinstance(m, str) else m; msgs.append((t, m))
hs = lambda t: time.strftime('%H:%M:%S', time.gmtime(t + 28800))
state = {}; i0 = 0
if A.start:
    while i0 < len(msgs) and hs(msgs[i0][0]) < A.start:
        m = msgs[i0][1]; i0 += 1
        if m.get('type') == 'quote': state.setdefault(m['quote']['symbol'], {}).update(m['quote']['values'])
else:
    for t, m in msgs:
        if m.get('type') == 'quote': state.setdefault(m['quote']['symbol'], {}).update(m['quote']['values'])
    i0 = len(msgs)
print('state', len(state), 'symbols; replay', len(msgs) - i0, 'messages from', hs(msgs[min(i0, len(msgs) - 1)][0]), flush=True)
clients = {}; dirty = {}
OPT = __import__('re').compile(r'^TX[1245OUVXYZ]\d{5}[A-X]\d-')     # since 2026-12-31 the exchange sends options without strike (134) and expiry (222)
def msg(s, vals, mode):
    if OPT.match(s) and not A.static: vals = {k: v for k, v in vals.items() if k not in ('134', '222')}
    return json.dumps({'type': 'quote', 'mode': mode, 'quote': {'symbol': s, 'values': vals}})
async def handler(ws):
    clients[ws] = set(); dirty[ws] = {}; print('client', len(clients), flush=True); born = time.time(); n = 0
    try:
        async for raw in ws:
            m = json.loads(raw); n += 1
            if n <= 6 or n % 50 == 0: print('recv', m['type'], len(m.get('symbols', [])), 'message', n, 'at +%.2f s' % (time.time() - born), flush=True)
            if A.mute and time.time() - T0 > A.mute: continue
            if m['type'] == 'subscribe': clients[ws] = set(m['symbols']); dirty[ws] = {}; L = m['symbols']
            else: L = list(clients[ws])
            for s in L:
                if s in state: await ws.send(msg(s, state[s], 1))
    except websockets.ConnectionClosed: pass
    finally: clients.pop(ws, None); dirty.pop(ws, None); print('closed', len(clients), flush=True)
def change(sym, vals):
    state.setdefault(sym, {}).update(vals)
    for ws, subs in clients.items():
        if sym in subs: dirty[ws].setdefault(sym, {}).update(vals)
async def digest():
    while True:
        await asyncio.sleep(A.digest)
        for ws in list(clients):
            d = dirty.get(ws) or {}; dirty[ws] = {}
            for s, v in d.items():
                try: await ws.send(msg(s, v, 0))
                except websockets.ConnectionClosed: break
async def play():
    if A.synthetic:
        syms = [s for s in state if s.startswith('TX') and s[-1] in 'NO' and float(state[s].get('101') or 0) > 0]; fut = [s for s in state if s.startswith('TXF') and s[-1] in 'MF' and state[s].get('125')]
        while True:
            await asyncio.sleep(0.1)
            for s in fut: v = state[s]; x = random.choice([-1, 0, 1]) * random.randint(0, 3); change(s, {k: '%.2f' % (float(v[k]) + x) for k in ('125', '101', '102') if float(v.get(k) or 0) > 0})
            for s in random.sample(syms, min(30, len(syms))):
                v = state[s]; b, a = float(v.get('101') or 0), float(v.get('102') or 0)
                if a > b: change(s, {'101': '%.3f' % max(b * (1 + random.gauss(0, .004)), .1), '102': '%.3f' % (a * (1 + random.gauss(0, .004)))})
    t0 = msgs[i0][0] if i0 < len(msgs) else 0; w0 = time.time()
    for t, m in msgs[i0:]:
        d = (t - t0) / A.speed - (time.time() - w0)
        if d > 0: await asyncio.sleep(d)
        if m.get('type') == 'quote': change(m['quote']['symbol'], m['quote']['values'])
async def dropper():
    while A.drop:
        await asyncio.sleep(A.drop); print('dropping all clients', flush=True)
        for ws in list(clients): await ws.close(1011)
async def picky():
    while A.dropfast:
        await asyncio.sleep(A.dropfast)
        for ws in list(clients):
            if len(clients[ws]) < 80 and len(clients) > 1: print('closing the small connection', flush=True); await ws.close(1008)
async def main():
    async with websockets.serve(handler, '127.0.0.1', A.port, max_size=2 ** 24): await asyncio.gather(play(), digest(), dropper(), picky(), asyncio.sleep(1e9))
T0 = time.time(); asyncio.run(main())
