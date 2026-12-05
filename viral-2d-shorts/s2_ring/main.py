# «Ринг» — 30 с, 9:16. Четверо бьют грушу, до боя год. Финал — арена: DISCIPLINE на ринге, трое на трибуне с билетами.
# blender -b -noaudio -P main.py -- [--frames A-B|list] [--pct 50] [--out frames] [--save]
import sys, os, json, math, random
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(HERE, '..', 'lib')]
import bpy
import scene_setup as S
from scene_setup import FPS, FRAMES, emis, key_alpha, poly, empty, bake, circle_pts, rrect
import rigs, light, camera, typography as TY, rendering, lanes as LN, scenery as SC
from solver import sm, lerp, ramp, bump, mix2, pulse, blend, bake_rig, side_solve, hand_w, head_w, solve, base
from rigs import ANKLE_H

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
def arg(n, d=None): return argv[argv.index(n) + 1] if n in argv else d
sc = S.setup(int(arg('--pct', 100)), int(arg('--samples', 8)))
def T(f): return f / FPS

GROUND, AX = -1.30, -0.35                 # пол и место боксёра по x (в координатах полосы)
BAG_X, PIV_Y, BAG_L0, BAG_L1, BAG_W = 0.82, 2.62, 0.45, 1.74, 0.44   # груша: подвес (BAG_X, PIV_Y) от боксёра, тело от L0 до L1 ниже подвеса
W0, DAMP = 3.1, 0.75                      # маятник груши
T_GO = 1.95
T_EXP0, T_EXP1 = 20.8, 22.3
TL0, TL1 = 22.4, 24.6                     # таймлапс: дни летят
T_ARENA = 25.0
EV = []
INT = {'gwall': '#3d4250', 'gwall2': '#2f333e', 'gfloor': '#a06a43', 'gfloor2': '#8a5a37', 'gbase': '#1f2229', 'gbeam': '#23262e', 'gchain': '#6b7080',
       'bag': '#b23a2f', 'bag2': '#8e2c24', 'bagcap': '#26262b', 'bagband': '#f2efe8', 'poster1': '#a8503f', 'poster2': '#b8954a', 'poster3': '#4a6aa0',
       'mirror': '#8fb8d4', 'mirror2': '#c9e2f2', 'wframe': '#e9e6df', 'tripod': '#22252e', 'phone': '#24242b', 'calpage': '#f4f1ea', 'calhead': '#e63946',
       'bench': '#7b5a3c', 'benchleg': '#2d3442', 'bottle': '#4fb3e8'}
GLOVE = {'MOTIVATION': '#e63946', 'EGO': '#ffc933', 'DISCIPLINE': '#2b2b33', 'OBSESSION': '#a5121b'}


def days_left(t):
    if t < 2.0: return 365
    if t < TL0: return int(round(365 - 7.2 * (t - 2.0)))
    d0 = 365 - 7.2 * (TL0 - 2.0)
    return max(0, int(round(d0 * (1 - sm((t - TL0) / (TL1 - TL0))))))
def day_no(t): return 365 - days_left(t) + 1
def plural_d(n): return 'ДЕНЬ' if n % 10 == 1 and n % 100 != 11 else ('ДНЯ' if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14 else 'ДНЕЙ')


# ---------------- позы профиля (координаты полосы от боксёра; fx — куда смотрит)
FEET = {'A': (0.16, ANKLE_H), 'B': (-0.22, ANKLE_H)}
def P(px, py, tr, hA, hB, fx=1, hr=0.0, fA=None, fB=None, ex=None):
    return dict(px=px, py=py, tr=tr, hA=hA, hB=hB, fx=fx, hr=hr, fA=fA or FEET['A'], fB=fB or FEET['B'], ex=ex)
def chan(p, face=None):
    return side_solve(p['px'], p['py'], p['tr'], {'A': p['hA'], 'B': p['hB']}, {'A': p['fA'], 'B': p['fB']}, p['fx'], p['hr'], face, 1.0, p['ex'])
def mixP(a, b, w):
    return {k: (a[k] if k in ('fx', 'ex') else mix2(a[k], b[k], w) if isinstance(a[k], tuple) else lerp(a[k], b[k], w)) for k in a}
def guard(px=0.0, py=0.98, fx=1):
    return P(px, py, -0.06, (px + fx * 0.25, py + 0.6), (px + fx * 0.15, py + 0.55), fx, hr=-0.05)
def hang(px=0.0, py=1.01, fx=1): return P(px, py, 0.0, (px + fx * 0.07, py - 0.06), (px - fx * 0.04, py - 0.06), fx)


# ---------------- удары и груша
def ext(t, tp, dur=0.2):
    """вылет кулака: 0 → 1 (касание в tp + 0.35·dur) → 0"""
    u = (t - tp) / dur
    if u <= 0 or u >= 1: return 0.0
    return sm(u / 0.35) if u < 0.35 else (1.0 if u < 0.45 else 1 - sm((u - 0.45) / 0.55))


def combo(t0, gaps, side0='A'):
    out, t, s = [], t0, side0
    for g in gaps: out.append((t, s)); t += g; s = 'B' if s == 'A' else 'A'
    return out


def bag_sim(impulses, hit_after=None, hit_phi=-0.28):
    """маятник груши: impulses — [(t, Δω)]; hit_after — после этого груша, вернувшись, бьёт того, кто стоит на пути"""
    imp = sorted(impulses); k = 0; phi, om = 0.0, 0.0; dt = 1 / 600; out = []; t_hit = None
    for i in range(int(30 * 600) + 1):
        t = i * dt
        while k < len(imp) and imp[k][0] <= t: om += imp[k][1]; k += 1
        om += (-W0 * W0 * math.sin(phi) - DAMP * om) * dt; phi += om * dt
        if hit_after and t_hit is None and t > hit_after and phi < hit_phi and om < 0: om = -0.3 * om; t_hit = t
        if i % 20 == 0: out.append(phi)
    return out[:FRAMES], t_hit


def surf_x(phi, y):
    """левая поверхность груши на высоте y (от пола)"""
    l = PIV_Y - y; return BAG_X + l * math.sin(phi) - BAG_W / 2 * math.cos(phi)


