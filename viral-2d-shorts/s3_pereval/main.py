# «Перевал» — 30 с, 9:16. Четверо едут на велосипедах в гору. Профиль, педали по ИК, дорога прокручивается.
# blender -b -noaudio -P main.py -- [--frames A-B|list] [--pct 50] [--out frames] [--save]
import sys, os, json, math, random
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(HERE, '..', 'lib')]
import bpy
import scene_setup as S
from scene_setup import FPS, FRAMES, emis, key_alpha, poly, empty, bake, circle_pts, rrect
import rigs, light, camera, typography as TY, rendering, lanes as LN, scenery as SC, bike as BK
from solver import sm, lerp, ramp, bump, mix2, blend, bake_rig, side_solve, hand_w, head_w
from rigs import ANKLE_H

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
def arg(n, d=None): return argv[argv.index(n) + 1] if n in argv else d
sc = S.setup(int(arg('--pct', 100)), int(arg('--samples', 8)))
def T(f): return f / FPS

GROUND, XR = -1.25, -0.9                    # точка дороги под кареткой на экране полосы
ZL = [0.0, 0.95, 1.9, 2.85]                 # полосы ниже — выше по z: перекрывают «хвосты» дороги верхних
T_GO = 1.95
T_EXP0, T_EXP1 = 20.8, 22.3
TL0, TL1 = 22.4, 24.6
EV = []
light.DAY.update({'mtn': '#7d8fb0', 'mtn2': '#6a7b9c', 'snowpk': '#eef3f8', 'asphalt': '#3b3f48', 'roadline': '#f2efe8', 'dirt': '#7a5f43',
                  'pine': '#2f7d5a', 'pine2': '#276a4c', 'rail': '#c9ced6', 'railpost': '#8a8f99', 'signw': '#f4f1ea', 'signpost': '#5d6878',
                  'rock': '#8b8f99', 'cloudsea': '#ffffff', 'cloudsea2': '#dfe6f2', 'drone': '#2a2c33'})
FRAMEC = {'MOTIVATION': '#3BA7FF', 'EGO': '#8E4DFF', 'DISCIPLINE': '#FFC21A', 'OBSESSION': '#FF3B3B'}


def integ(fn):
    out, acc = [], 0.0
    for f in range(FRAMES): out.append(acc); acc += fn(T(f)) / FPS
    return out


# ---------------- скорость и каденс (об/с) каждого
def v_m(t): return 0.3 if t < T_GO else (1.7 if t < 5.5 else lerp(1.7, 0.45, ramp(t, 5.5, 10.0))) * (1 - ramp(t, 10.1, 10.6))
def c_m(t): return 0.5 if t < T_GO else (1.9 if t < 5.5 else lerp(1.55, 0.55, ramp(t, 5.5, 10.0))) * (1 - ramp(t, 10.1, 10.5))
def v_e(t): return (0.3 if t < T_GO else 0.85) * (1 - ramp(t, T_DRONE + 0.35, T_DRONE + 0.75))
def c_e(t): return (0.5 if t < T_GO else 0.9) * (1 - ramp(t, T_DRONE + 0.3, T_DRONE + 0.6))
def v_o(t): return (0.3 if t < T_GO else lerp(1.6, 1.85, ramp(t, 3, 12))) * (1 - ramp(t, T_CHAIN + 0.1, T_CHAIN + 0.6))
def c_o(t):
    if t < T_GO: return 0.5
    if t < T_CHAIN: return lerp(2.1, 2.35, ramp(t, 3, 12))
    return 4.2 * (1 - ramp(t, T_CHAIN + 0.15, T_CHAIN + 0.4))      # цепь лопнула: педали провернулись вхолостую
def v_d(t):
    if t < T_GO: return 0.3
    return 1.0 + 6.0 * bump(t, TL0, TL0 + 0.6, TL1 - 0.4, TL1 + 0.2) - 1.0 * ramp(t, TL1 + 0.3, T_STOP_D)
def c_d(t):
    if t < T_GO: return 0.5
    return (1.25 + 2.8 * bump(t, TL0, TL0 + 0.6, TL1 - 0.4, TL1 + 0.2)) * (1 - ramp(t, TL1 + 0.3, T_STOP_D - 0.3))
T_DRONE, T_CHAIN, T_STOP_D = 9.9, 14.2, 25.3
VEL = {'MOTIVATION': (v_m, c_m), 'EGO': (v_e, c_e), 'DISCIPLINE': (v_d, c_d), 'OBSESSION': (v_o, c_o)}
DIST = {k: integ(v) for k, (v, c) in VEL.items()}
THETA = {k: [-2 * math.pi * x for x in integ(c)] for k, (v, c) in VEL.items()}
S_TOP = DIST['DISCIPLINE'][int((TL1 + 0.15) * FPS)]          # перевал: D переваливает через гребень к концу таймлапса


