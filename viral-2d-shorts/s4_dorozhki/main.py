# «Дорожки» — 30 с, 9:16. Четыре дорожки бассейна в разрезе: над водой — зал, под водой — плитка. Пловцы кролем в профиль
# (риг профиля уложен горизонтально: таз повёрнут на −90°), руки по кругу вокруг плеча, ноги — «ножницы».
# blender -b -noaudio -P main.py -- [--frames A-B|list] [--pct 50] [--out frames] [--save]
import sys, os, json, math, random
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(HERE, '..', 'lib')]
import bpy
import scene_setup as S
from scene_setup import FPS, FRAMES, emis, key_alpha, poly, empty, bake, circle_pts, rrect, capsule
import rigs, light, camera, typography as TY, rendering, lanes as LN, scenery as SC
from solver import sm, lerp, ramp, bump, mix2, blend, bake_rig, side_solve, hand_w, head_w

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
def arg(n, d=None): return argv[argv.index(n) + 1] if n in argv else d
sc = S.setup(int(arg('--pct', 100)), int(arg('--samples', 8)))
def T(f): return f / FPS

AX, WS, RS = -0.4, 0.4, 1.25               # якорь пловца в полосе, уровень воды, масштаб рига
DECK = 0.3                                 # высота бортика над водой (ед. рига)
T_GO = 1.95
ZL = [0.0, 0.95, 1.9, 2.85]                 # полосы ниже — выше по z: перекрывают ноги/брызги верхних
T_EXP0, T_EXP1 = 20.8, 22.3
TL0, TL1 = 22.4, 24.6
EV = []
light.DAY.update({'seafar': '#2f72ad', 'seahl': '#8fd0f0', 'sea1': '#1f7ab8', 'sea2': '#155b95', 'sea3': '#0d3c6b', 'isl': '#3d5a4f',
                  'lh': '#f4f1ea', 'lhr': '#e04848', 'gull': '#f6f8fb', 'fish': '#0f2f52'})
CAP = {'MOTIVATION': '#3BA7FF', 'EGO': '#FFD23A', 'DISCIPLINE': '#FFC21A', 'OBSESSION': '#FF3B3B'}
PI = math.pi


def integ(fn):
    out, acc = [], 0.0
    for f in range(FRAMES): out.append(acc); acc += fn(T(f)) / FPS
    return out


# ---------------- темп гребков (циклов/с: оба гребка) и скорость = 1.25 ед. за цикл
STOPS_E = [(3.9, 5.6), (7.2, 9.0)]
T_STOP_M, T_CRAMP = 9.9, 14.2
def w_m(t): return 1 - ramp(t, 9.35, 9.8)
def w_e(t): return (1 - max([bump(t, a - 0.25, a + 0.1, b - 0.1, b + 0.25) for a, b in STOPS_E] + [0])) * (1 - ramp(t, 9.8, 10.1))
def w_o(t): return 1 - ramp(t, T_CRAMP - 0.05, T_CRAMP + 0.12)
def c_m(t): return 0.0 if t < T_GO else (1.35 if t < 5.5 else lerp(1.35, 0.72, ramp(t, 5.5, 9.3))) * w_m(t)
def c_e(t): return 0.0 if t < T_GO else 0.72 * w_e(t)
def c_o(t): return 0.0 if t < T_GO else lerp(1.6, 1.95, ramp(t, 3, 12)) * w_o(t)
def c_d(t): return 0.0 if t < T_GO else 0.85 + 2.6 * bump(t, TL0, TL0 + 0.5, TL1 - 0.4, TL1 + 0.2)
CR = {'MOTIVATION': c_m, 'EGO': c_e, 'DISCIPLINE': c_d, 'OBSESSION': c_o}
WSW = {'MOTIVATION': w_m, 'EGO': w_e, 'DISCIPLINE': lambda t: 1.0, 'OBSESSION': w_o}
CYC = {k: integ(c) for k, c in CR.items()}
DIST = {k: [1.25 * x for x in CYC[k]] for k in CR}
WALL_M = DIST['MOTIVATION'][int(10.2 * FPS)] + 1.15
T_SEA = 23.15
WALL_D = DIST['DISCIPLINE'][int(T_SEA * FPS)] + 1.45
def meters(cn, f): return int(round(DIST[cn][min(FRAMES - 1, f)] * 10 / 10) * 10)


# ---------------- позы (координаты рига: 0 — уровень воды под тазом, x вперёд по ходу)
def stroke(u, S):
    """кисть по кругу у плеча: гребок под водой (60 %), пронос над водой согнутой рукой (40 %)"""
    u %= 1.0
    if u < 0.6: a = -PI * u / 0.6; r = 0.55 - 0.05 * math.sin(PI * u / 0.6)
    else: a = -PI - PI * (u - 0.6) / 0.4; r = 0.38 + 0.17 * abs(math.cos(a))
    return (S[0] + r * math.cos(a), S[1] + r * math.sin(a))


def swim(cyc, face=None, breath_every=1.0, px=0.0, kick=1.0, glide=0.0):
    py = -0.1 + 0.015 * math.sin(4 * PI * cyc)
    pr = -PI / 2 + 0.035 * math.sin(2 * PI * cyc)
    S = (px + 0.5 * math.cos(pr + PI / 2), py + 0.5 * math.sin(pr + PI / 2))
    hA, hB = stroke(cyc, S), stroke(cyc + 0.5, S)
    if glide: hA, hB = mix2(hA, (S[0] + 0.56, S[1] + 0.02), glide), mix2(hB, (S[0] + 0.55, S[1] - 0.03), glide)
    k = 0.09 * kick
    feet = {'A': (px - 0.89, py + k * math.sin(6 * PI * cyc)), 'B': (px - 0.88, py - k * math.sin(6 * PI * cyc))}
    b = (cyc / breath_every) % 1.0; br = bump(b, 0.45, 0.58, 0.78, 0.92) * (1 - glide)
    fc = dict(eyes=1.0, brow=0.1); fc.update(face or {}); fc['mouth'] = max(fc.get('mouth', 0), 0.75 * br)
    ch = side_solve(px, py + 0.04 * br, 0.0, {'A': hA, 'B': hB}, feet, 1, 0.25 + 0.75 * br, fc, 1.0,
                    {'pr': pr, 'elbow': {'A': (-0.25, 1), 'B': (-0.25, 1)}, 'knee': {'A': (0.1, -1), 'B': (0.1, -1)}})
    ch['footA'] = ch['footB'] = -1.45
    return ch