def boxer(t, punches, phis, base_p, power=1.0, face=None, bounce=1.0):
    """стойка + удары по груше; base_p — стойка (guard)"""
    p = dict(base_p); eA = eB = 0.0
    p['py'] += 0.018 * bounce * abs(math.sin(t * 5.6))
    for tp, side in punches:
        e = ext(t, tp, 0.2 / power ** 0.3)
        if e <= 0: continue
        tc = tp + 0.35 * 0.2 / power ** 0.3; phi = phis[min(FRAMES - 1, int(tc * FPS))]
        y = p['py'] + (0.6 if side == 'A' else 0.56)
        tgt = (surf_x(phi, y) + 0.03, y)
        if side == 'A': p['hA'] = mix2(p['hA'], tgt, e); eA = max(eA, e)
        else: p['hB'] = mix2(p['hB'], tgt, e); eB = max(eB, e)
    p['px'] += 0.04 * eA + 0.09 * eB; p['tr'] += -0.05 * eA - 0.14 * eB; p['hr'] += 0.03 * eB
    return chan(p, face)


def contacts(punches, power=1.0, dw=0.22):
    d = 0.2 / power ** 0.3
    return [(tp + 0.35 * d, dw * power) for tp, _ in punches]


# ---------------- MOTIVATION: начал с огнём, выдохся, снял перчатки и ушёл
rm = random.Random(3)
pm, t = [], 2.05
while t < 8.0:
    n = rm.choice([3, 4]); pm += combo(t, [0.27] * n); t += 0.27 * n + 0.38
while t < 10.6:
    pm.append((t, 'A' if len(pm) % 2 else 'B')); t += lerp(0.8, 1.35, (t - 8) / 2.6)
T_DROP, T_OFF, T_TURN_M, T_WALK = 10.9, 11.6, 12.0, 12.2
WALK_V = 1.25
phm, _ = bag_sim(contacts(pm, 1.1))
def walk(t, t0, x0, v, fx, S_=0.36):
    d = max(0.0, t - t0) * v; C = 2 * S_
    def foot(off):
        q = d / C + off; fl = math.floor(q); u = q - fl
        if u < 0.5: return x0 + fx * C * fl, ANKLE_H
        w = (u - 0.5) * 2; return x0 + fx * C * (fl + sm(w)), ANKLE_H + 0.09 * math.sin(math.pi * w)
    fa, fb = foot(0.0), foot(0.5); q = d / C
    px = x0 + fx * d; py = 1.0 + 0.02 * math.cos(4 * math.pi * q)
    sw = math.sin(2 * math.pi * q)
    return P(px, py, -0.05, (px + fx * 0.12 * sw, py - 0.05), (px - fx * 0.12 * sw, py - 0.05), fx, hr=-0.22, fA=fa, fB=fb)
def mot(t):
    tired = ramp(t, 7.8, 10.2)
    face = dict(smile=0.9 * (1 - tired), brow=-0.5 * tired, eyes=1 - 0.3 * tired, mouth=0.25 * tired)
    if t < T_GO + 0.1:
        return chan(guard(py=1.0 + 0.012 * math.sin(t * 7)), dict(smile=0.9))
    g = guard(py=0.98 - 0.04 * tired)
    if t < T_DROP: return boxer(t, pm, phm, g, 1.1, face, 1.0 - 0.6 * tired)
    if t < T_TURN_M:
        w = ramp(t, T_DROP, T_DROP + 0.5); h = hang(py=0.99)
        return chan(mixP(g, h, w), dict(brow=-0.5, eyes=0.65, mouth=0.2))
    if t < T_WALK: return blend(chan(hang(py=0.99), dict(brow=-0.5, eyes=0.65)), chan(walk(T_WALK, T_WALK, 0.0, WALK_V, -1), dict(brow=-0.5, eyes=0.65)), ramp(t, T_TURN_M, T_WALK))
    return chan(walk(t, T_WALK, 0.0, WALK_V, -1), dict(brow=-0.5, eyes=0.65))

# ---------------- EGO: пара ленивых ударов, штатив, позы на камеру, мощный замах — груша возвращается и вырубает его
pe = [(2.3, 'A'), (3.3, 'B'), (4.25, 'A')]
T_TRI, T_FLEX0, T_WIND, T_HAY = 4.9, 5.7, 9.15, 9.85
FLEX = [6.0, 7.1, 8.2]
che = contacts(pe, 0.8) + [(T_HAY + 0.08, 1.95)]
phe, T_KO = bag_sim(che, hit_after=T_HAY + 0.3)
T_KO = T_KO or 11.0
def flex(t, px=-0.05):
    py = 1.01 + 0.008 * math.sin(t * 2.5); f = max([bump(t, s0, s0 + 0.25, s0 + 0.8, s0 + 1.05) for s0 in FLEX] + [0])
    up = (px - 0.3, py + 0.78)          # бицепс (смотрит влево: вперёд = −x)
    p = P(px, py, 0.05 * f, mix2((px - 0.05, py + 0.05), up, f), mix2((px + 0.02, py + 0.05), (px - 0.22, py + 0.74), f), -1,
          hr=0.1 * f, ex={'elbow': {'A': (1, -0.4), 'B': (1, -0.4)}})
    return chan(p, dict(smile=0.6 + 0.4 * f, look=(0.8, 0.2), eyes=1 - 0.3 * f))
def cheer(t, px=0.1):
    py = 1.02 + 0.03 * abs(math.sin(t * 9))
    return P(px, py, 0.08, (px - 0.2, py + 1.02), (px - 0.05, py + 0.98), -1, hr=0.2)
def prone(px_w):
    # лицом вниз, смотрит влево (кадр взгляда: вперёд = +x), px_w — мировой x таза
    pf = -px_w
    return P(px_w, 0.17, -1.52, (-(pf + 1.02), 0.09), (-(pf + 0.98), 0.11), -1, hr=0.25, fA=(-(pf - 0.86), 0.09), fB=(-(pf - 0.83), 0.13))
