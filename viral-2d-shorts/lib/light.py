# Свет для 2D = цвет слоёв. Два расписания: время суток (день → закат → ночь, таймлапс суток, рассвет) и сезон
# (лето → осень → зима → весна). Цвет каждого материала — функция времени, ключи на каждом кадре.
import math, bpy
from scene_setup import emis, hex2lin, FPS, FRAMES

STATES = ['day', 'gold', 'sunset', 'dusk', 'night', 'dawn', 'morning']
# расписание суток: (секунда, состояние)
TOD = [(0, 'day'), (8, 'day'), (12, 'gold'), (15.5, 'sunset'), (18.5, 'dusk'), (21, 'night'), (22.5, 'night'),
       (22.85, 'day'), (23.2, 'night'), (23.55, 'day'), (23.9, 'night'), (24.25, 'day'), (24.6, 'night'), (24.95, 'day'),
       (25.3, 'night'), (25.75, 'dawn'), (26.6, 'morning'), (30, 'morning')]
SEASON = [(0, 'summer'), (22.7, 'summer'), (23.25, 'autumn'), (23.9, 'autumn'), (24.35, 'winter'), (25.15, 'winter'), (25.7, 'spring'), (30, 'spring')]

SKY = {   # верх, низ, горизонт, облака, солнце
    'day':     ['#5aa9f5', '#bfe3ff', '#e8f6ff', '#ffffff', '#fff3c2'],
    'gold':    ['#6f8fd8', '#ffd3a1', '#ffe0a8', '#fff1dd', '#ffe08a'],
    'sunset':  ['#4b3f8f', '#ff9a6b', '#ffc07a', '#ffc9a8', '#ffb05c'],
    'dusk':    ['#24264f', '#7a4a7a', '#c46b6b', '#8f7aa8', '#ff8f5c'],
    'night':   ['#0c1230', '#1b2347', '#2a2f57', '#3a4166', '#ff8f5c'],
    'dawn':    ['#5b6fb5', '#ffb38a', '#ffd59a', '#ffd6c2', '#ffc27a'],
    'morning': ['#7fb6ee', '#cfe8ff', '#fff1d6', '#ffffff', '#fff1c2'],
}
TINT = {'day': (1, 1, 1), 'gold': (1.0, 0.93, 0.8), 'sunset': (0.95, 0.7, 0.62), 'dusk': (0.52, 0.44, 0.6),
        'night': (0.25, 0.28, 0.44), 'dawn': (0.92, 0.75, 0.68), 'morning': (1.0, 0.97, 0.93)}
LIT = {'day': 0, 'gold': 0, 'sunset': 0.45, 'dusk': 0.9, 'night': 1, 'dawn': 0.35, 'morning': 0}
SUNH = {'day': 1, 'gold': 0.6, 'sunset': 0.2, 'dusk': -0.4, 'night': -1, 'dawn': 0.1, 'morning': 0.75}
ALPHA_TOD = {'stars': {'night': 1, 'dusk': 0.45}, 'lampglow': {'sunset': 0.1, 'dusk': 0.25, 'night': 0.32, 'dawn': 0.08}}
# дневные цвета слоёв (тонируются по времени суток); сезонные — по сезону
DAY = {'city': '#a9b8c9', 'city2': '#c2b3a6', 'city3': '#9aa7bf', 'roof': '#6f7a8c', 'trunk': '#6b4a35', 'pole': '#2d3442',
       'fence': '#8a96a6', 'fencepost': '#5d6878', 'mat': '#c0563f', 'matline': '#d97a5f', 'path': '#cfc6b8', 'curb': '#e6e1d8',
       'post': '#3b4252', 'lampbulb': '#e6e9ee', 'tripod': '#22252e', 'bench': '#7b5a3c', 'benchleg': '#2d3442',
       'fanbody1': '#ef476f', 'fanbody2': '#118ab2', 'fanbody3': '#06d6a0', 'fanbody4': '#ffd166', 'fanskin': '#e8b48c', 'weed': '#4f9a4a', 'weed2': '#6db35d',
       'web': '#e8eef5', 'phoneback': '#2a2d36'}
SEAS = {   # лето, осень, зима, весна
    'tree':   ['#3fae6a', '#e0892e', '#93a3b5', '#6fcf7c'],
    'treehi': ['#5cc985', '#f2b14a', '#c9d6e3', '#9be3a0'],
    'grass':  ['#4cbf73', '#a7a03f', '#e8f0f7', '#5fcf6f'],
    'grass2': ['#3fa863', '#8f8a33', '#d3dee9', '#4fbc60'],
}
SEASONS = ['summer', 'autumn', 'winter', 'spring']
ALPHA_SEAS = {'snowcap': [0, 0, 1, 0], 'blossom': [0, 0, 0, 1], 'snowmat': [0, 0, 0.92, 0]}


