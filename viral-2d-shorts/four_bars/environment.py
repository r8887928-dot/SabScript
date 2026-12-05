# Двор со спортплощадкой для одной полосы: небо, солнце/луна/звёзды, облака, панельные дома с окнами, деревья,
# фонарь, сетчатый забор, газон, резиновый мат, турник. Слои сдвигаются с параллаксом (камера плавно «плывёт» вбок).
import math, random
from scene_setup import emis, poly, circle_pts, rrect, empty, bake, FPS, FRAMES
from pullup_animation import BAR_H

LANE_H = 2.8
GROUND = -1.30          # уровень ступней (середина мата) в координатах полосы
BAR_X = 1.1             # середина турника по x
POST_DX = 0.82          # стойки турника
PARALLAX = {'far': 0.2, 'mid': 0.5, 'near': 0.8, 'ground': 1.0}


def M(name, col, alpha=False): return emis(name, col, alpha)


def tuft(cx, s, flip=1):
    """пучок травы — зубчатый полигон"""
    pts = [(cx - 0.13 * s, 0)]
    for k, (dx, h) in enumerate([(-0.1, 0.16), (-0.06, 0.07), (-0.03, 0.24), (0.0, 0.08), (0.04, 0.2), (0.07, 0.06), (0.11, 0.14)]):
        pts.append((cx + dx * s, h * s)); pts.append((cx + (dx + 0.015) * s, 0.04 * s))
    pts.append((cx + 0.13 * s, 0))
    if flip < 0: pts = [(2 * cx - x, y) for x, y in pts][::-1]
    return pts