def ego(t):
    if t < T_GO + 0.2: return chan(guard(py=1.0), dict(smile=0.5))
    if t < T_TRI: return boxer(t, pe, phe, guard(), 0.8, dict(smile=0.4))
    if t < T_FLEX0:              # ставит телефон на штатив
        k = bump(t, T_TRI, T_TRI + 0.25, T_FLEX0 - 0.35, T_FLEX0 - 0.1)
        p = hang(fx=-1); p['hA'] = mix2(p['hA'], (-0.58, 1.33), k); p['tr'] = -0.12 * k
        a = chan(p, dict(smile=0.5))
        if t < T_TRI + 0.12: return blend(chan(guard(), dict(smile=0.4)), a, ramp(t, T_TRI - 0.05, T_TRI + 0.12))
        return a
    if t < T_WIND: return flex(t)
    if t < T_HAY + 0.3:          # разворот к груше, замах, удар
        w = ramp(t, T_WIND, T_WIND + 0.1)
        wind_ = ramp(t, T_WIND + 0.1, T_HAY - 0.05); hit = ramp(t, T_HAY - 0.05, T_HAY + 0.08) * (1 - ramp(t, T_HAY + 0.12, T_HAY + 0.3))
        g = guard()
        p = dict(g); p['hB'] = mix2(mix2(g['hB'], (-0.12, 1.6), wind_), (surf_x(0, 1.55) + 0.03, 1.55), hit)
        p['tr'] = lerp(lerp(-0.06, 0.22, wind_), -0.32, hit); p['px'] = lerp(lerp(0, -0.06, wind_), 0.13, hit); p['hr'] = 0.1 * wind_
        a = chan(p, dict(smile=0.3, brow=0.8 * wind_, mouth=0.5 * hit))
        return blend(flex(T_WIND), a, w) if w < 1 else a
    if t < T_KO:                 # ликует перед камерой — спиной к груше
        w = ramp(t, T_HAY + 0.3, T_HAY + 0.5)
        return blend(chan(guard(px=0.1), dict(smile=0.6)), chan(cheer(t), dict(smile=1.0, look=(0.8, 0.3))), w)
    k = ramp(t, T_KO, T_KO + 0.38)
    a = chan(cheer(T_KO), dict(smile=0.2, eyes=1.3, mouth=0.6)); b = chan(prone(-0.42), dict(eyes=0.15, mouth=0.25))
    return blend(a, b, k)

# ---------------- DISCIPLINE: ровные «двойки» весь год; в таймлапсе — втрое быстрее
pd, t = [], 2.15
while t < 24.55:
    fast = TL0 <= t < TL1
    pd += combo(t, [0.3 / (2.4 if fast else 1), 0]); t += 0.48 if fast else 1.4
phd, _ = bag_sim(contacts(pd, 1.0, 0.24))
def dis(t):
    face = dict(brow=0.15)
    if t < T_GO + 0.15: return chan(guard(py=0.99 + 0.008 * math.sin(t * 5)), face)
    if t < TL1: return boxer(t, pd, phd, guard(), 1.0 if not TL0 <= t < TL1 else 1.8, face, 1.0)
    w = ramp(t, TL1, TL1 + 0.3); g = guard(); u = dict(g); u['hA'] = (0.12, 0.98 + 1.0); u['hB'] = (-0.02, 0.98 + 0.96)
    return chan(mixP(g, u, w), dict(smile=0.7 * w, brow=0.15))

# ---------------- OBSESSION: без пауз, всё быстрее — травма, рука на перевязи
po, t, s = [], 2.0, 'A'
while t < 15.3:
    po.append((t, s)); s = 'B' if s == 'A' else 'A'; t += lerp(0.24, 0.15, ramp(t, 4, 13))
T_INJ = 15.5; po.append((T_INJ, 'A'))
pho, _ = bag_sim(contacts(po, 1.25, 0.2))
T_GDROP, T_SLING = 16.55, 16.9
def obs(t):
    face = dict(brow=1.0, mouth=0.35, eyes=1 + 0.2 * ramp(t, 10, 15))
    if t < T_GO + 0.05:
        ch = chan(guard(py=1.0), dict(brow=1.0)); ch['pelvis.y'] += 0.03 * abs(math.sin(t * 9)); return ch
    if t < T_INJ + 0.12: return boxer(t, po, pho, guard(), 1.25, face, 1.3)
    hop = 0.07 * (bump(t, T_INJ + 0.3, T_INJ + 0.4, T_INJ + 0.45, T_INJ + 0.55) + bump(t, T_INJ + 0.62, T_INJ + 0.72, T_INJ + 0.77, T_INJ + 0.87))
    clutch = P(0.0, 0.94 + hop, -0.25, (0.24, 1.42 + hop), (0.2, 1.36 + hop), 1, hr=-0.3)
    sling = P(0.02, 1.0, 0.0, (0.2, 1.42), (0.03, 0.96), 1, hr=-0.25, ex={'elbow': {'A': (-0.2, -1)}})
    w1 = ramp(t, T_INJ + 0.12, T_INJ + 0.3); w2 = ramp(t, T_SLING - 0.3, T_SLING)
    f1 = dict(brow=-0.6, eyes=0.25, mouth=0.7); f2 = dict(brow=-0.4, eyes=0.7, mouth=0.15)
    a = blend(boxer(T_INJ + 0.12, po, pho, guard(), 1.25, face), chan(clutch, f1), w1)
    return blend(a, chan(sling, f2), w2) if w2 > 0 else a

SIM = {'MOTIVATION': mot, 'EGO': ego, 'DISCIPLINE': dis, 'OBSESSION': obs}
PHI = {'MOTIVATION': phm, 'EGO': phe, 'DISCIPLINE': phd, 'OBSESSION': pho}
PUN = {'MOTIVATION': (pm, 1.1), 'EGO': (pe + [(T_HAY, 'B')], 0.8), 'DISCIPLINE': (pd, 1.0), 'OBSESSION': (po, 1.25)}
QUIT = {'MOTIVATION': T_WALK + 0.9, 'EGO': T_KO + 0.6, 'OBSESSION': T_INJ + 1.0}