def tread(t, face=None, px=0.35, py=-0.55, hA=None, hB=None, tr=0.0, fx=1, elbow=None, feet=None, knee=None):
    S = (px, py + 0.5)
    hA = hA or (px + 0.33 + 0.08 * math.sin(t * 5), -0.16 + 0.03 * math.sin(t * 5 + 1))
    hB = hB or (px - 0.18 + 0.08 * math.sin(t * 5 + 2), -0.2)
    ft = feet or {'A': (px + 0.1 * math.sin(t * 4.5), py - 0.86), 'B': (px - 0.1 * math.sin(t * 4.5), py - 0.86)}
    ex = {'foot_ang': {'A': -0.6, 'B': -0.6}}
    if elbow: ex['elbow'] = elbow
    if knee: ex['knee'] = knee
    return side_solve(px, py + 0.02 * math.sin(t * 3), tr, {'A': hA, 'B': hB}, ft, fx, 0.0, face, 1.0, ex)


def supine(t, px, face=None):
    py = -0.06 + 0.015 * math.sin(t * 1.6)
    ch = side_solve(px, py, 0.0, {'A': (px - 0.12, py + 0.22), 'B': (px - 0.2, py + 0.2)}, {'A': (px + 0.9, py + 0.03), 'B': (px + 0.88, py - 0.02)},
                    1, -0.15, face, 1.0, {'pr': PI / 2, 'elbow': {'A': (0, 1), 'B': (0, 1)}, 'knee': {'A': (0, 1), 'B': (0, 1)}})
    ch['footA'] = ch['footB'] = -1.2
    return ch


def start_pose(cn, f):
    """до старта — скольжение вытянувшись; после — гребки"""
    t = T(f); g = 1 - ramp(t, T_GO, T_GO + 0.35)
    return g


# ---------------- MOTIVATION: рванул, выдохся, у бортика замёрз, вылез и сидит в полотенце
T_HOLD, T_PUSH, T_LIE = 10.25, 12.2, 12.85
def mot(f):
    t = T(f); cy = CYC['MOTIVATION'][f]; tired = ramp(t, 6.0, 9.5)
    face = dict(smile=0.8 * (1 - tired), brow=-0.5 * tired, eyes=1 - 0.3 * tired)
    a = swim(cy, face, 1.0 if tired < 0.5 else 0.5, glide=start_pose('m', f))
    if t < 9.6: return a
    w = WALL_M - DIST['MOTIVATION'][f]                         # бортик впереди (ед. рига от якоря)
    sh = 0.012 * math.sin(t * 55) * ramp(t, 10.3, 10.6)
    cold = dict(brow=-0.6, eyes=0.65, mouth=0.25 + 0.35 * abs(math.sin(t * 28)) * ramp(t, 10.3, 10.6))
    hold = tread(t, cold, px=w - 0.35 + sh, py=-0.5, hA=(w - 0.03, DECK + 0.01), hB=(w - 0.07, DECK), tr=-0.1,
                 feet={'A': (w - 0.5, -1.34), 'B': (w - 0.44, -1.36)})
    if t < T_PUSH: return blend(a, hold, ramp(t, 9.6, T_HOLD))
    push = side_solve(w + 0.02, 0.12, -0.95, {'A': (w + 0.3, DECK + 0.02), 'B': (w + 0.36, DECK + 0.02)}, {'A': (w - 0.18, -0.5), 'B': (w - 0.12, -0.56)},
                      1, 0.2, dict(brow=-0.4, eyes=0.7, mouth=0.4))
    lie = side_solve(w + 0.55 + sh, DECK + 0.19, 0.0, {'A': (w + 1.25, DECK + 0.07), 'B': (w + 1.2, DECK + 0.05)},
                     {'A': (w - 0.1, -0.05), 'B': (w - 0.05, -0.12)}, 1, 0.55, cold, 1.0,
                     {'pr': -PI / 2, 'knee': {'A': (0.3, 1), 'B': (0.3, 1)}, 'elbow': {'A': (0, -1), 'B': (0, -1)}})
    lie['footA'] = lie['footB'] = -1.2
    if t < T_LIE: return blend(blend(hold, push, ramp(t, T_PUSH - 0.4, T_PUSH)), lie, ramp(t, T_PUSH, T_LIE))
    return lie


# ---------------- EGO: плывёт для трибун — останавливается помахать и покрасоваться; зрители уходят — лёг на спину
T_FLOP_E = 10.8
def ego(f):
    t = T(f); cy = CYC['EGO'][f]; ws = w_e(t)
    a = swim(cy, dict(smile=0.6), 1.0, glide=start_pose('e', f))
    if t < 9.75 and ws > 0.999: return a
    wave = tread(t, dict(smile=0.95, look=(0.4, 0.7), eyes=1.05), py=-0.5,
                 hA=(0.48 + 0.1 * math.sin(t * 12), 0.47), elbow={'A': (1, -0.2)})
    flex = tread(t, dict(smile=1.0, brow=0.3, look=(0.3, 0.5)), py=-0.48, hA=(0.54, 0.26), hB=(0.22, 0.3),
                 elbow={'A': (1, -0.4), 'B': (-1, -0.4)})
    sad = tread(t, dict(brow=-0.5, eyes=0.9, look=(-0.2, 0.9), mouth=0.2), py=-0.6)
    if t < 6.5: return blend(a, wave, 1 - ws)
    if t < 9.75: return blend(a, flex, 1 - ws)
    if t < T_FLOP_E: return blend(a, sad, ramp(t, 9.8, 10.15))
    return blend(sad, supine(t, 0.45 + 0.05 * math.sin(t * 0.7), dict(eyes=0.5, brow=-0.3, look=(0, 0.5))), ramp(t, T_FLOP_E, T_FLOP_E + 0.5))