def build_lane(idx, cname, yc, seed=1):
    rnd = random.Random(seed)
    root = empty(f'lane{idx}', None, (0, yc, 0)); L = {'root': root, 'groups': {}}
    # --- небо (общие материалы: цвет меняется по времени суток)
    poly(f'sky{idx}', [(-15, LANE_H / 2), (15, LANE_H / 2), (15, 0.0), (-15, 0.0)], M('sky_top', '#6fb6ff'), 0.0, root)
    poly(f'skyb{idx}', [(-15, 0.02), (15, 0.02), (15, -1.4), (-15, -1.4)], M('sky_bot', '#bfe3ff'), 0.001, root)
    poly(f'skyh{idx}', [(-15, -0.25), (15, -0.25), (15, -0.8), (-15, -0.8)], M('sky_hor', '#ffe9c4'), 0.002, root)
    L['sun'] = poly(f'sun{idx}', circle_pts(0.32, 48), M('sun', '#fff3c2'), 0.003, root, (3.1, 0.75))
    L['moon'] = poly(f'moon{idx}', circle_pts(0.22, 40), M('moon', '#eef2ff'), 0.0031, root, (-1.6, 0.9))
    for k in range(16):
        poly(f'star{idx}_{k}', circle_pts(0.016 + rnd.random() * 0.02, 8), M('stars', '#ffffff', alpha=True), 0.0032, root, (rnd.uniform(-5.4, 5.4), rnd.uniform(0.25, 1.35)))
    # --- облака плывут (каждое своё смещение по модулю ширины)
    for k in range(3):
        g = empty(f'cloud{idx}_{k}', root, (0, rnd.uniform(0.55, 1.1), 0.01)); s = rnd.uniform(0.7, 1.1); x0 = rnd.uniform(-7, 7); v = rnd.uniform(0.08, 0.16)
        for (ox, oy, r) in [(-0.35, 0, 0.22), (0, 0.08, 0.3), (0.35, 0, 0.22), (0.12, -0.06, 0.2)]:
            poly(f'cl{idx}_{k}_{ox}', circle_pts(r * s, 28, ox * s, oy * s), M('cloud', '#ffffff'), 0.0, g)
        bake(g, 'location', 0, [((x0 + v * f / FPS + 7.5) % 15) - 7.5 for f in range(FRAMES)])
    def group(name, z):
        g = empty(f'{name}{idx}', root, (0, 0, z)); L['groups'][name] = g; return g
    # --- дальний план: панельные дома с окнами
    far = group('far', 0.02)
    x = -7.5
    while x < 7.5:
        w, h = rnd.uniform(1.1, 2.0), rnd.uniform(0.9, 1.75); col = rnd.choice(['city', 'city2', 'city3'])
        base = -0.82
        poly(f'hs{idx}_{x:.2f}', [(x, base), (x + w, base), (x + w, base + h), (x, base + h)], M(col, '#a9b8c9'), 0.0, far)
        poly(f'hr{idx}_{x:.2f}', [(x - 0.03, base + h), (x + w + 0.03, base + h), (x + w + 0.03, base + h + 0.05), (x - 0.03, base + h + 0.05)], M('roof', '#6f7a8c'), 0.001, far)
        nx, ny = int((w - 0.12) / 0.16), int((h - 0.1) / 0.2)
        for wy in range(ny):
            for wx in range(nx):
                if rnd.random() < 0.8:
                    poly(f'w{idx}_{x:.2f}_{wx}_{wy}', rrect(0.08, 0.1, 0.012), M('window', '#c7d6e6'), 0.002, far, (x + 0.1 + wx * 0.16 + (w - 0.12 - nx * 0.16) / 2 + 0.02, base + 0.14 + wy * 0.2))
        x += w + rnd.uniform(0.15, 0.5)
    # --- средний план: деревья, фонарь
    mid = group('mid', 0.03)
    for k in range(7):
        tx = -7 + k * 2.3 + rnd.uniform(-0.4, 0.4); s = rnd.uniform(0.85, 1.2); ty = -0.95
        poly(f'tr{idx}_{k}', [(tx - 0.05 * s, ty), (tx + 0.05 * s, ty), (tx + 0.04 * s, ty + 0.62 * s), (tx - 0.04 * s, ty + 0.62 * s)], M('trunk', '#6b4a35'), 0.0, mid)
        for (ox, oy, r) in [(0, 0.0, 0.34), (-0.24, -0.12, 0.24), (0.24, -0.1, 0.26), (0.05, 0.2, 0.22)]:
            poly(f'tc{idx}_{k}_{ox}_{oy}', circle_pts(r * s, 28, tx + ox * s, ty + 0.78 * s + oy * s), M('tree', '#3fae6a'), 0.001, mid)
        poly(f'tch{idx}_{k}', circle_pts(0.16 * s, 24, tx - 0.09 * s, ty + 0.86 * s), M('treehi', '#5cc985'), 0.002, mid)
        for (ox, oy, r) in [(-0.05, 0.3, 0.17), (-0.22, 0.08, 0.13), (0.22, 0.1, 0.14)]:   # снег на кронах (зимой)
            poly(f'sn{idx}_{k}_{ox}', circle_pts(r * s, 22, tx + ox * s, ty + 0.78 * s + oy * s, 1, 0.55), M('snowcap', '#f4f8fc', alpha=True), 0.003, mid)
        for j in range(7):                                                                 # цветы (весной)
            a = rnd.uniform(0, 6.28); rr = rnd.uniform(0.05, 0.3) * s
            poly(f'bl{idx}_{k}_{j}', circle_pts(0.035 * s, 10, tx + math.cos(a) * rr, ty + 0.8 * s + math.sin(a) * rr * 0.8), M('blossom', '#ffb3cf', alpha=True), 0.004, mid)
    for k in range(2):
        lx = -3.2 + k * 5.6 + rnd.uniform(-0.3, 0.3)
        poly(f'lp{idx}_{k}', [(lx - 0.025, -0.95), (lx + 0.025, -0.95), (lx + 0.025, 0.25), (lx - 0.025, 0.25)], M('pole', '#2d3442'), 0.005, mid)
        poly(f'lh{idx}_{k}', rrect(0.24, 0.07, 0.03, lx + 0.09, 0.27), M('pole', '#2d3442'), 0.006, mid)
        poly(f'lg{idx}_{k}', circle_pts(0.36, 28, lx + 0.15, 0.17, 1, 0.8), M('lampglow', '#ffd98a', alpha=True), 0.0065, mid)
        poly(f'lb{idx}_{k}', rrect(0.15, 0.035, 0.015, lx + 0.11, 0.24), M('lampbulb', '#e6e9ee'), 0.007, mid)
    # --- газон и передний край
    poly(f'grass{idx}', [(-15, -0.95), (15, -0.95), (15, -1.31), (-15, -1.31)], M('grass', '#4cbf73'), 0.035, root)
    poly(f'grassb{idx}', [(-15, -0.95), (15, -0.95), (15, -1.0), (-15, -1.0)], M('grass2', '#3fa863'), 0.036, root)
    poly(f'curb{idx}', [(-15, -1.31), (15, -1.31), (15, -1.335), (-15, -1.335)], M('curb', '#e6e1d8'), 0.037, root)
    poly(f'path{idx}', [(-15, -1.335), (15, -1.335), (15, -1.4), (-15, -1.4)], M('path', '#cfc6b8'), 0.037, root)
    # --- ближний план: сетчатый забор
    near = group('near', 0.04)
    poly(f'rail{idx}', [(-8, -0.56), (8, -0.56), (8, -0.6), (-8, -0.6)], M('fence', '#8a96a6'), 0.002, near)
    for k in range(14):
        px = -8 + k * 1.25
        poly(f'fp{idx}_{k}', [(px - 0.025, -0.97), (px + 0.025, -0.97), (px + 0.025, -0.54), (px - 0.025, -0.54)], M('fencepost', '#5d6878'), 0.003, near)
    for k in range(64):                                   # сетка-рабица: косые нити в две стороны
        x0 = -8 + k * 0.25
        for sgn in (1, -1):
            poly(f'fm{idx}_{k}_{sgn}', [(x0, -0.95), (x0 + 0.012, -0.95), (x0 + 0.012 + sgn * 0.37, -0.58), (x0 + sgn * 0.37, -0.58)], M('fence', '#8a96a6'), 0.001, near)
    # --- турник на мате (едет с ближним слоем земли)
    gr = group('ground', 0.05)
    anchor = empty(f'anchor{idx}', gr, (BAR_X, GROUND, 0.15)); L['anchor'] = anchor
    poly(f'mat{idx}', [(-1.05, 0.05), (1.05, 0.05), (1.2, -0.06), (-1.2, -0.06)], M('mat', '#c0563f'), -0.13, anchor)
    poly(f'matl{idx}', [(-1.05, 0.05), (1.05, 0.05), (1.07, 0.035), (-1.07, 0.035)], M('matline', '#d97a5f'), -0.129, anchor)
    poly(f'snowmat{idx}', [(-1.1, 0.07), (1.1, 0.07), (1.24, -0.06), (-1.24, -0.06)], M('snowmat', '#f4f8fc', alpha=True), -0.128, anchor)
    pm = M(f'post{idx}', '#3b4252'); bm = M(f'bar{idx}', '#b9c3cf'); hm = M(f'barhi{idx}', '#eef3f8')
    for sx in (1, -1):
        poly(f'bpost{idx}{sx}', [(sx * POST_DX - 0.045, -0.02), (sx * POST_DX + 0.045, -0.02), (sx * POST_DX + 0.045, BAR_H + 0.1), (sx * POST_DX - 0.045, BAR_H + 0.1)], pm, -0.12, anchor)
        poly(f'bpostin{idx}{sx}', [(sx * POST_DX - 0.045, -0.02), (sx * POST_DX - 0.02, -0.02), (sx * POST_DX - 0.02, BAR_H + 0.1), (sx * POST_DX - 0.045, BAR_H + 0.1)], M('postshade', '#2a2f3b'), -0.119, anchor)
        poly(f'bcap{idx}{sx}', rrect(0.13, 0.06, 0.02, sx * POST_DX, BAR_H + 0.11), pm, -0.118, anchor)
        poly(f'bbase{idx}{sx}', rrect(0.18, 0.05, 0.015, sx * POST_DX, -0.01), pm, -0.117, anchor)
    L['bar'] = poly(f'bar{idx}', rrect(2 * POST_DX + 0.06, 0.07, 0.03, 0, BAR_H), bm, 0.09, anchor)
    poly(f'barhi{idx}', rrect(2 * POST_DX, 0.016, 0.008, 0, BAR_H + 0.015), hm, 0.0005, L['bar'])
    poly(f'barink{idx}', rrect(2 * POST_DX + 0.1, 0.11, 0.05, 0, BAR_H), M('c_#17121c', '#17121c'), -0.002, L['bar'])
    # заброшенность (видна только в финале у трёх выбывших): трава, паутина
    if cname != 'DISCIPLINE':
        weeds = []
        for k, (wx, s) in enumerate([(-POST_DX - 0.12, 1.3), (-POST_DX + 0.1, 1.0), (-0.5, 0.8), (0.15, 1.1), (0.6, 0.9), (POST_DX - 0.1, 1.2), (POST_DX + 0.14, 1.4), (-1.15, 0.9), (1.18, 1.0)]):
            wg = empty(f'weed{idx}_{k}', anchor, (wx, 0.02, 0.03 + (k % 2) * 0.002))
            poly(f'weedp{idx}_{k}', tuft(0, s, 1 if k % 2 else -1), M('weed' if k % 2 else 'weed2', '#4f9a4a'), 0.0, wg)
            weeds.append(wg)
        L['weeds'] = weeds
        web = empty(f'web{idx}', anchor, (-POST_DX + 0.04, BAR_H - 0.03, 0.095)); wm = M('webm', '#e8eef5', alpha=True)
        for k in range(6):
            a = -math.pi / 2 + k * (math.pi / 2) / 5; r = 0.42
            poly(f'webs{idx}_{k}', [(0, 0), (0.006, 0.006), (r * math.cos(a) + 0.006, r * math.sin(a)), (r * math.cos(a), r * math.sin(a))], wm, 0.0, web)
        for ring in (0.14, 0.25, 0.36):
            for k in range(5):
                a0 = -math.pi / 2 + k * (math.pi / 2) / 5; a1 = a0 + (math.pi / 2) / 5
                p0 = (ring * math.cos(a0), ring * math.sin(a0)); p1 = (ring * math.cos(a1), ring * math.sin(a1)); mx = ((p0[0] + p1[0]) * 0.46, (p0[1] + p1[1]) * 0.46)
                poly(f'webr{idx}_{ring}_{k}', [p0, mx, p1, (p1[0], p1[1] - 0.006), (mx[0], mx[1] - 0.006), (p0[0], p0[1] - 0.006)], wm, 0.0, web)
        L['web'] = web
    # --- разделитель полос и затемнение
    poly(f'sep{idx}', [(-15, -1.4), (15, -1.4), (15, -1.44), (-15, -1.44)], M('sep', '#0e0b12'), 0.06, root)
    L['dim'] = poly(f'dim{idx}', [(-15, 1.4), (15, 1.4), (15, -1.44), (-15, -1.44)], M(f'dim{idx}', '#05040a', alpha=True), 0.9, root)
    return L


def parallax(L, idx):
    """медленный боковой «проезд» камеры внутри полосы: дальние слои смещаются меньше"""
    ph = idx * 1.7
    o = [0.22 * math.sin(2 * math.pi * f / FPS / 13 + ph) for f in range(FRAMES)]
    for name, g in L['groups'].items():
        k = PARALLAX[name]; bake(g, 'location', 0, [v * k for v in o])
