"""Record the push feed with receive timestamps. Usage: recorder.py <out.jsonl> <seconds> <symbols.json> [origin]
Each line: [receive_time_unix, raw_message]. Reconnects on drop."""
import sys, json, time, asyncio
import websockets
out, secs, symf = sys.argv[1], float(sys.argv[2]), sys.argv[3]
origin = sys.argv[4] if len(sys.argv) > 4 else None
syms = json.load(open(symf)); end = time.time() + secs

async def run():
    f = open(out, 'a', buffering=1 << 16); n = 0; drops = 0; last_flush = time.time()
    while time.time() < end:
        try:
            async with websockets.connect('wss://mis.taifex.com.tw/futures/rt/websocket', origin=origin, max_size=None, user_agent_header=None, ping_interval=None) as ws:
                t0 = time.time(); await ws.send(json.dumps({'type': 'subscribe', 'symbols': syms}))
                f.write(json.dumps([time.time(), {'type': '_connected'}]) + '\n')
                while time.time() < end:
                    try: m = await asyncio.wait_for(ws.recv(), min(60, max(0.1, end - time.time())))
                    except asyncio.TimeoutError: continue
                    f.write('[%.4f,%s]\n' % (time.time(), m)); n += 1
                    if time.time() - last_flush > 2: f.flush(); last_flush = time.time()
        except Exception as e:
            drops += 1; f.write(json.dumps([time.time(), {'type': '_drop', 'err': repr(e)[:200]}]) + '\n'); print('drop', repr(e)[:160], flush=True); await asyncio.sleep(1)
    f.flush(); f.close(); print('done', n, 'messages', drops, 'drops', flush=True)
asyncio.run(run())