# ---------------- OBSESSION: на пределе, брызги; судорога — хватается за ногу, потом за дорожку
T_ROPE = 15.0
def obs(f):
    t = T(f); cy = CYC['OBSESSION'][f]
    a = swim(cy, dict(brow=1.0, mouth=0.35, eyes=1.1 + 0.15 * ramp(t, 9, 14)), 1.0, kick=1.6, glide=start_pose('o', f))
    if t < T_CRAMP: return a
    bob = 0.03 * math.sin(t * 7)
    pain = dict(mouth=0.95, eyes=0.25, brow=1.0)
    cramp = side_solve(0.42, -0.68 + bob, -0.5, {'A': (0.68, -0.8), 'B': (0.95 + 0.1 * math.sin(t * 14), 0.08 + 0.06 * math.sin(t * 11))},
                       {'A': (0.72, -1.06), 'B': (0.3, -1.38)}, 1, 0.3, pain, 1.0, {'knee': {'A': (1, 0.6), 'B': (1, 0.1)}, 'elbow': {'B': (0, -1)}})
    rope = side_solve(0.3, -0.72 + 0.6 * bob, -0.35, {'A': (0.62, -0.84), 'B': (0.2, 0.03)}, {'A': (0.68, -1.1), 'B': (0.22, -1.4)}, 1, 0.45,
                      dict(mouth=0.55, eyes=0.4, brow=0.9), 1.0, {'knee': {'A': (1, 0.6), 'B': (1, 0.1)}, 'elbow': {'B': (-0.5, -1)}})
    if t < T_ROPE: return blend(a, cramp, ramp(t, T_CRAMP, T_CRAMP + 0.25))
    return blend(cramp, rope, ramp(t, T_ROPE, T_ROPE + 0.4))


# ---------------- DISCIPLINE: ровно, вдох через 3 гребка; в таймлапсе — быстрее; бассейн становится морем
def dis(f):
    t = T(f); cy = CYC['DISCIPLINE'][f]
    return swim(cy, dict(brow=0.15, smile=0.25 * ramp(t, 25, 26)), 1.5, glide=start_pose('d', f))

SIM = {'MOTIVATION': mot, 'EGO': ego, 'DISCIPLINE': dis, 'OBSESSION': obs}
QUIT = {'MOTIVATION': T_LIE - 0.3, 'EGO': T_FLOP_E, 'OBSESSION': T_CRAMP + 0.6}


# ---------------- полоса
def M(n, c='#ff00ff', alpha=False): return SC.M(n, light.DAY.get(n, c), alpha)
def E(c): return emis('c_' + c, c)
def A(name, col, a):
    m = emis(name, col, alpha=True); key_alpha(m, a if isinstance(a, list) else [(0, a), (30, a)]); return m
def wrap(ob, period, speed, d, extra=None):
    bake(ob, 'location', 0, [-((speed * d[f] + (extra(T(f)) if extra else 0)) % period) for f in range(FRAMES)])
def rope_float(name, parent, x, col):
    poly(name, circle_pts(0.085, 18, 0, 0, 1.0, 0.75), E(col), 0.001, parent, (x, 0.0))
    poly(name + 'k', circle_pts(0.1, 18, 0, 0, 1.0, 0.75), E('#17121c'), 0.0, parent, (x, 0.0))