# ---------------- профиль дороги (уклон растёт; у DISCIPLINE — гребень перевала)
def grade(s, top=None):
    g = 0.07 + 0.11 * sm((s - 2) / 14)
    if top is not None: g = g * (1 - sm((s - top + 1.6) / 2.4)) - 0.06 * sm((s - top) / 2.0)
    return g
def profile(top=None, s0=-14.0, s1=60.0, ds=0.1):
    ss, hs, h = [], [], 0.0; s = s0
    while s <= s1: ss.append(s); hs.append(h); h += grade(s, top) * ds; s += ds
    off = hs[ss.index(min(ss, key=lambda q: abs(q)))]
    return ss, [x - off for x in hs]
PROF = {cn: profile(S_TOP if cn == 'DISCIPLINE' else None) for cn, _ in LN.LANES}
def hgt(cn, s):
    ss, hs = PROF[cn]; i = max(0, min(len(ss) - 2, int((s - ss[0]) / 0.1))); u = (s - ss[i]) / 0.1
    return lerp(hs[i], hs[i + 1], u)
K_ALT = 2400 / hgt('DISCIPLINE', S_TOP)
def alt(cn, s): return int(round(hgt(cn, s) * K_ALT / 10) * 10)


# ---------------- позы гонщика в координатах велосипеда
def ride(th, stand=0.0, face=None, hA=None, hB=None, lunge=0.0):
    pA, pB = BK.pedals(th)
    feet = {'A': (pA[0] - 0.03, pA[1] + 0.065), 'B': (pB[0] - 0.03, pB[1] + 0.065)}
    px = lerp(-0.19, -0.02, stand) + lunge; py = lerp(0.99 + 0.008 * math.sin(2 * th), 1.1 - 0.035 * abs(math.sin(th)), stand)
    tr = lerp(-0.72, -0.6, stand) - 0.2 * lunge
    ex = {'foot_ang': {'A': -0.15 + 0.12 * math.cos(th), 'B': -0.15 - 0.12 * math.cos(th)}}
    return side_solve(px, py, tr, {'A': hA or BK.HOODS, 'B': hB or (BK.HOODS[0] - 0.02, BK.HOODS[1])}, feet, 1, 0.42 + 0.1 * stand, face, 1.0, ex)


def foot_down(face=None, hA=None):
    """остановился: ближняя нога на земле, сидит на раме"""
    pA, pB = BK.pedals(0.0)
    return side_solve(-0.1, 0.98, -0.45, {'A': hA or BK.HOODS, 'B': (BK.HOODS[0] - 0.02, BK.HOODS[1])}, {'A': (0.12, ANKLE_H), 'B': (pB[0] - 0.03, pB[1] + 0.065)}, 1, 0.3, face)


def prone(px, face=None):
    return side_solve(px, 0.17, -1.52, {'A': (px + 1.02, 0.09), 'B': (px + 0.98, 0.11)}, {'A': (px - 0.86, 0.09), 'B': (px - 0.83, 0.13)}, 1, 0.25, face)


def sit_ground(px, t, face=None):
    return side_solve(px, 0.24, 0.12, {'A': (px + 0.36, 0.78 + 0.01 * math.sin(t * 2)), 'B': (px + 0.34, 0.5)}, {'A': (px + 0.62, 0.07), 'B': (px + 0.55, 0.06)}, 1, -0.45, face,
                      1.0, {'knee': {'A': (0.2, 1), 'B': (0.2, 1)}})


# ---------------- MOTIVATION: рванул стоя, выдохся, развернулся и укатил вниз
T_STOP_M, T_TURN_M = 10.6, 11.4
def mot(f):
    t = T(f); th = THETA['MOTIVATION'][f]; tired = ramp(t, 6.0, 10.0)
    face = dict(smile=0.9 * (1 - tired), brow=-0.5 * tired, eyes=1 - 0.35 * tired, mouth=0.3 * tired)
    if t < T_STOP_M - 0.3: return ride(th, 1.0 - ramp(t, 5.2, 5.8) if t >= T_GO else 0.0, face)
    if t < T_TURN_M + 0.4: return blend(ride(th, 0.0, face), foot_down(dict(brow=-0.5, eyes=0.6, mouth=0.2)), ramp(t, T_STOP_M - 0.3, T_STOP_M + 0.1))
    return blend(foot_down(dict(brow=-0.3, eyes=0.7)), ride(0.0, 0.0, dict(smile=0.7, eyes=0.8)), ramp(t, T_TURN_M + 0.4, T_TURN_M + 0.7))