# ---------------- зал (полоса)
def M(n): return SC.M(n, INT.get(n, '#ff00ff'))
def build_lane(i, cname, yc):
    rnd = random.Random(41 + i * 5); r = LN.root(i, yc); L = {'root': r, 'groups': {}}
    poly(f'wall{i}', [(-15, 1.4), (15, 1.4), (15, -1.05), (-15, -1.05)], M('gwall'), 0.0, r)
    poly(f'wain{i}', [(-15, -0.5), (15, -0.5), (15, -1.05), (-15, -1.05)], M('gwall2'), 0.001, r)
    poly(f'wainl{i}', [(-15, -0.5), (15, -0.5), (15, -0.54), (-15, -0.54)], M('gbase'), 0.002, r)
    poly(f'floor{i}', [(-15, -1.05), (15, -1.05), (15, -1.4), (-15, -1.4)], M('gfloor'), 0.003, r)
    for k in range(-14, 15, 1):
        poly(f'fl{i}_{k}', [(k * 1.1, -1.05), (k * 1.1 + 0.02, -1.05), (k * 1.1 - 0.18, -1.4), (k * 1.1 - 0.2, -1.4)], M('gfloor2'), 0.004, r)
    poly(f'fbase{i}', [(-15, -1.02), (15, -1.02), (15, -1.07), (-15, -1.07)], M('gbase'), 0.005, r)
    poly(f'beam{i}', [(-15, 1.4), (15, 1.4), (15, 1.24), (-15, 1.24)], M('gbeam'), 0.006, r)
    # окно на улицу: небо, дома, дерево (время суток и сезоны)
    wx, wy, ww, wh = -3.15, 0.04, 1.5, 1.0
    poly(f'wf{i}', rrect(ww + 0.12, wh + 0.12, 0.03, wx, wy), M('wframe'), 0.01, r)
    poly(f'ws{i}', rrect(ww, wh, 0.01, wx, wy), SC.M('sky_top', '#6fb6ff'), 0.011, r)
    poly(f'ws2{i}', rrect(ww, wh * 0.45, 0.0, wx, wy - wh * 0.275), SC.M('sky_bot', '#bfe3ff'), 0.012, r)
    for k, (bx, bw, bh) in enumerate([(-0.55, 0.36, 0.55), (-0.12, 0.42, 0.72), (0.35, 0.4, 0.5)]):
        poly(f'wb{i}_{k}', [(wx + bx - bw / 2, wy - wh / 2), (wx + bx + bw / 2, wy - wh / 2), (wx + bx + bw / 2, wy - wh / 2 + bh), (wx + bx - bw / 2, wy - wh / 2 + bh)], SC.M(['city', 'city2', 'city3'][k], '#a9b8c9'), 0.013, r)
        for wy_ in range(int(bh / 0.16)):
            poly(f'wbw{i}_{k}_{wy_}', rrect(0.06, 0.07, 0.01, wx + bx, wy - wh / 2 + 0.1 + wy_ * 0.16), SC.M('window', '#c7d6e6'), 0.014, r)
    SC.tree(f'win{i}', r, wx + 0.5, wy - wh / 2, 0.55, 0.015)
    poly(f'wx{i}', rrect(0.04, wh, 0.0, wx, wy), M('wframe'), 0.02, r); poly(f'wy{i}', rrect(ww, 0.04, 0.0, wx, wy), M('wframe'), 0.02, r)
    # плакаты
    for k, (px_, col, txt) in enumerate([(1.95, 'poster1', 'БОКС'), (3.2, 'poster2', 'ВЕРЬ'), (4.3, 'poster3', 'РАБОТАЙ')]):
        if cname in ('EGO', 'DISCIPLINE') and k == 0: continue
        poly(f'pstb{i}_{k}', rrect(0.7, 0.92, 0.03, px_, 0.25), M('wframe'), 0.0095, r)
        poly(f'pst{i}_{k}', rrect(0.62, 0.84, 0.03, px_, 0.25), M(col), 0.01, r)
        TY.text(f'pstt{i}_{k}', txt, 0.15 if len(txt) < 6 else 0.11, '#f2efe8', r, (px_, 0.5), 0.011, outline=0)
        poly(f'pstf{i}_{k}', circle_pts(0.15, 20, px_, 0.12), emis('c_#1b1d24', '#1b1d24'), 0.011, r)
        poly(f'pstg{i}_{k}', rrect(0.36, 0.16, 0.05, px_, -0.08), emis('c_#1b1d24', '#1b1d24'), 0.011, r)
    # лампа под потолком
    lx = 1.3 + rnd.uniform(-0.2, 0.2)
    poly(f'lcord{i}', [(lx - 0.01, 1.24), (lx + 0.01, 1.24), (lx + 0.01, 0.95), (lx - 0.01, 0.95)], M('gchain'), 0.02, r)
    poly(f'lshade{i}', [(lx - 0.2, 0.8), (lx + 0.2, 0.8), (lx + 0.07, 0.97), (lx - 0.07, 0.97)], M('gbeam'), 0.022, r)
    poly(f'lglow{i}', circle_pts(0.75, 32, lx, 0.55, 1, 0.75), SC.M('lampglow', '#ffd98a', alpha=True), 0.021, r)
    poly(f'lbulb{i}', circle_pts(0.06, 16, lx, 0.78), SC.M('lampbulb', '#e6e9ee'), 0.023, r)
    an = empty(f'anchor{i}', r, (AX, GROUND, 0.15)); L['anchor'] = an
    LN.frame(i, r); LN.label(i, cname, r)
    return L


def build_bag(i, an, phis):
    piv = empty(f'piv{i}', an, (BAG_X, PIV_Y, -0.02))
    for k in range(5):
        poly(f'chain{i}_{k}', rrect(0.05, 0.11, 0.024, 0, -0.06 - k * 0.095), M('gchain'), 0.0, piv)
    poly(f'bagink{i}', rrect(BAG_W + 0.05, BAG_L1 - BAG_L0 + 0.05, 0.11, 0, -(BAG_L0 + BAG_L1) / 2), emis('c_#17121c', '#17121c'), -0.002, piv)
    poly(f'bag{i}', rrect(BAG_W, BAG_L1 - BAG_L0, 0.1, 0, -(BAG_L0 + BAG_L1) / 2), M('bag'), 0.0, piv)
    poly(f'bagsh{i}', rrect(0.09, BAG_L1 - BAG_L0 - 0.16, 0.04, 0.1, -(BAG_L0 + BAG_L1) / 2), M('bag2'), 0.001, piv)
    poly(f'bagc1{i}', rrect(BAG_W, 0.12, 0.06, 0, -BAG_L0 - 0.06), M('bagcap'), 0.002, piv)
    poly(f'bagc2{i}', rrect(BAG_W, 0.12, 0.06, 0, -BAG_L1 + 0.06), M('bagcap'), 0.002, piv)
    poly(f'bagb{i}', rrect(BAG_W, 0.1, 0.0, 0, -(BAG_L0 + BAG_L1) / 2 + 0.18), M('bagband'), 0.002, piv)
    bake(piv, 'rotation_euler', 2, phis)
    return piv