def hall(i, r, rnd, d, cname):
    """зал над водой: стена, окна (небо по времени суток), флажки; у EGO — трибуны"""
    g = empty(f'hall{i}', r, (0, 0, 0.02))
    poly(f'hwall{i}', [(-15, WS), (15, WS), (15, 1.4), (-15, 1.4)], E('#e3ebf0'), 0.0, g)
    poly(f'hgut{i}', [(-15, WS), (15, WS), (15, WS + 0.1), (-15, WS + 0.1)], E('#c3ced6'), 0.002, g)
    poly(f'hgut2{i}', [(-15, WS + 0.08), (15, WS + 0.08), (15, WS + 0.11), (-15, WS + 0.11)], E('#9fb0bd'), 0.003, g)
    if cname == 'EGO':
        st = empty(f'stands{i}', g, (0, 0, 0.004)); L = {'fans': []}
        for k, y in enumerate([0.55, 0.95]):
            poly(f'step{i}{k}', [(-15, y - 0.04), (15, y - 0.04), (15, y + 0.45), (-15, y + 0.45)], E(['#b9c4cd', '#9aa7b2'][k]), 0.0005 * k, st)
        for k in range(16):
            row = k % 2; x = -4.4 + k * 0.62 + rnd.uniform(-0.1, 0.1); y = [0.55, 0.95][row]
            fg = empty(f'fan{i}_{k}', st, (x, y, 0.01 - 0.002 * row)); fg.scale = (0.8, 0.8, 1)
            col = rnd.choice(['#e85d75', '#4aa3df', '#f2b134', '#6cc070', '#9b6bd6', '#ff8a3d', '#3fc1b0'])
            sk = rnd.choice(['#f2c29b', '#c98e66', '#e8b48c', '#8d5a3c'])
            poly(f'fanb{i}_{k}', rrect(0.24, 0.26, 0.09, 0, 0.13), E(col), 0.0, fg)
            poly(f'fanh{i}_{k}', circle_pts(0.085, 20, 0, 0.36), E(sk), 0.001, fg)
            poly(f'fanhr{i}_{k}', [(math.cos(a) * 0.088, 0.36 + math.sin(a) * 0.088) for a in [PI * j / 12 for j in range(13)]], E(rnd.choice(['#2b1d16', '#4a3020', '#1a1a1a', '#c9a15a'])), 0.002, fg)
            ar = empty(f'fana{i}_{k}', fg, (0, 0.2, -0.001))
            for sgn in (-1, 1):
                poly(f'fanarm{i}_{k}{sgn}', [(sgn * 0.08, 0), (sgn * 0.12, 0), (sgn * 0.2, 0.26), (sgn * 0.15, 0.27)], E(col), 0.0, ar)
                poly(f'fanhand{i}_{k}{sgn}', circle_pts(0.035, 10, sgn * 0.18, 0.28), E(sk), 0.0005, ar)
            L['fans'].append((fg, ar, rnd.uniform(9.3, 10.6), rnd.uniform(0, 6)))
        return g, L
    hw = empty(f'hallw{i}', g, (0, 0, 0.004))
    x = -9.0
    while x < 9.0:
        poly(f'win{i}_{x:.1f}', rrect(0.95, 0.52, 0.04, x, 1.04), E('#8a99a6'), 0.0, hw)
        poly(f'winp{i}_{x:.1f}', rrect(0.85, 0.42, 0.03, x, 1.04), M('sky_top', '#6fb6ff'), 0.001, hw)
        poly(f'winm{i}_{x:.1f}', [(x - 0.015, 0.83), (x + 0.015, 0.83), (x + 0.015, 1.25), (x - 0.015, 1.25)], E('#8a99a6'), 0.002, hw)
        x += 1.5
    x = -9.0; k = 0
    while x < 9.0:
        poly(f'pen{i}_{k}', [(x, 0.68), (x + 0.2, 0.68), (x + 0.1, 0.54)], E(['#e84a5f', '#ffffff', '#3b82c4'][k % 3]), 0.003, hw); x += 0.25; k += 1
    poly(f'penl{i}', [(-9, 0.68), (9, 0.68), (9, 0.695), (-9, 0.695)], E('#5d6878'), 0.0035, hw)
    wrap(hw, 1.5, 0.5 * RS, d)
    return g, {}


def pool_bg(i, r, d):
    """вода, плитка, дно, блики"""
    g = empty(f'pbg{i}', r, (0, 0, 0.02))
    poly(f'pw1{i}', [(-15, WS), (15, WS), (15, -0.4), (-15, -0.4)], E('#4cc4ec'), 0.0, g)
    poly(f'pw2{i}', [(-15, -0.4), (15, -0.4), (15, -1.4), (-15, -1.4)], E('#33a9dc'), 0.0, g)
    poly(f'pfl{i}', [(-15, -1.2), (15, -1.2), (15, -1.4), (-15, -1.4)], E('#9ad8ef'), 0.002, g)
    poly(f'pfl2{i}', [(-15, -1.2), (15, -1.2), (15, -1.235), (-15, -1.235)], E('#1f4d7a'), 0.003, g)
    tl = empty(f'tiles{i}', g, (0, 0, 0.001))
    for k in range(48): poly(f'tv{i}_{k}', [(-8.4 + k * 0.35, WS), (-8.39 + k * 0.35 + 0.012, WS), (-8.39 + k * 0.35 + 0.012, -1.2), (-8.4 + k * 0.35, -1.2)], E('#6dd0f0'), 0.0, tl)
    for y in (0.0, -0.4, -0.8): poly(f'th{i}_{y}', [(-15, y), (15, y), (15, y - 0.012), (-15, y - 0.012)], E('#6dd0f0'), 0.0, g, (0, 0))
    wrap(tl, 0.35, 0.85 * RS, d)
    ca = empty(f'caus{i}', g, (0, 0, 0.004))
    for k in range(9):
        x0 = -8 + k * 1.9; pts = [(x0 + 0.05 * j, 0.18 - 0.06 * math.sin(j * 0.9) - 0.03 * (k % 3)) for j in range(20)]
        poly(f'cs{i}_{k}', pts + [(p[0], p[1] - 0.025) for p in pts][::-1], A('caust', '#ffffff', 0.22), 0.0, ca)
    wrap(ca, 1.9, 0.85 * RS, d, lambda t: 0.25 * t)
    return g


def build_lane(i, cname, yc):
    rnd = random.Random(31 + i * 7); r = LN.root(i, yc); r.location.z = ZL[i]; L = {'root': r}
    d = DIST[cname]
    L['hall'], extra = hall(i, r, rnd, d, cname); L.update(extra)
    L['pbg'] = pool_bg(i, r, d)
    # пробковая дорожка за пловцом
    rp = empty(f'rope{i}', r, (AX, WS, 0.1)); rp.scale = (RS, RS, 1); L['rope'] = rp
    cols = ['#2f6fd6', '#2f6fd6', '#ffffff', '#ffffff'] if cname != 'OBSESSION' else ['#e0453e', '#e0453e', '#ffffff', '#ffffff']
    for k in range(-60, 64): rope_float(f'rf{i}_{k}', rp, k * 0.2, cols[k % 4])
    poly(f'rcord{i}', [(-12, -0.01), (13, -0.01), (13, 0.01), (-12, 0.01)], E('#17121c'), -0.001, rp)
    bake(rp, 'location', 0, [AX - RS * (d[f] % 0.8) for f in range(FRAMES)])
    # прокрутка: бортик (у MOTIVATION), вода спереди
    scr = empty(f'scr{i}', r, (AX, WS, 0.12)); scr.scale = (RS, RS, 1); L['scr'] = scr
    bake(scr, 'location', 0, [AX - RS * d[f] for f in range(FRAMES)])
    s_end = {'MOTIVATION': WALL_M}.get(cname, 80.0)
    wov = empty(f'wov{i}', r, (AX, WS, 0.6)); wov.scale = (RS, RS, 1); L['wov'] = wov
    xs = [-14 + 0.1 * k for k in range(int((s_end + 14) / 0.1) + 1)] + [s_end]
    top = [(x, 0.035 * math.sin(x * 5.3) + 0.02 * math.sin(x * 11.7 + 1)) for x in xs]
    poly(f'wov_p{i}', top + [(s_end, -2.2), (-14, -2.2)], A('wfront', '#1f95d6', 0.4), 0.0, wov)
    poly(f'wov_l{i}', top + [(p[0], p[1] - 0.022) for p in top][::-1], A('wline', '#ffffff', 0.85), 0.001, wov)
    bake(wov, 'location', 0, [AX - RS * d[f] + 0.06 * math.sin(T(f) * 1.4 + i) for f in range(FRAMES)])
    if cname == 'MOTIVATION':
        deck(f'mw{i}', scr, WALL_M)
    an = empty(f'anchor{i}', r, (AX, WS, 0.3)); an.scale = (RS, RS, 1); L['anchor'] = an
    LN.frame(i, r); LN.label(i, cname, r)
    return L


