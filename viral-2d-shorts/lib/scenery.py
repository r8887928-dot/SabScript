# Общие 2D-декорации полосы: небо, солнце/луна/звёзды, облака, дома с окнами, деревья с сезонами, фонари, сетка-рабица,
# газон и дорожка, пучки травы, параллакс. Цвета — общие материалы (их ведёт light.py).
import math
from scene_setup import emis, poly, circle_pts, rrect, empty, bake, FPS, FRAMES

LANE_H = 2.8


def M(name, col, alpha=False): return emis(name, col, alpha)


def sky(idx, r, rnd, sun_x=3.1, moon_x=-1.6, hor=(-0.25, -0.8)):
    poly(f'sky{idx}', [(-15, LANE_H / 2), (15, LANE_H / 2), (15, 0.0), (-15, 0.0)], M('sky_top', '#6fb6ff'), 0.0, r)
    poly(f'skyb{idx}', [(-15, 0.02), (15, 0.02), (15, -1.4), (-15, -1.4)], M('sky_bot', '#bfe3ff'), 0.001, r)
    poly(f'skyh{idx}', [(-15, hor[0]), (15, hor[0]), (15, hor[1]), (-15, hor[1])], M('sky_hor', '#ffe9c4'), 0.002, r)
    sun = poly(f'sun{idx}', circle_pts(0.32, 48), M('sun', '#fff3c2'), 0.003, r, (sun_x, 0.75))
    moon = poly(f'moon{idx}', circle_pts(0.22, 40), M('moon', '#eef2ff'), 0.0031, r, (moon_x, 0.9))
    for k in range(16):
        poly(f'star{idx}_{k}', circle_pts(0.016 + rnd.random() * 0.02, 8), M('stars', '#ffffff', alpha=True), 0.0032, r, (rnd.uniform(-5.4, 5.4), rnd.uniform(0.25, 1.35)))
    return sun, moon


def clouds(idx, r, rnd, n=3, y=(0.55, 1.1), speed=(0.08, 0.16), z=0.01, scroll=None):
    """облака плывут; scroll(f) — дополнительный сдвиг (бег/езда)"""
    for k in range(n):
        g = empty(f'cloud{idx}_{k}', r, (0, rnd.uniform(*y), z)); s = rnd.uniform(0.7, 1.1); x0 = rnd.uniform(-7, 7); v = rnd.uniform(*speed)
        for (ox, oy, rr) in [(-0.35, 0, 0.22), (0, 0.08, 0.3), (0.35, 0, 0.22), (0.12, -0.06, 0.2)]:
            poly(f'cl{idx}_{k}_{ox}', circle_pts(rr * s, 28, ox * s, oy * s), M('cloud', '#ffffff'), 0.0, g)
        bake(g, 'location', 0, [((x0 + v * f / FPS - (scroll(f) if scroll else 0) + 7.5) % 15) - 7.5 for f in range(FRAMES)])


def houses(idx, parent, rnd, base=-0.82, h=(0.9, 1.75), x0=-7.5, x1=7.5, prefix='h'):
    x = x0
    while x < x1:
        w, hh = rnd.uniform(1.1, 2.0), rnd.uniform(*h); col = rnd.choice(['city', 'city2', 'city3'])
        poly(f'{prefix}s{idx}_{x:.2f}', [(x, base), (x + w, base), (x + w, base + hh), (x, base + hh)], M(col, '#a9b8c9'), 0.0, parent)
        poly(f'{prefix}r{idx}_{x:.2f}', [(x - 0.03, base + hh), (x + w + 0.03, base + hh), (x + w + 0.03, base + hh + 0.05), (x - 0.03, base + hh + 0.05)], M('roof', '#6f7a8c'), 0.001, parent)
        nx, ny = int((w - 0.12) / 0.16), int((hh - 0.1) / 0.2)
        for wy in range(ny):
            for wx in range(nx):
                if rnd.random() < 0.8:
                    poly(f'{prefix}w{idx}_{x:.2f}_{wx}_{wy}', rrect(0.08, 0.1, 0.012), M('window', '#c7d6e6'), 0.002, parent, (x + 0.1 + wx * 0.16 + (w - 0.12 - nx * 0.16) / 2 + 0.02, base + 0.14 + wy * 0.2))
        x += w + rnd.uniform(0.15, 0.5)