# ---------------- EGO: дрон снимает, машет ему; дрон сел и упал — EGO садится на обочину с телефоном
WAVES = [(4.6, 6.0), (7.4, 8.4)]
T_OFF_E = T_DRONE + 1.4
def ego(f):
    t = T(f); th = THETA['EGO'][f]
    if t < T_DRONE + 0.6:
        wv = max([bump(t, a, a + 0.3, b - 0.3, b) for a, b in WAVES] + [0])
        hA = mix2(BK.HOODS, (0.5 + 0.06 * math.sin(t * 12), 1.62), wv)
        look = 0.6 * wv + 0.8 * bump(t, T_DRONE - 0.5, T_DRONE - 0.3, T_DRONE + 0.3, T_DRONE + 0.5)
        return ride(th, 0.0, dict(smile=0.5 + 0.45 * wv, look=(0.5, look), mouth=0.6 * bump(t, T_DRONE + 0.2, T_DRONE + 0.3, 30, 31)), hA=hA)
    a = foot_down(dict(mouth=0.5, eyes=1.2, brow=0.6, look=(0.8, -0.4)))
    if t < T_OFF_E: return blend(ride(th, 0.0, dict(mouth=0.6)), a, ramp(t, T_DRONE + 0.6, T_DRONE + 0.95))
    return blend(a, sit_ground(-0.85, t, dict(eyes=0.6, look=(0.6, -0.8), brow=-0.3)), ramp(t, T_OFF_E, T_OFF_E + 0.6))

# ---------------- OBSESSION: всё время стоя и на тяжёлой передаче — цепь лопнула, полёт через руль
T_CRASH = T_CHAIN + 0.35
def obs(f):
    t = T(f); th = THETA['OBSESSION'][f]
    face = dict(brow=1.0, mouth=0.4, eyes=1 + 0.2 * ramp(t, 9, 14))
    if t < T_CHAIN: return ride(th, 1.0 if t >= T_GO - 0.2 else 0.0, face)
    if t < T_CRASH: return ride(th, 1.0, dict(brow=1.0, mouth=0.7, eyes=1.3), lunge=0.2 * ramp(t, T_CHAIN, T_CRASH))
    a = ride(THETA['OBSESSION'][int(T_CRASH * FPS)], 1.0, dict(mouth=0.7, eyes=1.3), lunge=0.2)
    b = prone(1.45, dict(eyes=0.15, mouth=0.3))
    k = ramp(t, T_CRASH, T_CRASH + 0.5); ch = blend(a, b, k)
    ch['pelvis.y'] += 0.55 * math.sin(math.pi * min(1, max(0, (t - T_CRASH) / 0.5)))
    return ch

# ---------------- DISCIPLINE: сидя, ровный каденс; в таймлапсе — серпантин летит; на перевале — встаёт и поднимает кулак
def dis(f):
    t = T(f); th = THETA['DISCIPLINE'][f]; face = dict(brow=0.15)
    if t < T_STOP_D - 0.3: return ride(th, 0.0, face)
    a = foot_down(dict(smile=0.4)); w = ramp(t, T_STOP_D - 0.3, T_STOP_D + 0.1)
    if t < T_STOP_D + 0.7: return blend(ride(th, 0.0, face), a, w)
    up = ramp(t, T_STOP_D + 0.7, T_STOP_D + 1.1)
    b = side_solve(-0.05, 1.0, -0.2, {'A': (0.05, 2.08), 'B': (BK.HOODS[0] - 0.02, BK.HOODS[1])}, {'A': (0.12, ANKLE_H), 'B': (-0.05, 0.36)}, 1, 0.15,
                   dict(smile=0.85, eyes=0.85), 1.0, {'elbow': {'A': (-1, 0.3)}})
    return blend(a, b, up)

SIM = {'MOTIVATION': mot, 'EGO': ego, 'DISCIPLINE': dis, 'OBSESSION': obs}
QUIT = {'MOTIVATION': T_TURN_M + 0.6, 'EGO': T_OFF_E + 0.3, 'OBSESSION': T_CRASH + 0.6}
STOPPOS = {'MOTIVATION': DIST['MOTIVATION'][int(T_TURN_M * FPS)]}


# ---------------- полоса: небо, горы, холмы, облака; дорога (рельеф прокручивается)
def M(n, c='#ff00ff', alpha=False): return SC.M(n, light.DAY.get(n, c), alpha)
def pine(name, parent, x, y, s, z):
    poly(name + 't', [(x - 0.035 * s, y), (x + 0.035 * s, y), (x + 0.035 * s, y + 0.2 * s), (x - 0.035 * s, y + 0.2 * s)], M('trunk', '#6b4a35'), z, parent)
    for k, (w, y0, y1) in enumerate([(0.42, 0.15, 0.6), (0.34, 0.42, 0.85), (0.24, 0.66, 1.05)]):
        poly(f'{name}c{k}', [(x - w * s, y + y0 * s), (x + w * s, y + y0 * s), (x, y + y1 * s)], M('pine' if k % 2 == 0 else 'pine2'), z + 0.0005 * k, parent)
        poly(f'{name}s{k}', [(x - w * 0.45 * s, y + (y1 - (y1 - y0) * 0.45) * s), (x + w * 0.45 * s, y + (y1 - (y1 - y0) * 0.45) * s), (x, y + y1 * s)], M('snowcap', '#f4f8fc', True), z + 0.0004 + 0.0005 * k, parent)