def deck(name, parent, x0, up=None, dn=None):
    """торец бассейна: бетон ниже воды, бортик с плиткой и стартовая тумба"""
    gu = empty(name + '_u', parent, (x0, 0, 0)); gd = empty(name + '_d', parent, (x0, 0, 0))
    poly(name + '_wall', [(0, DECK - 0.06), (20, DECK - 0.06), (20, -1.62), (0, -1.62)], E('#b7c3cc'), 0.0, gd)
    for k in range(5): poly(name + f'_wt{k}', [(0, -0.3 * k - 0.1), (20, -0.3 * k - 0.1), (20, -0.3 * k - 0.115), (0, -0.3 * k - 0.115)], E('#a3b0ba'), 0.001, gd)
    poly(name + '_edge', [(-0.03, -0.02), (0.02, -0.02), (0.02, -1.62), (-0.03, -1.62)], E('#8796a3'), 0.002, gd)
    poly(name + '_deck', [(-0.06, DECK), (20, DECK), (20, DECK - 0.12), (-0.06, DECK - 0.12)], E('#f4f7f9'), 0.003, gu)
    poly(name + '_cop', rrect(0.2, 0.12, 0.05, 0.03, DECK - 0.04), E('#ffffff'), 0.004, gu)
    poly(name + '_copk', rrect(0.24, 0.15, 0.06, 0.03, DECK - 0.04), E('#8796a3'), 0.0035, gu)
    poly(name + '_blk', [(1.75, DECK), (2.35, DECK), (2.35, DECK + 0.42), (1.7, DECK + 0.5)], E('#e9eef2'), 0.002, gu)
    poly(name + '_blkk', [(1.72, DECK), (2.38, DECK), (2.38, DECK + 0.45), (1.67, DECK + 0.54)], E('#5d6878'), 0.0015, gu)
    return gu, gd


lanes, riders, chans = {}, {}, {}
LN.background()
for i, (cname, yc) in enumerate(LN.LANES):
    L = build_lane(i, cname, yc)
    R = rigs.build_side(cname, L['anchor'], 0.0)
    # купальный вид: кожа вместо футболки, босые ноги, шапочка, очки
    p = rigs.PALETTES[cname]
    def setm(n, c): bpy.data.objects[n].data.materials[0] = E(c)
    setm(f'{cname}_torso', p['skin']); setm(f'{cname}_uarmA', p['skin']); setm(f'{cname}_uarmB', p['skin2'])
    setm(f'{cname}_footA', p['skin']); setm(f'{cname}_footB', p['skin2']); setm(f'{cname}_hair', CAP[cname])
    for n in (f'{cname}_soleA', f'{cname}_soleB', f'{cname}_bolt', f'{cname}_num'):
        if n in bpy.data.objects: bpy.data.objects[n].scale = (0, 0, 0)
    hd = R['head']
    poly(f'{cname}_gstrap', rrect(0.3, 0.03, 0.012, -0.03, 0.03), E('#1d2633'), 0.0752, hd)
    poly(f'{cname}_grim', rrect(0.1, 0.085, 0.035, 0.11, 0.025), E('#1d2633'), 0.0755, hd)
    poly(f'{cname}_glens', rrect(0.075, 0.06, 0.025, 0.112, 0.025), E('#7fd8ff'), 0.0757, hd)
    ch = [SIM[cname](f) for f in range(FRAMES)]
    bake_rig(R, ch, bake, front=False)
    lanes[cname], riders[cname], chans[cname] = L, R, ch

