"""Local stand-in for the exchange's push channel, speaking the same protocol, for tests that need control over the quotes.
Usage: replay.py <port> <recording.jsonl> [--start HH:MM:SS] [--speed X] [--drop S] [--synthetic]
Snapshots come from the state of the recording at the start time; later messages are replayed at the recorded pace. --synthetic perturbs quotes instead."""
import sys, json, asyncio, time, random, argparse
import websockets
ap = argparse.ArgumentParser(); ap.add_argument('port', type=int); ap.add_argument('rec'); ap.add_argument('--start'); ap.add_argument('--speed', type=float, default=1); ap.add_argument('--drop', type=float, default=0); ap.add_argument('--synthetic', action='store_true')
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
clients = {}
def snap(s): return json.dumps({'type': 'quote', 'mode': 1, 'quote': {'symbol': s, 'values': state[s]}})
async def handler(ws):
    clients[ws] = set(); print('client', len(clients), flush=True); born = time.time()
    try:
        async for raw in ws:
            m = json.loads(raw); print('recv', m['type'], len(m.get('symbols', [])), 'at +%.2f s' % (time.time() - born), flush=True)
            if m['type'] == 'subscribe':
                new = set(m['symbols']); clients[ws] = new
                for s in m['symbols']:
                    if s in state: await ws.send(snap(s))
            elif m['type'] == 'refresh':
                for s in clients[ws]:
                    if s in state: await ws.send(snap(s))
    except websockets.ConnectionClosed: pass
    finally: clients.pop(ws, None); print('closed', len(clients), flush=True)
async def cast(sym, vals):
    state.setdefault(sym, {}).update(vals); d = json.dumps({'type': 'quote', 'mode': 0, 'quote': {'symbol': sym, 'values': vals}})
    for ws, subs in list(clients.items()):
        if sym in subs:
            try: await ws.send(d)
            except websockets.ConnectionClosed: pass
async def play():
    if A.synthetic:
        syms = [s for s in state if s.startswith('TX') and s[-1] in 'NO' and float(state[s].get('101') or 0) > 0]; fut = [s for s in state if s.startswith('TXF') and s[-1] in 'MF']
        while True:
            await asyncio.sleep(0.05); s = random.choice(fut); v = state[s]; await cast(s, {'125': '%.2f' % (float(v['125']) + random.choice([-1, 0, 1]) * random.randint(0, 3))})
            for s in random.sample(syms, min(6, len(syms))):
                v = state[s]; b, a = float(v['101']), float(v['102'] or 0)
                if a > b: await cast(s, {'101': '%.3f' % max(b * (1 + random.gauss(0, .004)), .1), '102': '%.3f' % (a * (1 + random.gauss(0, .004)))})
    t0 = msgs[i0][0] if i0 < len(msgs) else 0; w0 = time.time()
    for t, m in msgs[i0:]:
        d = (t - t0) / A.speed - (time.time() - w0)
        if d > 0: await asyncio.sleep(d)
        if m.get('type') == 'quote': await cast(m['quote']['symbol'], m['quote']['values'])
async def dropper():
    while A.drop:
        await asyncio.sleep(A.drop); print('dropping all clients', flush=True)
        for ws in list(clients): await ws.close(1011)
async def main():
    async with websockets.serve(handler, '127.0.0.1', A.port, max_size=2 ** 24): await asyncio.gather(play(), dropper(), asyncio.sleep(1e9))
asyncio.run(main())