def tree(name, parent, tx, ty, s, z=0.0, rnd=None):
    poly(f'tr{name}', [(tx - 0.05 * s, ty), (tx + 0.05 * s, ty), (tx + 0.04 * s, ty + 0.62 * s), (tx - 0.04 * s, ty + 0.62 * s)], M('trunk', '#6b4a35'), z, parent)
    for (ox, oy, r) in [(0, 0.0, 0.34), (-0.24, -0.12, 0.24), (0.24, -0.1, 0.26), (0.05, 0.2, 0.22)]:
        poly(f'tc{name}_{ox}_{oy}', circle_pts(r * s, 28, tx + ox * s, ty + 0.78 * s + oy * s), M('tree', '#3fae6a'), z + 0.001, parent)
    poly(f'tch{name}', circle_pts(0.16 * s, 24, tx - 0.09 * s, ty + 0.86 * s), M('treehi', '#5cc985'), z + 0.002, parent)
    for (ox, oy, r) in [(-0.05, 0.3, 0.17), (-0.22, 0.08, 0.13), (0.22, 0.1, 0.14)]:
        poly(f'sn{name}_{ox}', circle_pts(r * s, 22, tx + ox * s, ty + 0.78 * s + oy * s, 1, 0.55), M('snowcap', '#f4f8fc', alpha=True), z + 0.003, parent)
    if rnd:
        for j in range(7):
            a = rnd.uniform(0, 6.28); rr = rnd.uniform(0.05, 0.3) * s
            poly(f'bl{name}_{j}', circle_pts(0.035 * s, 10, tx + math.cos(a) * rr, ty + 0.8 * s + math.sin(a) * rr * 0.8), M('blossom', '#ffb3cf', alpha=True), z + 0.004, parent)


def trees(idx, parent, rnd, base=-0.95, n=7, x0=-7, step=2.3, smin=0.85, smax=1.2, prefix='t'):
    for k in range(n):
        tree(f'{prefix}{idx}_{k}', parent, x0 + k * step + rnd.uniform(-0.4, 0.4), base, rnd.uniform(smin, smax), 0.0, rnd)


def lamp(name, parent, lx, base=-0.95, top=0.25):
    poly(f'lp{name}', [(lx - 0.025, base), (lx + 0.025, base), (lx + 0.025, top), (lx - 0.025, top)], M('pole', '#2d3442'), 0.005, parent)
    poly(f'lh{name}', rrect(0.24, 0.07, 0.03, lx + 0.09, top + 0.02), M('pole', '#2d3442'), 0.006, parent)
    poly(f'lg{name}', circle_pts(0.36, 28, lx + 0.15, top - 0.08, 1, 0.8), M('lampglow', '#ffd98a', alpha=True), 0.0065, parent)
    poly(f'lb{name}', rrect(0.15, 0.035, 0.015, lx + 0.11, top - 0.01), M('lampbulb', '#e6e9ee'), 0.007, parent)


def mesh_fence(idx, parent, base=-0.95, top=-0.55, x0=-8, x1=8):
    poly(f'rail{idx}', [(x0, top - 0.01), (x1, top - 0.01), (x1, top - 0.05), (x0, top - 0.05)], M('fence', '#8a96a6'), 0.002, parent)
    k = 0; px = x0
    while px <= x1:
        poly(f'fp{idx}_{k}', [(px - 0.025, base - 0.02), (px + 0.025, base - 0.02), (px + 0.025, top + 0.01), (px - 0.025, top + 0.01)], M('fencepost', '#5d6878'), 0.003, parent); px += 1.25; k += 1
    hgt = top - 0.03 - base; k = 0; x = x0
    while x <= x1:
        for sgn in (1, -1):
            poly(f'fm{idx}_{k}_{sgn}', [(x, base), (x + 0.012, base), (x + 0.012 + sgn * hgt, base + hgt), (x + sgn * hgt, base + hgt)], M('fence', '#8a96a6'), 0.001, parent)
        x += 0.25; k += 1


def lawn(idx, r, top=-0.95, ground=-1.31):
    poly(f'grass{idx}', [(-15, top), (15, top), (15, ground), (-15, ground)], M('grass', '#4cbf73'), 0.035, r)
    poly(f'grassb{idx}', [(-15, top), (15, top), (15, top - 0.05), (-15, top - 0.05)], M('grass2', '#3fa863'), 0.036, r)
    poly(f'curb{idx}', [(-15, ground), (15, ground), (15, ground - 0.025), (-15, ground - 0.025)], M('curb', '#e6e1d8'), 0.037, r)
    poly(f'path{idx}', [(-15, ground - 0.025), (15, ground - 0.025), (15, -1.4), (-15, -1.4)], M('path', '#cfc6b8'), 0.037, r)


def tuft(cx, s, flip=1):
    pts = [(cx - 0.13 * s, 0)]
    for dx, h in [(-0.1, 0.16), (-0.06, 0.07), (-0.03, 0.24), (0.0, 0.08), (0.04, 0.2), (0.07, 0.06), (0.11, 0.14)]:
        pts.append((cx + dx * s, h * s)); pts.append((cx + (dx + 0.015) * s, 0.04 * s))
    pts.append((cx + 0.13 * s, 0))
    if flip < 0: pts = [(2 * cx - x, y) for x, y in pts][::-1]
    return pts


def parallax(groups, idx, amp=0.22, k={'far': 0.2, 'mid': 0.5, 'near': 0.8, 'ground': 1.0}):
    ph = idx * 1.7; o = [amp * math.sin(2 * math.pi * f / FPS / 13 + ph) for f in range(FRAMES)]
    for name, g in groups.items(): bake(g, 'location', 0, [v * k.get(name, 1.0) for v in o])