# ---------------- брызги от входа кисти в воду и пена от ног
def splashes(i, cname, size=1.0, slots=4):
    L = lanes[cname]; an = L['anchor']; ch = chans[cname]; cy = CYC[cname]; ww = WSW[cname]
    evs = []
    for f in range(1, FRAMES):
        if ww(T(f)) < 0.6 or T(f) < T_GO: continue
        for side, off in (('A', 0.0), ('B', 0.5)):
            if math.floor(cy[f] + off) > math.floor(cy[f - 1] + off):
                hx, hy = hand_w(ch[f], side); evs.append((T(f), hx, side))
    rr = random.Random(500 + i)
    drops = []
    for s in range(slots):
        for k in range(6):
            ob = poly(f'drop{i}_{s}_{k}', circle_pts(0.04 * size * rr.uniform(0.7, 1.2), 10), E('#eafaff'), 0.35, an); drops.append((s, k, ob, rr.uniform(-0.9, 0.7), rr.uniform(1.3, 2.3)))
    pos = {id(o): ([0.0] * FRAMES, [0.0] * FRAMES, [0.0] * FRAMES) for _, _, o, _, _ in drops}
    for j, (t0, hx, side) in enumerate(evs):
        s = j % slots
        for (ss, k, ob, vx, vy) in drops:
            if ss != s: continue
            X, Y, Sc = pos[id(ob)]
            for f in range(int(t0 * FPS), min(FRAMES, int((t0 + 0.42) * FPS))):
                u = T(f) - t0; X[f] = hx + vx * size * u; Y[f] = 0.02 + vy * size * u - 9.0 * u * u; Sc[f] = (1 - u / 0.42) * (1 if Y[f] > -0.05 else 0)
    for (_, _, ob, _, _) in drops:
        X, Y, Sc = pos[id(ob)]; bake(ob, 'location', 0, X); bake(ob, 'location', 1, Y); bake(ob, 'scale', 0, Sc); bake(ob, 'scale', 1, Sc)
    foam = empty(f'foam{i}', an, (0, 0, 0.36))
    for k, (dx, rr_) in enumerate([(-0.95, 0.09), (-0.82, 0.07), (-1.06, 0.06), (-0.7, 0.05)]):
        poly(f'foamc{i}_{k}', circle_pts(rr_ * size, 14), A('foam', '#ffffff', 0.8), 0.0, foam, (dx, 0.03))
    fs = [ww(T(f)) * (0.75 + 0.25 * math.sin(T(f) * 23)) * (1 if T(f) > T_GO else 0) for f in range(FRAMES)]
    bake(foam, 'scale', 0, fs); bake(foam, 'scale', 1, fs)
    return evs
SPL = {}
for i, (cname, _) in enumerate(LN.LANES):
    SPL[cname] = splashes(i, cname, {'OBSESSION': 1.5, 'EGO': 0.8}.get(cname, 1.0), 5 if cname == 'OBSESSION' else 4)
    for (t0, hx, side) in SPL[cname]: EV.append([t0, 'stroke', cname])

# ---------------- MOTIVATION: полотенце и «брр»
mt = riders['MOTIVATION']['torso']
tw = empty('towel', mt, (0, 0, 0.02))
poly('towel_k', [(-0.3, 0.66), (0.12, 0.71), (0.19, 0.57), (0.0, 0.5), (-0.24, -0.05), (-0.34, 0.02)], E('#17121c'), 0.0, tw)
poly('towel_p', [(-0.27, 0.63), (0.11, 0.67), (0.15, 0.57), (-0.01, 0.52), (-0.22, -0.01), (-0.3, 0.04)], E('#f4f1ea'), 0.001, tw)
for k, y in enumerate((0.38, 0.2)): poly(f'towel_s{k}', [(-0.27, y + 0.06), (-0.12, y + 0.06), (-0.16, y), (-0.29, y)], E('#3BA7FF'), 0.002, tw)
LN.show(tw, lambda t: ramp(t, T_PUSH + 0.35, T_PUSH + 0.55))
brr = TY.text('brr', 'БРРР!', 0.34, '#bfe9ff', lanes['MOTIVATION']['root'], (AX + 2.4, 1.0), 0.7, outline=0.03)
LN.show(brr, lambda t: bump(t, 10.4, 10.55, 11.9, 12.1) * (1 + 0.06 * math.sin(t * 40)))
EV += [[10.15, 'wall_touch', 'MOTIVATION'], [10.45, 'shiver', 'MOTIVATION'], [T_PUSH - 0.2, 'climb', 'MOTIVATION'], [T_PUSH + 0.4, 'towel', 'MOTIVATION']]

# ---------------- EGO: трибуны ликуют на остановках, потом расходятся
le = lanes['EGO']
for (fg, ar, t_leave, ph) in le['fans']:
    cheer = [max(bump(T(f), a, a + 0.3, b - 0.2, b + 0.1) for a, b in STOPS_E) for f in range(FRAMES)]
    bake(ar, 'scale', 1, [0.25 + 0.75 * c for c in cheer]); bake(ar, 'scale', 0, [1.0] * FRAMES)
    y0 = fg.location.y; x0 = fg.location.x
    bake(fg, 'location', 1, [y0 + 0.04 * cheer[f] * abs(math.sin(T(f) * 9 + ph)) - 0.25 * ramp(T(f), t_leave, t_leave + 0.4) for f in range(FRAMES)])
    sc_ = [1 - ramp(T(f), t_leave + 0.15, t_leave + 0.4) for f in range(FRAMES)]
    bake(fg, 'scale', 0, sc_); bake(fg, 'scale', 1, sc_)
bake(bpy.data.objects['stands1'], 'location', 0, [-0.5 * RS * DIST['EGO'][f] for f in range(FRAMES)])
EV += [[a + 0.1, 'cheer', 'EGO'] for a, b in STOPS_E] + [[9.4, 'crowd_leave', 'EGO'], [T_FLOP_E + 0.3, 'flop', 'EGO']]
EV += [[T_CRAMP, 'cramp', 'OBSESSION'], [T_CRAMP + 0.5, 'whistle', 'OBSESSION'], [T_ROPE + 0.3, 'rope', 'OBSESSION']]