lanes, riders, chans = {}, {}, {}
LN.background()
for i, (cname, yc) in enumerate(LN.LANES):
    L = build_lane(i, cname, yc)
    R = rigs.build_side(cname, L['anchor'])
    ch = [SIM[cname](T(f)) for f in range(FRAMES)]
    if cname != 'DISCIPLINE':
        for f in range(FRAMES):
            if T(f) >= 21.4: ch[f]['pelvis.s'] = 0.0
    bake_rig(R, ch, bake, front=False); lanes[cname], riders[cname], chans[cname] = L, R, ch
    L['bag'] = build_bag(i, L['anchor'], PHI[cname])
    pun, pw = PUN[cname]
    for tp, side in pun:
        tc = tp + 0.35 * 0.2 / pw ** 0.3
        if cname == 'MOTIVATION' and tc > T_DROP: continue
        if cname == 'OBSESSION' and tc > T_INJ + 0.2: continue
        if not (TL0 <= tc < TL1): EV.append([tc, 'punch', cname])
bake(riders['OBSESSION']['tail'], 'rotation_euler', 2, [0.25 * math.sin(T(f) * 14) for f in range(FRAMES)])


# ---------------- перчатки (на кистях); у MOTIVATION и OBSESSION — падают на пол
def glove(name, col, parent, z, r=0.1):
    g = poly(name, circle_pts(r, 24), emis('c_' + col, col), z, parent)
    poly(name + '_ink', circle_pts(r + 0.022, 24), emis('c_#17121c', '#17121c'), -0.003, g)
    hi = '#f6e9e9' if col != '#2b2b33' else '#6a6a75'
    poly(name + '_hi', circle_pts(r * 0.35, 12, -r * 0.3, r * 0.35), emis('c_' + hi, hi), 0.001, g)
    poly(name + '_cuff', rrect(r * 1.5, r * 0.55, 0.02, 0, r * 0.95), emis('c_#f2efe8', '#f2efe8'), -0.001, g)
    return g
GLOVES = {}
for cname, R in riders.items():
    GLOVES[cname] = [glove(f'gl_{cname}_{s}', GLOVE[cname], R['hand' + s], 0.004) for s in 'AB']
DROPS = {'MOTIVATION': T_OFF, 'OBSESSION': T_GDROP}
for cname, td in DROPS.items():
    an = lanes[cname]['anchor']; c0 = chans[cname][int(td * FPS)]
    for j, s in enumerate('AB'):
        LN.show(GLOVES[cname][j], lambda t, td=td: 1.0 if t < td else 0.0)
        g = glove(f'gd_{cname}_{s}', GLOVE[cname], an, 0.2 if s == 'A' else 0.03)
        x0, y0 = hand_w(c0, s); vx = -0.5 + 0.35 * j; xf = x0 + vx * 0.4; xs, ys, rs = [], [], []
        for f in range(FRAMES):
            u = max(0.0, T(f) - td - 0.05 * j); tf = math.sqrt(max(0, 2 * (y0 - 0.1) / 9.8))
            uu = min(u, tf); xs.append(x0 + vx * uu); ys.append(max(0.1, y0 - 4.9 * u * u)); rs.append(3 * uu)
        bake(g, 'location', 0, xs); bake(g, 'location', 1, ys); bake(g, 'rotation_euler', 2, rs)
        LN.show(g, lambda t, td=td: (1.0 if t >= td else 0.0) * (1 if t < 21.4 else 0))
        EV.append([td + 0.05 * j + math.sqrt(max(0, 2 * (y0 - 0.1) / 9.8)), 'glove_drop', cname])
# повязка на руке OBSESSION и перевязь
oR = riders['OBSESSION']
band = poly('o_bandage', circle_pts(0.078, 20), emis('c_#f4f4f0', '#f4f4f0'), 0.005, oR['handA'])
poly('o_bandage_ink', circle_pts(0.098, 20), emis('c_#17121c', '#17121c'), -0.003, band)
LN.show(band, lambda t: 1.0 if T_GDROP <= t < 21.4 else 0.0)
sling = empty('o_sling', lanes['OBSESSION']['anchor'], (0, 0, 0.19))
poly('o_sling_c', [(-0.02, -0.02), (0.3, -0.04), (0.33, 0.06), (0.0, 0.1)], emis('c_#f4f4f0', '#f4f4f0'), 0.0, sling)
poly('o_sling_s', [(0.0, 0.08), (0.05, 0.08), (0.02, 0.5), (-0.03, 0.5)], emis('c_#e6e6e0', '#e6e6e0'), -0.001, sling)
xs, ys = [], []
for f in range(FRAMES):
    c = chans['OBSESSION'][f]; xs.append(c['pelvis.x'] + 0.0); ys.append(c['pelvis.y'] + 0.36)
bake(sling, 'location', 0, xs); bake(sling, 'location', 1, ys); LN.show(sling, lambda t: ramp(t, T_SLING - 0.1, T_SLING + 0.1) * (1 if t < 21.4 else 0))

# ---------------- пот у MOTIVATION и OBSESSION
for cname, t0, t1, n in (('MOTIVATION', 8.0, 11.5, 6), ('OBSESSION', 8.5, 16.0, 10)):
    an = lanes[cname]['anchor']
    for k in range(n):
        rr = random.Random(hash(cname) % 1000 + k); dm = poly(f'sweat_{cname}{k}', [(0, 0.035), (0.018, 0.0), (0, -0.02), (-0.018, 0.0)], emis('c_#9fd3ff', '#9fd3ff'), 0.3, an)
        per = rr.uniform(0.7, 1.2); ph = rr.uniform(0, per); vx = rr.uniform(-0.6, 0.2); vy = rr.uniform(0.3, 0.8)
        xs, ys, ss = [], [], []
        for f in range(FRAMES):
            t = T(f); u = ((t + ph) % per) / per * 0.45; tb = t - u; hx, hy = head_w(chans[cname][min(FRAMES - 1, int(tb * FPS))])
            xs.append(hx + 0.1 + vx * u); ys.append(hy + 0.12 + vy * u - 4.9 * u * u); ss.append((1 - u / 0.45) * (1 if t0 <= t < t1 else 0))
        bake(dm, 'location', 0, xs); bake(dm, 'location', 1, ys); bake(dm, 'scale', 0, ss); bake(dm, 'scale', 1, ss)