def build_lane(i, cname, yc):
    rnd = random.Random(61 + i * 9); r = LN.root(i, yc); r.location.z = ZL[i]; L = {'root': r, 'groups': {}}
    L['sun'], L['moon'] = SC.sky(i, r, rnd, sun_x=2.6 if i != 2 else 1.9, moon_x=-2.2 if i != 2 else 0.9); SC.clouds(i, r, rnd, 3, (0.6, 1.15))
    d = DIST[cname]; hs = [hgt(cname, x) for x in d]
    far = empty(f'far{i}', r, (0, 0, 0.02)); mid = empty(f'mid{i}', r, (0, 0, 0.03))
    x = -7.0
    while x < 9.0:                      # дальние горы со снежными шапками
        w, hh = rnd.uniform(1.6, 2.6), rnd.uniform(1.2, 1.9); col = rnd.choice(['mtn', 'mtn2'])
        poly(f'mt{i}_{x:.1f}', [(x - w, -1.4), (x + w, -1.4), (x + 0.1, -0.85 + hh), (x - 0.1, -0.85 + hh)], M(col), 0.0, far)
        poly(f'mts{i}_{x:.1f}', [(x - w * 0.24, -0.85 + hh - 0.38), (x + w * 0.24, -0.85 + hh - 0.38), (x + 0.1, -0.85 + hh), (x - 0.1, -0.85 + hh)], M('snowpk'), 0.001, far)
        x += w * rnd.uniform(0.9, 1.3)
    bake(far, 'location', 0, [-0.04 * v for v in d]); bake(far, 'location', 1, [-0.1 * v for v in hs])
    x = -9.0
    while x < 26.0:                     # холмы с соснами
        w = rnd.uniform(1.4, 2.4); top = rnd.uniform(-0.55, -0.15)
        poly(f'hl{i}_{x:.1f}', [(x - w, -1.6)] + [(x + w * math.cos(a), top + 0.35 * math.sin(a)) for a in [math.pi * (1 - k / 12) for k in range(13)]] + [(x + w, -1.6)], M('grass', '#4cbf73'), 0.0, mid)
        for j in range(2): pine(f'hp{i}_{x:.1f}_{j}', mid, x + rnd.uniform(-w * 0.5, w * 0.5), top - 0.05, rnd.uniform(0.45, 0.6), 0.002)
        x += w * rnd.uniform(1.0, 1.4)
    bake(mid, 'location', 0, [-0.22 * v for v in d]); bake(mid, 'location', 1, [-0.3 * v for v in hs])
    # рельеф: прокручивается так, что точка под гонщиком всегда в (XR, GROUND)
    terr = empty(f'terr{i}', r, (0, 0, 0.05)); L['terr'] = terr
    ss, hp = PROF[cname]; step = 4
    top_pts = [(ss[k], hp[k]) for k in range(0, len(ss), step)]
    poly(f'dirt{i}', top_pts + [(ss[-1], min(hp) - 5), (ss[0], min(hp) - 5)], M('dirt'), 0.0, terr)
    poly(f'road{i}', top_pts + [(p[0], p[1] - 0.09) for p in top_pts][::-1], M('asphalt'), 0.002, terr)
    poly(f'grassedge{i}', [(p[0], p[1] - 0.09) for p in top_pts] + [(p[0], p[1] - 0.16) for p in top_pts][::-1], M('grass2', '#3fa863'), 0.001, terr)
    poly(f'rline{i}', top_pts + [(p[0], p[1] - 0.012) for p in top_pts][::-1], M('roadline'), 0.003, terr)
    s = -12.0
    while s < (S_TOP + 14 if cname == 'DISCIPLINE' else 40):     # отбойник и сосны за дорогой, указатели высоты
        h0 = hgt(cname, s)
        poly(f'rp{i}_{s:.1f}', rrect(0.04, 0.3, 0.01, s, h0 + 0.15), M('railpost'), -0.03, terr)
        s += 0.9
    rail = [(q, hgt(cname, q) + 0.26) for q in [x_ * 0.5 for x_ in range(-24, int((S_TOP + 14) * 2))]]
    poly(f'rail{i}', rail + [(p[0], p[1] - 0.06) for p in rail][::-1], M('rail'), -0.029, terr)
    s = -11.0
    while s < (S_TOP + 14 if cname == 'DISCIPLINE' else 40):
        pine(f'rpn{i}_{s:.1f}', terr, s + rnd.uniform(-0.4, 0.4), hgt(cname, s) + 0.05, rnd.uniform(0.75, 1.05), -0.04)
        s += rnd.uniform(1.8, 3.2)
    for k, s in enumerate([x_ * 6.0 + 3.0 for x_ in range(-1, 8)]):
        if cname == 'DISCIPLINE' and s > S_TOP - 2: break
        g = empty(f'alts{i}_{k}', terr, (s, hgt(cname, s), -0.035))
        poly(f'altp{i}_{k}', rrect(0.04, 0.62, 0.01, 0, 0.31), M('signpost'), 0.0, g)
        poly(f'altb{i}_{k}', rrect(0.62, 0.26, 0.04, 0, 0.66), M('signw'), 0.001, g)
        TY.text(f'altt{i}_{k}', f'{max(0, alt(cname, s)):,} м'.replace(',', ' '), 0.13, '#17121c', g, (0, 0.66), 0.002, outline=0)
    xs = [XR - v for v in d]; ys = [GROUND - h for h in hs]
    bake(terr, 'location', 0, xs); bake(terr, 'location', 1, ys)
    LN.frame(i, r); LN.label(i, cname, r)
    return L