# ---------------- DISCIPLINE: море за бассейном, торец бассейна раскрывается, всё разъезжается
dl = lanes['DISCIPLINE']; dr = dl['root']; rnd2 = random.Random(77)
dl['sun'], dl['moon'] = SC.sky(2, dr, rnd2, sun_x=2.4, moon_x=1.3); SC.clouds(2, dr, rnd2, 3, (0.7, 1.2))
sea = empty('sea', dr, (0, 0, 0.008))
poly('seafar', [(-15, WS), (15, WS), (15, WS + 0.2), (-15, WS + 0.2)], M('seafar'), 0.0, sea)
poly('seahl', [(-15, WS + 0.2), (15, WS + 0.2), (15, WS + 0.215), (-15, WS + 0.215)], M('seahl'), 0.001, sea)
isl = empty('isl', sea, (2.0, WS + 0.2, 0.002))
poly('isl_p', [(-0.9, 0), (-0.5, 0.18), (-0.1, 0.26), (0.4, 0.2), (0.9, 0)], M('isl'), 0.0, isl)
poly('lh_t', [(0.05, 0.2), (0.17, 0.2), (0.15, 0.62), (0.07, 0.62)], M('lh'), 0.001, isl)
for k, y in enumerate((0.3, 0.46)): poly(f'lh_r{k}', [(0.055, y), (0.165, y), (0.162, y + 0.07), (0.058, y + 0.07)], M('lhr'), 0.002, isl)
poly('lh_top', [(0.04, 0.62), (0.18, 0.62), (0.11, 0.72)], M('lhr'), 0.002, isl)
lhl = poly('lh_light', circle_pts(0.05, 14, 0.11, 0.65), E('#ffe27a'), 0.003, isl)
LN.show(lhl, lambda t: 1.0 if (light.sunh(t) < 0 and (t * 1.2) % 1 < 0.5) else 0.0)
gulls = []
for k in range(3):
    g = empty(f'gull{k}', sea, (0, 0.85 + 0.2 * k, 0.003))
    for sgn in (-1, 1): poly(f'gullw{k}{sgn}', [(0, 0), (sgn * 0.16, 0.07), (sgn * 0.2, 0.05), (sgn * 0.15, 0.04)], M('gull'), 0.0, g)
    x0 = 1.0 + 1.3 * k; bake(g, 'location', 0, [((x0 - 0.12 * T(f) - 0.3 * RS * DIST['DISCIPLINE'][f] + 3) % 7) - 3 for f in range(FRAMES)])
    bake(g, 'location', 1, [0.85 + 0.2 * k + 0.04 * math.sin(T(f) * 2 + k) for f in range(FRAMES)])
    bake(g, 'scale', 1, [1 + 0.5 * math.sin(T(f) * 9 + k) for f in range(FRAMES)])
under = empty('under', dr, (0, 0, 0.008))
poly('sea1', [(-15, WS), (15, WS), (15, -0.45), (-15, -0.45)], M('sea1'), 0.0, under)
poly('sea2', [(-15, -0.45), (15, -0.45), (15, -1.45), (-15, -1.45)], M('sea2'), 0.0, under)
rays = A('rays', '#ffffff', [(0, 0.1), (22.4, 0.1), (24.6, 0.06), (25.3, 0.03), (26.4, 0.13), (30, 0.13)])
RAYS = [(-2.4 + 1.3 * k) for k in range(5)]
def ray_x(x0, y): return x0 - 0.12 + (WS - y) * 0.04, x0 + 0.12 + (WS - y) * 0.103
for k, x0 in enumerate(RAYS):                 # лучи: в полосе и продолжение вниз (растёт вместе с раскрытием)
    (a0, b0), (a1, b1) = ray_x(x0, WS), ray_x(x0, -1.39)
    poly(f'rayp{k}', [(a0, WS), (b0, WS), (b1, -1.39), (a1, -1.39)], rays, 0.001, under)
for k in range(4):
    fsh = empty(f'fish{k}', under, (0, -0.25 - 0.34 * k, 0.002)); s_ = 0.7 + 0.25 * (k % 2)
    poly(f'fishb{k}', circle_pts(0.13 * s_, 16, 0, 0, 1.0, 0.45), M('fish'), 0.0, fsh)
    poly(f'fisht{k}', [(0.1 * s_, 0), (0.24 * s_, 0.08 * s_), (0.24 * s_, -0.08 * s_)], M('fish'), 0.0, fsh)
    x0 = 3 - 1.7 * k; bake(fsh, 'location', 0, [((x0 - 0.35 * T(f) - 0.6 * RS * DIST['DISCIPLINE'][f] + 3.5) % 7.5) - 3.5 for f in range(FRAMES)])
# торец бассейна у D — раскрывается, когда D подплывает; зал улетает вверх, бассейн уходит вниз
du, dd = deck('dw', dl['scr'], WALL_D)
op = [ramp(T(f), T_SEA - 0.3, T_SEA + 0.3) for f in range(FRAMES)]
bake(du, 'location', 1, [9.0 * v for v in op]); bake(dd, 'location', 1, [-9.0 * v for v in op])
bake(dl['hall'], 'location', 1, [7.0 * ramp(T(f), T_SEA - 0.15, T_SEA + 0.45) for f in range(FRAMES)])
for ob in (dl['pbg'], dl['rope']):
    bake(ob, 'location', 1, [(WS if ob is dl['rope'] else 0.0) - 7.0 * ramp(T(f), T_SEA - 0.15, T_SEA + 0.45) for f in range(FRAMES)])