# ---------------- EGO: штатив с телефоном, «REC», звёздочки после нокаута
ean = lanes['EGO']['anchor']; tri = empty('tripod', ean, (-1.15, 0.0, 0.08))
for k, (x0, x1) in enumerate([(-0.25, 0.0), (0.25, 0.0), (0.0, 0.0)]):
    poly(f'trileg{k}', [(x0 - 0.015, 0.0), (x0 + 0.015, 0.0), (x1 + 0.015, 1.15), (x1 - 0.015, 1.15)], M('tripod'), 0.0, tri)
poly('triphone', rrect(0.06, 0.16, 0.02, 0.02, 1.25), M('phone'), 0.001, tri)
poly('triscreen', rrect(0.02, 0.12, 0.005, 0.045, 1.25), emis('c_#8fd3ff', '#8fd3ff'), 0.002, tri)
rec = poly('rec', circle_pts(0.035, 14, 0.0, 1.42), emis('c_#ff2a2a', '#ff2a2a'), 0.003, tri)
LN.show(tri, lambda t: ramp(t, T_TRI + 0.15, T_TRI + 0.35) * (1 if t < 21.4 else 0))
LN.show(rec, lambda t: (1.0 if (t * 2) % 1 < 0.6 else 0.0) if t > T_FLEX0 - 0.3 else 0.0)
for k in range(3):
    stv = poly(f'dizzy{k}', [(0, 0.06), (0.018, 0.018), (0.06, 0), (0.018, -0.018), (0, -0.06), (-0.018, -0.018), (-0.06, 0), (-0.018, 0.018)], emis('c_#ffd23a', '#ffd23a'), 0.4, ean)
    xs, ys, ss = [], [], []
    for f in range(FRAMES):
        t = T(f); a = t * 5 + k * 2.09; hx, hy = head_w(chans['EGO'][f])
        xs.append(hx + 0.24 * math.cos(a)); ys.append(hy + 0.22 + 0.06 * math.sin(a)); ss.append(ramp(t, T_KO + 0.45, T_KO + 0.65) * (1 if t < 21.4 else 0))
    bake(stv, 'location', 0, xs); bake(stv, 'location', 1, ys); bake(stv, 'scale', 0, ss); bake(stv, 'scale', 1, ss)
# зеркало у EGO вместо первого плаката
er = lanes['EGO']['root']
poly('mirror_f', rrect(1.1, 1.5, 0.04, 1.95, 0.15), M('wframe'), 0.01, er)
poly('mirror', rrect(1.0, 1.4, 0.03, 1.95, 0.15), M('mirror'), 0.011, er)
for k in range(3): poly(f'mirhi{k}', [(1.6 + k * 0.22, -0.4), (1.7 + k * 0.22, -0.4), (2.05 + k * 0.22, 0.75), (1.95 + k * 0.22, 0.75)], M('mirror2'), 0.012, er)

# ---------------- DISCIPLINE: календарь «до боя», листки слетают в таймлапсе
dl = lanes['DISCIPLINE']; dr = dl['root']
cal = empty('cal', dr, (1.8, 0.15, 0.03))
poly('cal_ink', rrect(0.86, 0.98, 0.04), emis('c_#17121c', '#17121c'), -0.001, cal)
poly('cal_page', rrect(0.8, 0.92, 0.03), M('calpage'), 0.0, cal)
poly('cal_head', rrect(0.8, 0.22, 0.03, 0, 0.35), M('calhead'), 0.001, cal)
TY.text('cal_lbl', 'ДО БОЯ', 0.13, '#ffffff', cal, (0, 0.35), 0.002, outline=0)
cal_num = TY.text('cal_num', '365', 0.36, '#17121c', cal, (0, -0.06), 0.002, outline=0)
for k in range(14):
    rr = random.Random(300 + k); pg = poly(f'calfly{k}', rrect(0.5, 0.44, 0.02), M('calpage'), 0.3, cal)
    t0 = TL0 + (TL1 - TL0) * k / 14; vx = rr.uniform(0.8, 1.8) * rr.choice([-1, 1]); vr = rr.uniform(-6, 6)
    bake(pg, 'location', 0, [vx * max(0, T(f) - t0) for f in range(FRAMES)])
    bake(pg, 'location', 1, [-0.12 + 0.9 * max(0, T(f) - t0) - 1.2 * max(0, T(f) - t0) ** 2 for f in range(FRAMES)])
    bake(pg, 'rotation_euler', 2, [vr * max(0, T(f) - t0) for f in range(FRAMES)])
    LN.show(pg, lambda t, t0=t0: 1.0 if t0 <= t < t0 + 0.9 else 0.0)
LN.expand(2, dr, AX + 0.2, T_EXP0, T_EXP1, None, S=2.2)

# ---------------- статусы, затемнение
TAGS = {'MOTIVATION': f'УШЁЛ\nДЕНЬ {day_no(T_WALK)}', 'EGO': 'НОКАУТ\nОТ ГРУШИ', 'OBSESSION': f'ТРАВМА\nДЕНЬ {day_no(T_INJ)}'}
for i, (cname, _) in enumerate(LN.LANES):
    if cname == 'DISCIPLINE': LN.dim_keys(i, None); continue
    LN.tag(i, cname, lanes[cname]['root'], TAGS[cname], QUIT[cname] + 0.3, 0.55)
    LN.dim_keys(i, QUIT[cname] + 0.3, ret=None)

# ---------------- арена: DISCIPLINE на ринге под софитами, трое на трибуне с билетами
arena = empty('arena', None, (0, 0, 3.92))
bake(arena, 'scale', 0, [1.0 if T(f) >= T_ARENA else 0.0 for f in range(FRAMES)], interp=0)
bake(arena, 'scale', 1, [1.0 if T(f) >= T_ARENA else 0.0 for f in range(FRAMES)], interp=0)
def A(name, pts, col, z, parent=arena, loc=(0, 0)):
    return poly(name, pts, emis('c_' + col, col), z, parent, loc)
