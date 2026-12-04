# Окружение дорожки: небо, солнце/луна, облака, город и трибуны, деревья и фонари, забор, беговая дорожка.
# Слои движутся с параллаксом; плитка 12 ед. повторяется дважды → бесшовный сдвиг по модулю.
import math, random
from scene_setup import emis, poly, circle_pts, rrect, empty, bake, FPS, FRAMES

LANE_H = 2.8
GROUND = -1.05          # уровень ступней в координатах полосы
TILE = 12.0
PARALLAX = {'clouds': 0.05, 'far': 0.14, 'mid': 0.45, 'fence': 0.8, 'marks': 1.0}


def M(name, col, alpha=False): return emis(name, col, alpha)


def build_lane(idx, cname, yc, crowd=False, seed=1):
    rnd = random.Random(seed)
    root = empty(f'lane{idx}', None, (0, yc, 0)); L = {'root': root, 'scroll': {}}
    # --- небо: верх, низ, полоса у горизонта (цвета — общие материалы, анимируются по времени суток)
    poly(f'sky{idx}', [(-15, LANE_H / 2), (15, LANE_H / 2), (15, 0.0), (-15, 0.0)], M('sky_top', '#6fb6ff'), 0.0, root)
    poly(f'skyb{idx}', [(-15, 0.02), (15, 0.02), (15, -1.4), (-15, -1.4)], M('sky_bot', '#bfe3ff'), 0.001, root)
    poly(f'skyh{idx}', [(-15, -0.1), (15, -0.1), (15, -0.42), (-15, -0.42)], M('sky_hor', '#ffe9c4'), 0.002, root)
    sun = poly(f'sun{idx}', circle_pts(0.34, 48), M('sun', '#fff3c2'), 0.003, root, (2.6, 0.75)); L['sun'] = sun
    moon = poly(f'moon{idx}', circle_pts(0.24, 40), M('moon', '#eef2ff'), 0.0031, root, (-2.4, 0.9)); L['moon'] = moon
    stars = []
    for k in range(14):
        stars.append(poly(f'star{idx}_{k}', circle_pts(0.018 + rnd.random() * 0.02, 8), M('stars', '#ffffff', alpha=True), 0.0032, root, (rnd.uniform(-5.4, 5.4), rnd.uniform(0.3, 1.3))))
    # --- прокручиваемые слои
    def layer(name, z):
        g = empty(f'{name}{idx}', root, (0, 0, z)); L['scroll'][name] = g; return g
    cl = layer('clouds', 0.01)
    for tile in (0, TILE):
        for k in range(3):
            cx, cy, s = tile + rnd.uniform(-5.5, 5.5), rnd.uniform(0.55, 1.05), rnd.uniform(0.7, 1.15)
            for (ox, oy, r) in [(-0.35, 0, 0.22), (0, 0.08, 0.3), (0.35, 0, 0.22), (0.12, -0.06, 0.2)]:
                poly(f'cl{idx}_{tile}_{k}_{ox}', circle_pts(r * s, 28, cx + ox * s, cy + oy * s), M('cloud', '#ffffff'), 0.0, cl)
    far = layer('far', 0.02)
    for tile in (0, TILE):
        x = tile - 6
        while x < tile + 6:                     # город: здания с окнами
            w, h = rnd.uniform(0.45, 0.9), rnd.uniform(0.6, 1.3)
            poly(f'b{idx}_{tile}_{x:.2f}', [(x, -0.4), (x + w, -0.4), (x + w, -0.4 + h), (x, -0.4 + h)], M('city', '#9fb3c8'), 0.0, far)
            for wy in range(int(h / 0.22)):
                for wx in range(int(w / 0.18)):
                    if rnd.random() < 0.55:
                        poly(f'w{idx}_{tile}_{x:.2f}_{wx}_{wy}', rrect(0.07, 0.09, 0.01), M('window', '#c7d6e6'), 0.001, far, (x + 0.1 + wx * 0.18, -0.25 + wy * 0.22))
            x += w + rnd.uniform(0.05, 0.25)
        # трибуна стадиона: наклонный блок с рядами
        sx = tile + rnd.uniform(-2.5, 0.5)
        poly(f'st{idx}_{tile}', [(sx - 2.6, -0.42), (sx + 2.6, -0.42), (sx + 2.2, 0.35), (sx - 2.2, 0.35)], M('stand', '#5a6b86'), 0.002, far)
        for r in range(4):
            yy = -0.3 + r * 0.17
            poly(f'row{idx}_{tile}_{r}', [(sx - 2.5 + r * 0.1, yy), (sx + 2.5 - r * 0.1, yy), (sx + 2.5 - r * 0.1, yy + 0.04), (sx - 2.5 + r * 0.1, yy + 0.04)], M('standrow', '#7b8ca8'), 0.003, far)
        poly(f'roof{idx}_{tile}', [(sx - 2.4, 0.35), (sx + 2.4, 0.35), (sx + 2.6, 0.45), (sx - 2.6, 0.45)], M('standroof', '#3f4c63'), 0.004, far)
        for fx in (sx - 2.3, sx + 2.3):         # мачты прожекторов
            poly(f'mast{idx}_{tile}_{fx:.1f}', [(fx - 0.03, -0.4), (fx + 0.03, -0.4), (fx + 0.03, 1.05), (fx - 0.03, 1.05)], M('mast', '#3f4c63'), 0.005, far)
            poly(f'flood{idx}_{tile}_{fx:.1f}', rrect(0.34, 0.16, 0.03, fx, 1.1), M('floodlamp', '#d7dde6'), 0.006, far)
        if crowd:                                # зрители (только у EGO)
            heads = []
            for r in range(4):
                for k in range(22):
                    hx = sx - 2.3 + r * 0.1 + k * 0.215 + rnd.uniform(-0.03, 0.03)
                    col = rnd.choice(['#ff6b6b', '#ffd166', '#06d6a0', '#118ab2', '#f78c6b', '#ef476f', '#ffffff'])
                    hd = poly(f'fan{idx}_{tile}_{r}_{k}', circle_pts(0.055, 12), M('fan_' + col, col), 0.0035, far, (hx, -0.22 + r * 0.17))
                    heads.append((hd, r, k))
            L.setdefault('fans', []).extend(heads)
    mid = layer('mid', 0.03)
    for tile in (0, TILE):
        for k in range(5):                       # деревья
            tx = tile - 5.5 + k * 2.4 + rnd.uniform(-0.4, 0.4); s = rnd.uniform(0.8, 1.15)
            poly(f'tr{idx}_{tile}_{k}', [(tx - 0.05, -0.75), (tx + 0.05, -0.75), (tx + 0.05, -0.25), (tx - 0.05, -0.25)], M('trunk', '#6b4a35'), 0.0, mid)
            for (ox, oy, r) in [(0, 0.0, 0.32), (-0.2, -0.12, 0.22), (0.2, -0.1, 0.24)]:
                poly(f'tc{idx}_{tile}_{k}_{ox}', circle_pts(r * s, 28, tx + ox * s, -0.1 + oy * s), M('tree', '#3fae6a'), 0.001, mid)
            poly(f'tch{idx}_{tile}_{k}', circle_pts(0.16 * s, 24, tx - 0.08 * s, -0.02), M('treehi', '#5cc985'), 0.002, mid)
        for k in range(3):                       # фонари
            lx = tile - 4.8 + k * 4.0
            poly(f'lp{idx}_{tile}_{k}', [(lx - 0.025, -0.75), (lx + 0.025, -0.75), (lx + 0.025, 0.42), (lx - 0.025, 0.42)], M('pole', '#2d3442'), 0.003, mid)
            poly(f'lh{idx}_{tile}_{k}', rrect(0.22, 0.07, 0.03, lx + 0.08, 0.44), M('pole', '#2d3442'), 0.004, mid)
            poly(f'lg{idx}_{tile}_{k}', circle_pts(0.32, 28, lx + 0.14, 0.36, 1, 0.8), M('lampglow', '#000000', alpha=True), 0.0045, mid)
            poly(f'lb{idx}_{tile}_{k}', rrect(0.14, 0.035, 0.015, lx + 0.1, 0.41), M('lampbulb', '#e6e9ee'), 0.005, mid)
    fence = layer('fence', 0.04)
    for tile in (0, TILE):
        poly(f'rail{idx}_{tile}', [(tile - 6, -0.78), (tile + 6, -0.78), (tile + 6, -0.72), (tile - 6, -0.72)], M('fence', '#e9edf2'), 0.0, fence)
        for k in range(16):
            px = tile - 6 + k * 0.75
            poly(f'post{idx}_{tile}_{k}', [(px - 0.025, -0.83), (px + 0.025, -0.83), (px + 0.025, -0.7), (px - 0.025, -0.7)], M('fencepost', '#c3cad3'), 0.001, fence)
    # --- беговая дорожка: полотно (стоит), разметка (едет со скоростью земли)
    poly(f'grass{idx}', [(-15, -0.83), (15, -0.83), (15, -0.92), (-15, -0.92)], M('grass', '#4cbf73'), 0.05, root)
    poly(f'track{idx}', [(-15, -0.92), (15, -0.92), (15, -1.4), (-15, -1.4)], M('track', '#d8573f'), 0.05, root)
    poly(f'line{idx}', [(-15, -0.955), (15, -0.955), (15, -0.975), (-15, -0.975)], M('trackline', '#ffffff'), 0.051, root)
    poly(f'line2{idx}', [(-15, -1.33), (15, -1.33), (15, -1.35), (-15, -1.35)], M('trackline', '#ffffff'), 0.051, root)
    marks = layer('marks', 0.052)
    for tile in (0, TILE):
        for k in range(8):
            mx = tile - 6 + k * 1.5
            poly(f'mk{idx}_{tile}_{k}', [(mx - 0.025, -0.98), (mx + 0.025, -0.98), (mx + 0.025, -1.32), (mx - 0.025, -1.32)], M('trackmark', '#f4b3a5'), 0.0, marks)
    # разделитель снизу полосы
    poly(f'sep{idx}', [(-15, -1.4), (15, -1.4), (15, -1.44), (-15, -1.44)], M('sep', '#0e0b12'), 0.06, root)
    # затемнение полосы (когда бегун выбыл)
    L['dim'] = poly(f'dim{idx}', [(-15, 1.4), (15, 1.4), (15, -1.44), (-15, -1.44)], M(f'dim{idx}', '#05040a', alpha=True), 0.9, root)
    return L


def scroll(L, ground):
    """сдвиг слоёв по модулю плитки; ground — путь земли по кадрам"""
    for name, g in L['scroll'].items():
        k = PARALLAX[name]
        bake(g, 'location', 0, [-((gv * k) % TILE) for gv in ground])