lanes, riders, chans, bikes = {}, {}, {}, {}
LN.background()
for i, (cname, yc) in enumerate(LN.LANES):
    L = build_lane(i, cname, yc)
    B = BK.build(f'bike_{cname}', L['root'], FRAMEC[cname], 0.15)
    R = rigs.build_side(cname, B['root'], -0.025)
    ch = [SIM[cname](f) for f in range(FRAMES)]
    if cname != 'DISCIPLINE':
        for f in range(FRAMES):
            if T(f) >= 21.4: ch[f]['pelvis.s'] = 0.0
    bake_rig(R, ch, bake, front=False)
    th = THETA[cname]; dd = DIST[cname]
    BK.bake_bike(B, th, dd)
    # положение и наклон велосипеда по уклону; MOTIVATION — разворот и спуск
    xs, ys, rs, sx = [], [], [], []
    for f in range(FRAMES):
        t = T(f); s_r = dd[f]
        if cname == 'MOTIVATION' and t > T_TURN_M:
            back = sum(min(3.2, 4.0 * max(0, T(g) - T_TURN_M - 0.4)) for g in range(int(T_TURN_M * FPS), f)) / FPS
            s_r = STOPPOS['MOTIVATION'] - back
            xs.append(XR + (s_r - dd[f])); ys.append(GROUND + hgt(cname, s_r) - hgt(cname, dd[f]))
            u = (t - T_TURN_M) / 0.35; sx.append(1.0 if u < 0 else (-1.0 if u > 1 else math.copysign(max(0.3, abs(math.cos(math.pi * u))), 0.5 - u)))
        else:
            xs.append(XR); ys.append(GROUND); sx.append(1.0)
        rs.append(math.atan(grade(s_r, S_TOP if cname == 'DISCIPLINE' else None)))
        if t >= 21.4 and cname != 'DISCIPLINE': sx[-1] = 0.0
    bake(B['root'], 'location', 0, xs); bake(B['root'], 'location', 1, ys); bake(B['root'], 'rotation_euler', 2, rs)
    bake(B['root'], 'scale', 0, sx); bake(B['root'], 'scale', 1, [0.0 if (T(f) >= 21.4 and cname != 'DISCIPLINE') else 1.0 for f in range(FRAMES)])
    lanes[cname], riders[cname], chans[cname], bikes[cname] = L, R, ch, B
bake(riders['OBSESSION']['tail'], 'rotation_euler', 2, [0.25 * math.sin(T(f) * 14) for f in range(FRAMES)])

# ---------------- EGO: велосипед падает набок, когда он слезает; дрон
eb = bikes['EGO']['body']; LN.show(eb, lambda t: 1.0)
bake(eb, 'scale', 1, [1 - 0.85 * ramp(T(f), T_OFF_E + 0.2, T_OFF_E + 0.45) for f in range(FRAMES)])
er = lanes['EGO']['root']; drone = empty('drone', er, (0, 0, 0.5))
poly('drone_b', rrect(0.26, 0.08, 0.03), M('drone'), 0.0, drone)
poly('drone_ink', rrect(0.3, 0.12, 0.05), emis('c_#17121c', '#17121c'), -0.001, drone)
for sgn in (1, -1):
    poly(f'drone_arm{sgn}', BK.seg_pts((0, 0), (sgn * 0.2, 0.05), 0.025), M('drone'), -0.0005, drone)
    pr = poly(f'drone_prop{sgn}', rrect(0.2, 0.02, 0.01, sgn * 0.2, 0.08), emis('c_#c9ced6', '#c9ced6'), 0.001, drone)
    bake(pr, 'scale', 0, [abs(math.sin(T(f) * 60 + sgn)) * (1 if T(f) < T_DRONE + 0.1 else 0.15) for f in range(FRAMES)])