A('a_bg', [(-6, 10), (6, 10), (6, -10), (-6, -10)], '#140f20', 0.0)
A('a_bg2', [(-6, 4.6), (6, 4.6), (6, -0.6), (-6, -0.6)], '#1b1430', 0.001)
ra = random.Random(9)
for row, (yb, rr_, col) in enumerate([(3.55, 0.2, '#2a2142'), (2.45, 0.24, '#30264b'), (1.25, 0.28, '#372b55'), (0.0, 0.32, '#3e3060')]):
    x = -5.6 + ra.uniform(0, 0.3)
    while x < 5.8:
        s = ra.uniform(0.9, 1.1)
        A(f'a_cs{row}_{x:.2f}', rrect(rr_ * 2.4 * s, rr_ * 2.2, rr_ * 0.9, x, yb - rr_ * 0.9), col, 0.002 + row * 0.002)
        A(f'a_ch{row}_{x:.2f}', circle_pts(rr_ * s, 18, x, yb + rr_ * 0.5), col, 0.0025 + row * 0.002)
        x += rr_ * 2.5 * ra.uniform(0.95, 1.15)
for k in range(26):                     # вспышки телефонов в зале
    fl = A(f'a_flash{k}', circle_pts(0.05, 10, ra.uniform(-5.2, 5.2), ra.uniform(-0.2, 4.2)), '#ffffff', 0.012)
    tf = [T_ARENA + ra.uniform(0.2, 4.8) for _ in range(3)]
    LN.show(fl, lambda t, tf=tf: max([math.exp(-max(0, t - x) * 9) if t >= x else 0 for x in tf] + [0]) * 1.6)
# лучи софитов
beam = emis('a_beam', '#fff2c4', alpha=True); key_alpha(beam, [(0, 0.16), (30, 0.16)])
for k, (x0, x1) in enumerate([(-4.8, -0.9), (4.8, 0.9), (-0.6, -1.4), (0.6, 1.4)]):
    poly(f'a_beam{k}', [(x0 - 0.35, 9.8), (x0 + 0.35, 9.8), (x1 * 0.4 + 1.4 * (1 if x1 > 0 else -1), -1.6), (x1 * 0.4, -1.6)] if k < 2 else [(x0, 9.8), (x0 + 0.4 * (1 if x0 > 0 else -1), 9.8), (x1, -1.55), (x1 * 0.2, -1.55)], beam, 0.02, arena)
# ринг
A('a_apron_ink', rrect(9.5, 1.36, 0.04, 0, -2.42), '#0b0910', 0.03)
A('a_apron', rrect(9.4, 1.26, 0.03, 0, -2.42), '#1d3557', 0.031)
TY.text('a_apron_t', 'ГЛАВНЫЙ БОЙ', 0.42, '#ffd23a', arena, (0, -2.42), 0.032, outline=0)
A('a_canvas', [(-4.7, -1.78), (4.7, -1.78), (4.1, -0.85), (-4.1, -0.85)], '#e9e4d8', 0.029)
spot = emis('a_spot', '#fff3b0', alpha=True); key_alpha(spot, [(0, 0.45), (30, 0.45)])
poly('a_spotpool', circle_pts(1.5, 40, 0, -1.32, 1, 0.24), spot, 0.0295, arena)
for k, (px_, col) in enumerate([(-4.25, '#e63946'), (4.25, '#3b82f6'), (-3.75, '#e9e4d8'), (3.75, '#e9e4d8')]):
    yb = -1.75 if k < 2 else -0.9; top = 0.75 if k < 2 else 1.1
    A(f'a_post{k}', rrect(0.2 if k < 2 else 0.13, top - yb, 0.04, px_, (top + yb) / 2), col, 0.034 if k < 2 else 0.028)
for k, hgt in enumerate([0.55, 1.0, 1.45]):       # передние канаты (перед бойцом) и задние
    A(f'a_ropef{k}', [(-4.25, -1.75 + hgt), (4.25, -1.75 + hgt), (4.25, -1.75 + hgt - 0.055), (-4.25, -1.75 + hgt - 0.055)], '#f2efe8', 0.09)
    A(f'a_ropeb{k}', [(-3.75, -0.9 + hgt * 0.95), (3.75, -0.9 + hgt * 0.95), (3.75, -0.9 + hgt * 0.95 - 0.04), (-3.75, -0.9 + hgt * 0.95 - 0.04)], '#d8d2c6', 0.0285)
# DISCIPLINE на ринге (вид спереди)
ra_an = empty('a_dis', arena, (0, -1.32, 0.04)); ra_an.scale = (1.5, 1.5, 1.0)
DR = rigs.build('DISCIPLINE', ra_an)
for s in 'AB': glove(f'agl_{s}', GLOVE['DISCIPLINE'], DR['hand' + s], 0.004, 0.105)
def dis_ring(t):
    u = t - T_ARENA; p = base(0.98 + 0.02 * abs(math.sin(t * 5.5)))
    sy = p['py'] + rigs.SHOULDER[1]
    g = {'A': (0.2, sy + 0.08), 'B': (-0.2, sy + 0.08)}
    v = {'A': (0.42, sy + 0.62), 'B': (-0.42, sy + 0.62)}
    w = ramp(u, 1.1, 1.45); p['hands'] = {s: mix2(g[s], v[s], w) for s in 'AB'}
    p['feet'] = {'A': (0.2, ANKLE_H), 'B': (-0.2, ANKLE_H)}; p['smile'] = 0.3 + 0.6 * w; p['brow'] = 0.2 * (1 - w); p['hr'] = 0.04 * math.sin(t * 2)
    p['elbow'] = {'A': (1, -0.6 + 0.4 * w), 'B': (-1, -0.6 + 0.4 * w)}
    return solve(p)
