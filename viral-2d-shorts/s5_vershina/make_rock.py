# Текстуры скалы для каждой полосы (PIL): столб с гранями, полками, трещинами, тенью по краям, зацепами маршрута и магнезией.
# У DISCIPLINE — вершина. python3 make_rock.py  →  tex/rock_<i>.png + tex/meta.json
import os, json, math, random
from PIL import Image, ImageDraw, ImageFilter
import climb as C
HERE = os.path.dirname(os.path.abspath(__file__)); os.makedirs(os.path.join(HERE, 'tex'), exist_ok=True)
PPU, X0, X1 = 200, -2.6, 2.6
HOLD_COL = ['#ff5a5f', '#ffd23a', '#3ec1d3', '#7ed957', '#b06cff', '#ff8a3d']


def edges(i, y, top=None):
    xl = -1.85 - 0.25 * math.sin(0.55 * y + i) - 0.12 * math.sin(1.7 * y + 2 * i)
    xr = 1.85 + 0.3 * math.sin(0.5 * y + 1 + i) + 0.1 * math.sin(2.1 * y + i)
    if top is not None:
        s = C.sm((y - (top - 2.2)) / 2.2); xl, xr = C.lerp(xl, -1.05, s), C.lerp(xr, 1.3, s)
    return xl, xr


meta = {}
for i, cn in enumerate(C.LANES):
    top = C.y_top() if cn == 'DISCIPLINE' else None
    ymax_body = max(C.body(cn, c)[1] for c in C.CYC[cn])
    YMIN, YMAX = -7.0, (top + 7.0 if top else ymax_body + 7.0)
    W, H = int((X1 - X0) * PPU), int((YMAX - YMIN) * PPU)
    P = lambda x, y: ((x - X0) * PPU, (YMAX - y) * PPU)
    rnd = random.Random(1000 + i)
    ys = [YMIN + k * 0.05 for k in range(int((YMAX - YMIN) / 0.05) + 1)]
    ytop = top if top else YMAX
    ys = [y for y in ys if y <= ytop] + [ytop]
    L = [P(edges(i, y, top)[0], y) for y in ys]; R = [P(edges(i, y, top)[1], y) for y in ys]
    outline = L + R[::-1]
    mask = Image.new('L', (W, H), 0); ImageDraw.Draw(mask).polygon(outline, fill=255)
    if top:                                   # скруглённые плечи вершины
        mask = mask.filter(ImageFilter.GaussianBlur(3)).point(lambda v: 255 if v > 128 else 0)
    im = Image.new('RGBA', (W, H), '#a39383'); d = ImageDraw.Draw(im, 'RGBA')
    # грани
    for k in range(int((ytop - YMIN) * 5)):
        cx, cy = rnd.uniform(-2.2, 2.2), rnd.uniform(YMIN, ytop); r = rnd.uniform(0.18, 0.55)
        pts = [P(cx + r * math.cos(a) * rnd.uniform(0.6, 1.3), cy + r * 0.7 * math.sin(a) * rnd.uniform(0.6, 1.3)) for a in [2 * math.pi * q / 6 + rnd.uniform(-0.3, 0.3) for q in range(6)]]
        d.polygon(pts, fill=rnd.choice(['#b4a596', '#968777', '#ab9c8c', '#8c7d6f', '#bfb1a3']))
    # полки: светлый верх, тень снизу
    y = YMIN + 0.7
    while y < ytop - 0.4:
        xa, xb = rnd.uniform(-2.3, -0.4), rnd.uniform(0.4, 2.3)
        d.polygon([P(xa, y), P(xb, y + rnd.uniform(-0.08, 0.08)), P(xb, y - 0.06), P(xa, y - 0.05)], fill='#c9bcae')
        d.polygon([P(xa, y - 0.05), P(xb, y - 0.06), P(xb - 0.1, y - 0.14), P(xa + 0.1, y - 0.12)], fill='#6f6256')
        y += rnd.uniform(1.1, 1.7)
    # трещины
    for k in range(int((ytop - YMIN) * 1.3)):
        x, y = rnd.uniform(-2.0, 2.0), rnd.uniform(YMIN, ytop); pts = [P(x, y)]
        for q in range(rnd.randint(4, 9)): x += rnd.uniform(-0.12, 0.12); y -= rnd.uniform(0.08, 0.2); pts.append(P(x, y))
        d.line(pts, fill='#5e5248', width=rnd.choice([3, 4, 5]), joint='curve')
    # объём: тень у правого края, свет у левого
    sh = Image.new('L', (W, H), 0); ds = ImageDraw.Draw(sh)
    ds.polygon([P(edges(i, y, top)[1] - 0.35, y) for y in ys] + R[::-1], fill=120)
    im.paste(Image.new('RGBA', (W, H), '#4f443b'), (0, 0), sh.filter(ImageFilter.GaussianBlur(18)))
    lt = Image.new('L', (W, H), 0); ImageDraw.Draw(lt).polygon(L + [P(edges(i, y, top)[0] + 0.22, y) for y in ys][::-1], fill=90)
    im.paste(Image.new('RGBA', (W, H), '#e2d6c8'), (0, 0), lt.filter(ImageFilter.GaussianBlur(14)))
    if top:                                   # верхняя площадка
        d.polygon([P(-1.05, top), P(1.3, top), P(1.25, top - 0.08), P(-1.0, top - 0.08)], fill='#c9bcae')
    # зацепы + магнезия
    for limb, j, x, y in C.holds_used(cn):
        if top and y > top - 0.15: continue
        r = 0.08 if limb[0] == 'h' else 0.062; col = HOLD_COL[(j * 3 + ord(limb[1])) % len(HOLD_COL)]
        if limb[0] == 'h':
            d.ellipse([P(x - r * 1.5, y + r * 0.8), P(x + r * 1.5, y - r * 1.8)], fill=(255, 255, 255, 40))
        q = [P(x + r * 1.15 * math.cos(a) * (1 + 0.15 * math.sin(3 * a + j)), y + r * 0.85 * math.sin(a)) for a in [2 * math.pi * u / 18 for u in range(18)]]
        d.polygon(q, fill=col, outline='#2a2420', width=4)
        d.ellipse([P(x - r * 0.55, y + r * 0.55), P(x - r * 0.1, y + r * 0.15)], fill=(255, 255, 255, 150))
    im.putalpha(mask)
    im.save(os.path.join(HERE, 'tex', f'rock_{i}.png'), optimize=True)
    meta[cn] = dict(X0=X0, X1=X1, YMIN=YMIN, YMAX=YMAX, top=top)
    print(cn, W, H)
json.dump(meta, open(os.path.join(HERE, 'tex', 'meta.json'), 'w'), indent=1)