poly('drone_cam', circle_pts(0.03, 12, -0.08, -0.06), emis('c_#111111', '#111111'), 0.001, drone)
led = poly('drone_led', circle_pts(0.022, 10, 0.1, 0.0), emis('c_#ff2a2a', '#ff2a2a'), 0.002, drone)
LN.show(led, lambda t: 1.0 if (t < T_DRONE - 1.2 and (t * 1.5) % 1 < 0.5) or (T_DRONE - 1.2 <= t < T_DRONE and (t * 6) % 1 < 0.5) else 0.0)
dxs, dys, drs = [], [], []
xl = XR + 0.95; land_y = None
for f in range(FRAMES):
    t = T(f)
    if t < T_DRONE:
        dxs.append(XR + 1.15 + 0.12 * math.sin(t * 1.3)); dys.append(GROUND + 2.15 + 0.07 * math.sin(t * 2.1)); drs.append(0.12 + 0.05 * math.sin(t * 1.7))
    else:
        u = t - T_DRONE; x0 = XR + 1.15 + 0.12 * math.sin(T_DRONE * 1.3); y0 = GROUND + 2.15 + 0.07 * math.sin(T_DRONE * 2.1)
        de = DIST['EGO'][f] - DIST['EGO'][int(T_DRONE * FPS)]
        xg = x0 + 0.3 * min(u, 0.55) - de; yg = GROUND + hgt('EGO', DIST['EGO'][f] + (xg - XR)) - hgt('EGO', DIST['EGO'][f]) + 0.06
        dxs.append(xg); dys.append(max(yg, y0 - 4.9 * u * u)); drs.append(0.12 + 2.5 * min(u, 0.55))
bake(drone, 'location', 0, dxs); bake(drone, 'location', 1, dys); bake(drone, 'rotation_euler', 2, drs)
LN.show(drone, lambda t: 1.0 if t < 21.4 else 0.0)
T_DLAND = T_DRONE + math.sqrt(2 * 2.1 / 9.8)
spark = emis('sparkm', '#ffd23a', alpha=True); light.bake_alpha(spark, lambda t: bump(t, T_DLAND, T_DLAND + 0.03, T_DLAND + 0.2, T_DLAND + 0.45))
for k in range(6):
    a = math.pi * (0.15 + 0.7 * k / 5); sp = poly(f'spark{k}', BK.seg_pts((0, 0), (0.18 * math.cos(a), 0.18 * math.sin(a)), 0.02), spark, 0.6, drone)
phone = poly('e_phone', rrect(0.07, 0.12, 0.015), M('drone'), 0.006, riders['EGO']['handA'])
poly('e_phone_s', rrect(0.05, 0.09, 0.01), emis('c_#8fd3ff', '#8fd3ff'), 0.001, phone)
LN.show(phone, lambda t: ramp(t, T_OFF_E + 0.4, T_OFF_E + 0.6) * (1 if t < 21.4 else 0))
EV += [[T_DRONE - 1.2, 'beep', 'EGO'], [T_DRONE, 'power_off', 'EGO'], [T_DLAND, 'drone_crash', 'EGO'], [T_DRONE + 0.35, 'brake', 'EGO'], [T_OFF_E + 0.35, 'bike_fall', 'EGO']]

# ---------------- OBSESSION: цепь рвётся, велосипед встаёт на переднее колесо и падает набок
ob_ = bikes['OBSESSION']; obody = ob_['body']
LN.show(ob_['chain'], lambda t: 1.0 if t < T_CHAIN else 0.0)
for k in range(2):
    pc = poly(f'chainbit{k}', BK.seg_pts((0, 0), (0.3, 0.0), 0.016), emis('c_#3b3e46', '#3b3e46'), 0.004, ob_['root'])
    vx, vy = (-1.2, 1.6) if k == 0 else (0.8, 2.0)
    bake(pc, 'location', 0, [-0.25 + vx * max(0, T(f) - T_CHAIN) for f in range(FRAMES)])
    bake(pc, 'location', 1, [0.32 + vy * max(0, T(f) - T_CHAIN) - 4.9 * max(0, T(f) - T_CHAIN) ** 2 for f in range(FRAMES)])
    bake(pc, 'rotation_euler', 2, [9 * max(0, T(f) - T_CHAIN) * (1 if k else -1) for f in range(FRAMES)])
    LN.show(pc, lambda t: 1.0 if T_CHAIN <= t < T_CHAIN + 0.8 else 0.0)