# продолжение сцены вверх и вниз — дорастает, пока полоса раскрывается
eu = empty('ext_up', dr, (0, 1.39, 0.0)); ed = empty('ext_dn', dr, (0, -1.39, 0.0))
poly('ext_sky', [(-15, 0), (15, 0), (15, 4.3), (-15, 4.3)], M('sky_top', '#6fb6ff'), 0.0, eu)
rs_ = random.Random(907)
for k in range(20): poly(f'starx{k}', circle_pts(0.016 + rs_.random() * 0.022, 8), M('stars', '#ffffff', alpha=True), 0.0034, eu, (rs_.uniform(-3.0, 3.2), rs_.uniform(0.15, 3.8)))
hx_ = empty('hall_ext', eu, (0, 0, 0.025))
poly('hall_extp', [(-15, -0.02), (15, -0.02), (15, 4.3), (-15, 4.3)], E('#e3ebf0'), 0.0, hx_)
poly('hall_ceil', [(-15, 3.4), (15, 3.4), (15, 4.3), (-15, 4.3)], E('#c9d3db'), 0.001, hx_)
for k in range(9): poly(f'lamp{k}', rrect(0.5, 0.1, 0.04, -3 + k * 1.0, 3.3), E('#fff6d8'), 0.002, hx_)
for k in range(4): poly(f'banner{k}', rrect(0.75, 0.42, 0.04, -1.8 + k * 1.5, 1.2), E(['#e84a5f', '#3b82c4', '#f2b134', '#2fa36b'][k]), 0.002, hx_)
bake(hx_, 'location', 1, [7.0 * ramp(T(f), T_SEA - 0.15, T_SEA + 0.45) for f in range(FRAMES)])
poly('ext_sea', [(-15, 0.02), (15, 0.02), (15, -4.0), (-15, -4.0)], M('sea3'), 0.0, ed)
for k, x0 in enumerate(RAYS):
    (a0, b0), (a1, b1) = ray_x(x0, -1.39), ray_x(x0, -5.39)
    poly(f'rayx{k}', [(a0, 0.0), (b0, 0.0), (b1, -4.0), (a1, -4.0)], rays, 0.001, ed)
dx_ = empty('pool_ext', ed, (0, 0, 0.025))
poly('pool_extp', [(-15, 0.02), (15, 0.02), (15, -4.0), (-15, -4.0)], E('#8d99a6'), 0.0, dx_)
for k in range(8): poly(f'pex{k}', [(-15, -0.25 - 0.45 * k), (15, -0.25 - 0.45 * k), (15, -0.27 - 0.45 * k), (-15, -0.27 - 0.45 * k)], E('#7c8894'), 0.001, dx_)
bake(dx_, 'location', 1, [-7.0 * ramp(T(f), T_SEA - 0.15, T_SEA + 0.45) for f in range(FRAMES)])
sv = [sm((T(f) - 21.05) / (T_EXP1 - 21.05)) for f in range(FRAMES)]
for e_ in (eu, ed): bake(e_, 'scale', 1, sv); bake(e_, 'scale', 0, [1.0 if v > 0 else 0.0 for v in sv])
LN.expand(2, dr, AX + 1.2, T_EXP0, T_EXP1, None, S=2.2, yto=-1.9, z=3.8, z0=ZL[2])
bake(bpy.data.objects['sep2'], 'scale', 1, [1.0 if T(f) < T_EXP0 + 0.1 else 0.0 for f in range(FRAMES)])
EV += [[T_SEA - 0.3, 'sea', 'DISCIPLINE']]

# ---------------- статусы, затемнение
TAGS = {'MOTIVATION': f'ЗАМЁРЗ\nНА {meters("MOTIVATION", int(T_STOP_M * FPS))} М', 'EGO': 'ЗРИТЕЛИ\nУШЛИ',
        'OBSESSION': f'СУДОРОГА\nНА {meters("OBSESSION", int(T_CRAMP * FPS))} М'}
for i, (cname, _) in enumerate(LN.LANES):
    if cname == 'DISCIPLINE': LN.dim_keys(i, None); continue
    LN.tag(i, cname, lanes[cname]['root'], TAGS[cname], QUIT[cname] + 0.3, 0.55, pos=(-2.7, -0.55) if cname == 'MOTIVATION' else (2.8, -0.55))
    LN.dim_keys(i, QUIT[cname] + 0.3, ret=None)
poly('mask_bottom', [(-8, -5.64), (8, -5.64), (8, -12), (-8, -12)], E('#0b0910'), 3.77)

# ---------------- текст
def valD(t):
    f = min(FRAMES - 1, int(t * FPS)); m = DIST['DISCIPLINE'][f] * 10
    m += 9000 * ramp(t, TL0, TL1) + 400 * max(0.0, t - TL1)
    return int(round(m / 10) * 10)
lab, val = LN.counter('ПРОПЛЫЛ', '0 М', beat=T_SEA, lab_col='#ffffff', lab_outline=0.03)
lab.location.z = val.location.z = 4.6
LN.hook('КТО ПРОПЛЫВЁТ\nДАЛЬШЕ ВСЕХ?'); LN.start()
LN.final('fin1', 'ОНИ ПЛЫЛИ\nДО БОРТИКА.', 4.35, 0.9, '#ffffff', 26.6, z=5.0)
LN.final('fin2', 'ОН — ДАЛЬШЕ.', 2.55, 1.05, '#ffd23a', 27.8, 0.06, z=5.0)
EV += [[1.93, 'start', ''], [T_EXP0, 'whoosh', ''], [T_EXP1, 'boom', ''], [TL0, 'fast', ''], [26.6, 'hit', ''], [27.8, 'hit2', '']]

# ---------------- свет, камера
light.apply(); light.sky_bodies([dl])
camera.build(punches=[(2.0, 0.5), (T_CRAMP, 0.35), (T_EXP1, 0.45), (T_SEA, 0.55), (27.8, 0.35)])
json.dump({'events': sorted(EV), 'quit': QUIT}, open(os.path.join(HERE, 'events.json'), 'w'), ensure_ascii=False)
if '--save' in argv: bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, 'dorozhki.blend'))
def before(f):
    t = T(f); TY.set_body(val, f'{valD(t):,} М'.replace(',', ' ')); TY.set_body(lab, 'ОТКРЫТОЕ МОРЕ' if t > T_SEA else 'ПРОПЛЫЛ')
spec = arg('--frames')
if spec:
    fl = list(range(*[int(v) + k for k, v in enumerate(spec.split('-'))])) if '-' in spec and ',' not in spec else [int(x) for x in spec.split(',')]
    rendering.render_frames(fl, os.path.join(HERE, arg('--out', 'frames')), before)
print('OK', {k: round(v, 2) for k, v in QUIT.items()}, 'WALL_M', round(WALL_M, 1), 'WALL_D', round(WALL_D, 1), 'tags', TAGS)