bake_rig(DR, [dis_ring(T(f)) for f in range(FRAMES)], bake)
# трибуна: трое со спины, с билетами
SEAT = {'MOTIVATION': -3.25, 'EGO': 0.0, 'OBSESSION': 3.25}
for k, (cname, sx) in enumerate(SEAT.items()):
    an = empty(f'a_fan{k}', arena, (sx, -7.3, 0.1)); an.scale = (2.0, 2.0, 1.0)
    FR = rigs.build(cname, an, back=True)
    tk = empty(f'a_ticket{k}', FR['handA'], (0.0, 0.1, 0.02))
    poly(f'a_tk_ink{k}', rrect(0.36, 0.2, 0.03), emis('c_#0b0910', '#0b0910'), -0.001, tk)
    poly(f'a_tk{k}', rrect(0.32, 0.16, 0.025), emis('c_#ff7aa8', '#ff7aa8'), 0.0, tk)
    poly(f'a_tk2{k}', rrect(0.025, 0.16, 0.0, 0.08, 0), emis('c_#ffffff', '#ffffff'), 0.001, tk)
    def fan(t, k=k, cname=cname):
        p = base(0.55); sy = p['py'] + rigs.SHOULDER[1]; wv = 0.05 * math.sin(t * 3.2 + k)
        up = ramp(t, T_ARENA + 0.5 + 0.2 * k, T_ARENA + 0.9 + 0.2 * k)
        p['hands'] = {'A': mix2((0.28, sy - 0.45), (0.3 + wv, sy + 0.5), up), 'B': (-0.27, sy - 0.48)}
        if cname == 'OBSESSION': p['hands']['B'] = (0.02, sy - 0.12)
        p['feet'] = {'A': (0.2, -0.3), 'B': (-0.2, -0.3)}; p['hr'] = 0.06 * math.sin(t * 1.3 + k)
        return solve(p)
    bake_rig(FR, [fan(T(f)) for f in range(FRAMES)], bake)
    if cname == 'OBSESSION':
        poly('a_sling', [(0.17, 0.5), (0.24, 0.45), (-0.17, 0.0), (-0.24, 0.05)], emis('c_#f4f4f0', '#f4f4f0'), 0.12, FR['torso'])
    if cname == 'EGO':
        for sgn in (1, -1): poly(f'a_plaster{sgn}', rrect(0.13, 0.04, 0.01), emis('c_#f2d7b6', '#f2d7b6'), 0.02, FR['head'], (0.09, 0.09)).rotation_euler.z = sgn * 0.6
    # спинка кресла с именем
    A(f'a_seat_ink{k}', rrect(3.0, 3.7, 0.22, sx, -7.95), '#0b0910', 0.2)
    A(f'a_seat{k}', rrect(2.9, 3.6, 0.2, sx, -7.95), '#7a1f2b', 0.201)
    A(f'a_seath{k}', rrect(2.5, 0.08, 0.04, sx, -6.4), '#94303e', 0.2015)
    A(f'a_plate{k}', rrect(2.3, 0.46, 0.14, sx, -6.85), '#0b0910', 0.202)
    A(f'a_pdot{k}', circle_pts(0.09, 16, sx - 0.95, -6.85), LN.COL[cname], 0.203)
    TY.text(f'a_pname{k}', cname, 0.28, '#ffffff', arena, (sx + 0.1, -6.85), 0.204, outline=0)

flashm = emis('a_white', '#ffffff', alpha=True); light.bake_alpha(flashm, lambda t: 1 - ramp(t, T_ARENA, T_ARENA + 0.45) if t >= T_ARENA - 0.12 else 0.0)
poly('a_cutflash', [(-6, 10), (6, 10), (6, -10), (-6, -10)], flashm, 4.3)

# ---------------- текст
lab, val = LN.counter('ДО БОЯ', '365 ДНЕЙ', out=(24.95, 25.0), beat=TL1)
LN.hook('КТО ВЫЙДЕТ\nНА РИНГ?'); LN.start('ГОНГ!')
LN.final('fin1', 'ТРОЕ КУПИЛИ\nБИЛЕТЫ.', 6.4, 0.8, '#ffffff', 26.0)
LN.final('fin2', 'ОДИН — ВЫШЕЛ\nНА РИНГ.', 4.7, 0.84, '#ffd23a', 27.3, 0.06)
EV += [[1.93, 'bell', ''], [T_TRI + 0.2, 'tripod', 'EGO'], [T_FLEX0, 'rec', 'EGO']] + [[s0 + 0.25, 'shutter', 'EGO'] for s0 in FLEX]
EV += [[T_HAY + 0.08, 'haymaker', 'EGO'], [T_KO, 'ko', 'EGO'], [T_KO + 0.38, 'body_fall', 'EGO'], [T_INJ + 0.07, 'crack', 'OBSESSION'], [T_INJ + 0.2, 'ouch', 'OBSESSION']]
EV += [[T_WALK + k * 0.29, 'step', 'MOTIVATION'] for k in range(14)]
EV += [[T_EXP0, 'whoosh', ''], [T_EXP1, 'boom', ''], [TL0, 'days_fast', ''], [TL1, 'bell', ''], [T_ARENA - 0.1, 'whoosh', ''], [T_ARENA, 'arena', ''],
       [T_ARENA + 1.2, 'cheer_big', ''], [26.0, 'hit', ''], [27.3, 'hit2', '']]

# ---------------- свет: зал тонируется слабее улицы, лампы ночью
light.apply(); light.sky_bodies([])
for n, col in INT.items():
    if n in bpy.data.materials:
        light.bake_color(bpy.data.materials[n], lambda t, c=light.h2s(col): [x * (0.7 + 0.3 * k) for x, k in zip(c, light.tint(t))])
camera.build(punches=[(2.0, 0.5), (T_HAY + 0.1, 0.3), (T_KO, 0.45), (T_INJ, 0.4), (T_EXP1, 0.45), (T_ARENA, 0.6), (27.3, 0.35)])
json.dump({'events': sorted(EV), 'quit': QUIT, 't_ko': T_KO}, open(os.path.join(HERE, 'events.json'), 'w'), ensure_ascii=False)
if '--save' in argv: bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, 'ring.blend'))
spec = arg('--frames')
if spec:
    fl = list(range(*[int(v) + k for k, v in enumerate(spec.split('-'))])) if '-' in spec and ',' not in spec else [int(x) for x in spec.split(',')]
    def before(f):
        n = days_left(T(f))
        TY.set_body(val, f'{n} {plural_d(n)}' if n > 0 else 'БОЙ!'); TY.set_body(lab, 'ДО БОЯ' if n > 0 else 'СЕГОДНЯ')
        TY.set_body(cal_num, str(n))
    rendering.render_frames(fl, os.path.join(HERE, arg('--out', 'frames')), before)
print('OK', {k: round(v, 2) for k, v in QUIT.items()}, 'KO', round(T_KO, 2), 'punches', {k: len(v[0]) for k, v in PUN.items()})
