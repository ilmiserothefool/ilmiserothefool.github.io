"""Home-screen icon: the value curve of an option above its payoff. Usage: make_icon.py <out_dir>"""
import sys, math
from PIL import Image, ImageDraw
out = sys.argv[1]
def icon(n):
    s = 4; N = n * s; im = Image.new('RGB', (N, N), (31, 95, 191)); d = ImageDraw.Draw(im); w = lambda v: v * N
    for y in (0.36, 0.54, 0.72): d.line([(w(.14), w(y)), (w(.86), w(y))], fill=(70, 126, 211), width=max(1, int(w(.008))))
    d.line([(w(.14), w(.76)), (w(.50), w(.76)), (w(.86), w(.30))], fill=(158, 193, 240), width=int(w(.035)), joint='curve')
    pts = []
    for i in range(121):
        x = .14 + .72 * i / 120; z = (x - .50) / .13; val = .13 * (z * .5 * (1 + math.erf(z / math.sqrt(2))) + math.exp(-z * z / 2) / math.sqrt(2 * math.pi)); pts.append((w(x), w(.74 - val * (.46 / .36))))
    d.line(pts, fill=(255, 255, 255), width=int(w(.055)), joint='curve'); cx, cy = pts[72]; r = w(.062); d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(255, 200, 61), outline=(31, 95, 191), width=int(w(.016)))
    im.resize((n, n), Image.LANCZOS).save(out + '/icon-%d.png' % n)
icon(180); icon(512)