def h2s(h): h = h.lstrip('#'); return [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
def s2l(c): return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def sched(sch, t):
    """(состояние_a, состояние_b, вес) для момента t"""
    for (t0, a), (t1, b) in zip(sch, sch[1:]):
        if t0 <= t <= t1:
            u = (t - t0) / (t1 - t0) if t1 > t0 else 0
            return a, b, u * u * (3 - 2 * u)
    return sch[-1][1], sch[-1][1], 0


def mixv(va, vb, u): return [x + (y - x) * u for x, y in zip(va, vb)]


def tod_vec(t, table):
    a, b, u = sched(TOD, t); return mixv(table(a), table(b), u)


def seas_vec(t, table):
    a, b, u = sched(SEASON, t); return mixv(table(a), table(b), u)


def tint(t): return tod_vec(t, lambda s: list(TINT[s]))
def sunh(t): return tod_vec(t, lambda s: [SUNH[s]])[0]


def bake_color(mat, fn):
    nt = mat.node_tree
    if nt.animation_data is None: nt.animation_data_create()
    if nt.animation_data.action is None: nt.animation_data.action = bpy.data.actions.new(mat.name + '_nt')
    act = nt.animation_data.action; path = f'nodes["{mat["em"]}"].inputs[0].default_value'
    vals = [fn(f / FPS) for f in range(FRAMES)]
    for i in range(3):
        fc = act.fcurves.find(path, index=i)
        if fc: act.fcurves.remove(fc)
        fc = act.fcurves.new(path, index=i); fc.keyframe_points.add(FRAMES)
        co = []
        for f, v in enumerate(vals): co += [f, s2l(max(0, min(1, v[i])))]
        fc.keyframe_points.foreach_set('co', co); fc.keyframe_points.foreach_set('interpolation', [1] * FRAMES); fc.update()


def bake_alpha(mat, fn):
    nt = mat.node_tree
    if nt.animation_data is None: nt.animation_data_create()
    if nt.animation_data.action is None: nt.animation_data.action = bpy.data.actions.new(mat.name + '_nt')
    act = nt.animation_data.action; path = f'nodes["{mat["mix"]}"].inputs[0].default_value'
    fc = act.fcurves.find(path, index=0)
    if fc: act.fcurves.remove(fc)
    fc = act.fcurves.new(path, index=0); fc.keyframe_points.add(FRAMES)
    co = []
    for f in range(FRAMES): co += [f, max(0, min(1, fn(f / FPS)))]
    fc.keyframe_points.foreach_set('co', co); fc.keyframe_points.foreach_set('interpolation', [1] * FRAMES); fc.update()


def apply():
    names = {m.name for m in bpy.data.materials}
    for i, key in enumerate(['sky_top', 'sky_bot', 'sky_hor', 'cloud', 'sun']):
        if key in names: bake_color(bpy.data.materials[key], lambda t, i=i: tod_vec(t, lambda s: h2s(SKY[s][i])))
    for key, col in DAY.items():
        if key in names: bake_color(bpy.data.materials[key], lambda t, c=h2s(col): [x * k for x, k in zip(c, tint(t))])
    for key, cols in SEAS.items():
        if key in names: bake_color(bpy.data.materials[key], lambda t, cols=cols: [x * k for x, k in zip(seas_vec(t, lambda s: h2s(cols[SEASONS.index(s)])), tint(t))])
    if 'window' in names:
        bake_color(bpy.data.materials['window'], lambda t: mixv([x * k for x, k in zip(h2s('#c7d6e6'), tint(t))], h2s('#ffd47a'), tod_vec(t, lambda s: [LIT[s]])[0]))
    for key, tab in ALPHA_TOD.items():
        if key in names: bake_alpha(bpy.data.materials[key], lambda t, tab=tab: tod_vec(t, lambda s: [tab.get(s, 0)])[0])
    for key, al in ALPHA_SEAS.items():
        if key in names: bake_alpha(bpy.data.materials[key], lambda t, al=al: seas_vec(t, lambda s: [al[SEASONS.index(s)]])[0])
    for key, col in {'snowcap': '#f4f8fc', 'snowmat': '#f4f8fc', 'blossom': '#ffb3cf'}.items():
        if key in names: bake_color(bpy.data.materials[key], lambda t, c=h2s(col): [x * k for x, k in zip(c, tint(t))])


def sky_bodies(lanes):
    """солнце и луна поднимаются/опускаются вслед за высотой солнца по расписанию суток"""
    from scene_setup import bake
    ys = [-0.75 + 1.55 * max(0, min(1, (sunh(f / FPS) + 0.25) / 1.25)) for f in range(FRAMES)]
    ym = [-0.75 + 1.65 * max(0, min(1, (-sunh(f / FPS) + 0.05) / 1.0)) for f in range(FRAMES)]
    for L in lanes:
        bake(L['sun'], 'location', 1, ys); bake(L['moon'], 'location', 1, ym)


def tinted(mat, a, b=None, k=None):
    """цвет a (или смесь a→b по k(t)), тонированный временем суток"""
    ca, cb = h2s(a), h2s(b or a)
    bake_color(mat, lambda t: [x * kk for x, kk in zip(mixv(ca, cb, k(t) if k else 0.0), tint(t))])