pivot = BK.FRONT[0]; lx, ly, rr_ = [], [], []
for f in range(FRAMES):
    t = T(f); a = -0.45 * bump(t, T_CRASH - 0.05, T_CRASH + 0.2, T_CRASH + 0.35, T_CRASH + 0.6)
    lx.append(pivot - pivot * math.cos(a)); ly.append(-pivot * math.sin(a)); rr_.append(a)
bake(obody, 'location', 0, lx); bake(obody, 'location', 1, ly); bake(obody, 'rotation_euler', 2, rr_)
bake(obody, 'scale', 1, [1 - 0.85 * ramp(T(f), T_CRASH + 0.55, T_CRASH + 0.75) for f in range(FRAMES)])
oan = ob_['root']
for k in range(3):
    stv = poly(f'dizzy{k}', [(0, 0.06), (0.018, 0.018), (0.06, 0), (0.018, -0.018), (0, -0.06), (-0.018, -0.018), (-0.06, 0), (-0.018, 0.018)], emis('c_#ffd23a', '#ffd23a'), 0.4, oan)
    xs, ys, ss = [], [], []
    for f in range(FRAMES):
        t = T(f); a = t * 5 + k * 2.09; hx, hy = head_w(chans['OBSESSION'][f])
        xs.append(hx + 0.24 * math.cos(a)); ys.append(hy + 0.25 + 0.06 * math.sin(a)); ss.append(ramp(t, T_CRASH + 0.6, T_CRASH + 0.8) * (1 if t < 21.4 else 0))
    bake(stv, 'location', 0, xs); bake(stv, 'location', 1, ys); bake(stv, 'scale', 0, ss); bake(stv, 'scale', 1, ss)
EV += [[T_CHAIN, 'chain_snap', 'OBSESSION'], [T_CRASH + 0.45, 'crash', 'OBSESSION'], [T_CRASH + 0.7, 'bike_fall', 'OBSESSION']]
EV += [[T_STOP_M - 0.3, 'brake', 'MOTIVATION'], [T_TURN_M + 0.5, 'freewheel', 'MOTIVATION']]

# ---------------- DISCIPLINE: перевал — табличка, море облаков под вершиной, небо на весь экран
dl = lanes['DISCIPLINE']; terr = dl['terr']; dr = dl['root']; htop = hgt('DISCIPLINE', S_TOP)
sg = empty('passsign', terr, (S_TOP + 1.9, hgt('DISCIPLINE', S_TOP + 1.9), -0.02))
for sx_ in (-0.32, 0.32): poly(f'pspost{sx_}', rrect(0.05, 1.0, 0.01, sx_, 0.5), M('signpost'), 0.0, sg)
poly('psboard_ink', rrect(0.98, 0.5, 0.05, 0, 0.95), emis('c_#17121c', '#17121c'), 0.0005, sg)
poly('psboard', rrect(0.92, 0.44, 0.045, 0, 0.95), emis('c_#2f6fb5', '#2f6fb5'), 0.001, sg)
TY.text('pstext', 'ПЕРЕВАЛ\n2 400 м', 0.13, '#ffffff', sg, (0, 0.95), 0.002, outline=0)
flag = poly('flag', [(0, 0), (0.3, -0.07), (0, -0.14)], emis('c_#ff3b6b', '#ff3b6b'), 0.003, sg, (0.32, 1.12))
bake(flag, 'scale', 1, [1 + 0.15 * math.sin(T(f) * 9) for f in range(FRAMES)])
# море облаков: слой между дальними горами и холмами; поднимается во время таймлапса — вершины гор торчат из облаков
def bank(name, mat, top, amp, per, z, ph=0.0):
    pts = []; x = -9.0
    while x <= 9.0 + per:
        for k in range(9):
            a = math.pi * k / 8; pts.append((x + per * k / 8, top + amp * math.sin(a) * (0.75 + 0.25 * math.sin(x * 1.7 + ph))))
        x += per
    return poly(name, pts + [(9.0 + per, -6.0), (-9.0, -6.0)], mat, z, csea)
csea = empty('csea', dr, (0, -4.0, 0.04))
bank('csea_b', M('cloudsea2', '#dfe6f2'), 0.16, 0.22, 0.9, 0.0, 1.3)
bank('csea_f', M('cloudsea', '#ffffff'), 0.0, 0.18, 0.7, 0.001)
dD = DIST['DISCIPLINE']
bake(csea, 'location', 1, [lerp(-4.0, -1.0, sm((T(f) - TL0 - 0.2) / (TL1 - TL0 - 0.1))) for f in range(FRAMES)])
bake(csea, 'location', 0, [-((0.12 * dD[f] + 0.04 * T(f)) % 6.3) for f in range(FRAMES)])
# небо над полосой дорастает до верха кадра, пока полоса раскрывается
skx = empty('skyext', dr, (0, 1.39, -0.0005))
poly('skyext_p', [(-15, 0), (15, 0), (15, 4.4), (-15, 4.4)], M('sky_top', '#6fb6ff'), 0.0, skx)
rs_ = random.Random(907)
for k in range(22):
    poly(f'starx{k}', circle_pts(0.016 + rs_.random() * 0.022, 8), M('stars', '#ffffff', alpha=True), 0.0034, skx, (rs_.uniform(-3.0, 3.2), rs_.uniform(0.15, 4.2)))
sv = [sm((T(f) - 21.05) / (T_EXP1 - 21.05)) for f in range(FRAMES)]
bake(skx, 'scale', 1, sv); bake(skx, 'scale', 0, [1.0 if v > 0 else 0.0 for v in sv])
LN.expand(2, dr, XR + 0.95, T_EXP0, T_EXP1, None, S=2.2, yto=-2.2, z=3.8, z0=ZL[2])
bake(bpy.data.objects['sep2'], 'scale', 1, [1.0 if T(f) < T_EXP0 + 0.1 else 0.0 for f in range(FRAMES)])
EV += [[T_STOP_D - 0.3, 'brake', 'DISCIPLINE']]

# ---------------- статусы, затемнение; маска под нижней полосой
TAGS = {'MOTIVATION': f'РАЗВЕРНУЛСЯ\nНА {alt("MOTIVATION", STOPPOS["MOTIVATION"]):,} М'.replace(',', ' '), 'EGO': 'НЕКОМУ\nСНИМАТЬ', 'OBSESSION': 'ЦЕПЬ\nЛОПНУЛА'}
for i, (cname, _) in enumerate(LN.LANES):
    if cname == 'DISCIPLINE': LN.dim_keys(i, None); continue
    LN.tag(i, cname, lanes[cname]['root'], TAGS[cname], QUIT[cname] + 0.3, 0.55, pos=(1.85, 0.25))
    LN.dim_keys(i, QUIT[cname] + 0.3, ret=None)
poly('mask_bottom', [(-8, -5.64), (8, -5.64), (8, -12), (-8, -12)], emis('c_#0b0910', '#0b0910'), 3.77)

# ---------------- текст
def altD(t): return min(2400, max(0, alt('DISCIPLINE', DIST['DISCIPLINE'][min(FRAMES - 1, int(t * FPS))])))
lab, val = LN.counter('ВЫСОТА', '0 М', beat=TL1 + 0.15, lab_col='#ffffff', lab_outline=0.03)
lab.location.z = val.location.z = 4.6          # над раскрытой полосой
LN.hook('КТО ДОЕДЕТ\nДО ПЕРЕВАЛА?'); LN.start()
LN.final('fin1', 'НАВЕРХ\nНЕ ВЕЗУТ.', 3.85, 0.9, '#ffffff', 26.6, z=5.0)
LN.final('fin2', 'НАВЕРХ —\nКРУТЯТ.', 1.75, 0.98, '#ffd23a', 27.8, 0.06, z=5.0)
EV += [[1.93, 'start', ''], [T_EXP0, 'whoosh', ''], [T_EXP1, 'boom', ''], [TL0, 'fast', ''], [TL1 + 0.15, 'summit', ''], [26.6, 'hit', ''], [27.8, 'hit2', '']]

# ---------------- свет, камера
light.apply(); light.sky_bodies(list(lanes.values()))
camera.build(punches=[(2.0, 0.5), (T_DLAND, 0.35), (T_CRASH + 0.45, 0.45), (T_EXP1, 0.45), (TL1 + 0.15, 0.5), (27.8, 0.35)])
json.dump({'events': sorted(EV), 'quit': QUIT}, open(os.path.join(HERE, 'events.json'), 'w'), ensure_ascii=False)
if '--save' in argv: bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, 'pereval.blend'))
spec = arg('--frames')
if spec:
    fl = list(range(*[int(v) + k for k, v in enumerate(spec.split('-'))])) if '-' in spec and ',' not in spec else [int(x) for x in spec.split(',')]
    def before(f):
        a = altD(T(f)); TY.set_body(val, f'{a:,} М'.replace(',', ' ')); TY.set_body(lab, 'ПЕРЕВАЛ' if T(f) > TL1 + 0.1 else 'ВЫСОТА')
    rendering.render_frames(fl, os.path.join(HERE, arg('--out', 'frames')), before)
print('OK', {k: round(v, 2) for k, v in QUIT.items()}, 'S_TOP', round(S_TOP, 1), 'tags', TAGS)
