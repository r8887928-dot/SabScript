# «По кирпичу» — 30 с, 9:16. Четверо строят дом. Blender + Python, общая библиотека ../lib.
# blender -b -noaudio -P main.py -- [--frames A-B|list] [--pct 50] [--out frames] [--save]
import sys, os, json, math, random
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(HERE, '..', 'lib')]
import bpy
import scene_setup as S
from scene_setup import FPS, FRAMES, emis, key_alpha, poly, empty, bake, circle_pts, rrect
import rigs, light, camera, typography as TY, rendering, lanes as LN, scenery as SC
from solver import sm, lerp, ramp, bump, mix2, pulse, blend, bake_rig, reach, side_solve, hand_w, head_w
from rigs import ANKLE_H

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
def arg(n, d=None): return argv[argv.index(n) + 1] if n in argv else d
sc = S.setup(int(arg('--pct', 100)), int(arg('--samples', 8)))
def T(f): return f / FPS

GROUND, AX = -1.30, 0.3                 # земля и место строителя по x (в координатах полосы)
BW, BH = 0.25, 0.12                      # кирпич
FOUND = 0.22                             # бетонный фундамент под стеной
COL0 = 0.32                              # первая колонка стены (строитель смотрит вправо)
PILE_X, PALLET_TOP = -0.62, 0.07         # штабель позади строителя (слева)
PICK = (PILE_X + 0.13, PALLET_TOP + 3.5 * BH)
T_EXP0, T_EXP1, T_RET0, T_RET1 = 20.8, 22.3, 25.9, 26.7
TL0, TL1 = 22.45, 24.6                   # таймлапс года
EV = []
light.DAY.update({'brick': '#c4603f', 'brick2': '#b0523a', 'mortar': '#d9cbb8', 'pallet': '#a07a4c', 'plank': '#c9a46e', 'board': '#d8c7a6',
                  'roofc': '#7a3b2e', 'roof2': '#93473a', 'frame': '#f2efe8', 'bucket': '#2f6fb5', 'sand': '#d9c9a3', 'cup': '#ffffff',
                  'concrete': '#a3a3a8', 'concrete2': '#8c8c93', 'phone': '#24242b'})


def slot(n, crooked=None):
    """n-й кирпич стены: 2 в ряду (перевязка через ряд), ряды вверх от фундамента; координаты от строителя"""
    r, c = divmod(n, 2)
    x = COL0 + c * BW + (BW / 2 if r % 2 else 0.0); y = FOUND + BH / 2 + r * BH
    rot = 0.0
    if crooked: x += crooked[0] * r * 0.022 + crooked[1]; rot = crooked[2]
    return x, y, rot


# ---------------- позы профиля (в координатах полосы, fx — куда смотрит)
FEET = {'A': (0.14, ANKLE_H), 'B': (-0.1, ANKLE_H)}
def P(px, py, tr, hA, hB, fx=1, hr=0.0, fA=None, fB=None, ex=None):
    return dict(px=px, py=py, tr=tr, hA=hA, hB=hB, fx=fx, hr=hr, fA=fA or FEET['A'], fB=fB or FEET['B'], ex=ex)
def chan(p, face=None):
    return side_solve(p['px'], p['py'], p['tr'], {'A': p['hA'], 'B': p['hB']}, {'A': p['fA'], 'B': p['fB']}, p['fx'], p['hr'], face, 1.0, p['ex'])
def hang(px=0.0, py=1.02, fx=1): return P(px, py, 0.0, (px + fx * 0.07, py - 0.06), (px - fx * 0.04, py - 0.06), fx)
def hold(fx, py=1.0): c = fx * 0.3; return P(0.0, py, 0.0, (c + fx * 0.1, py + 0.25), (c - fx * 0.1, py + 0.25), fx)
_RC = {}
def grab(target, fx):
    """наклон/присед к кирпичу target (центр кирпича), руки за торцы"""
    x, y = target; k = (round(x, 3), round(y, 3), fx)
    if k not in _RC:
        feet = [(fx * FEET['A'][0], ANKLE_H), (fx * FEET['B'][0], ANKLE_H)]
        px, py, tr, d = reach((fx * x + 0.1, y), feet); _RC[k] = (fx * px, py, tr)
    px, py, tr = _RC[k]
    return P(px, py, tr, (x + fx * 0.1, y), (x - fx * 0.1, y), fx, hr=-0.15)


def mixP(a, b, w):
    return {k: (a[k] if k in ('fx', 'ex') else mix2(a[k], b[k], w) if isinstance(a[k], tuple) else lerp(a[k], b[k], w)) for k in a}


def anim(u, keys, face=None):
    """ключи поз по фазе; при смене fx (поворот) смешиваем каналы — масштаб по x проходит через 0"""
    for (u0, a), (u1, b) in zip(keys, keys[1:]):
        if u0 <= u <= u1:
            w = sm((u - u0) / (u1 - u0)) if u1 > u0 else 1.0
            if a['fx'] != b['fx']: return blend(chan(a, face), chan(b, face), w)
            return chan(mixP(a, b, w), face)
    return chan(keys[-1][1], face)


U_PICK, U_PLACE = 0.29, 0.78            # кирпич в руках с U_PICK до U_PLACE (тогда же ложится в стену)
def cycle_keys(target):
    tx, ty = target
    return [(0.0, hang(fx=1)), (0.06, hang(fx=-1)), (0.25, grab(PICK, -1)), (0.32, grab(PICK, -1)), (0.47, hold(-1)), (0.53, hold(1)),
            (0.71, grab((tx, ty + 0.05), 1)), (U_PLACE, grab((tx, ty), 1)), (0.84, grab((tx, ty), 1)), (0.95, hang(fx=1)), (1.0, hang(fx=1))]


def schedule(t0, period, stop=None, n_max=10 ** 6):
    """моменты начала циклов при переменном периоде period(t); stop — после этого новые не начинаются"""
    out, t = [], t0
    while t < 30 and len(out) < n_max:
        if stop and t >= stop: break
        out.append(t); t += period(t)
    return out


def cycle_at(t, starts, period):
    for i in range(len(starts) - 1, -1, -1):
        if t >= starts[i]:
            d = period(starts[i]); u = (t - starts[i]) / d
            return (i, u) if u < 1 else (i, None)
    return None, None


def pre(t, cname, claps, face):
    """крючок: стоит лицом вправо, отряхивает ладони (хлопки), оглядывается на штабель"""
    p = hang(py=1.02 + 0.01 * math.sin(t * 2.6 + len(cname))); c = max([pulse(t, tc, 0.14) for tc in claps] + [0])
    p['hA'] = mix2(p['hA'], (0.27, 1.33), c); p['hB'] = mix2(p['hB'], (0.24, 1.31), c)
    p['hr'] = 0.06 * c; return chan(p, face)


CLAPS = {'MOTIVATION': [0.5, 0.8], 'EGO': [0.9], 'DISCIPLINE': [0.6, 1.0], 'OBSESSION': [0.3, 0.5, 0.7, 0.9]}
for cn, ts in CLAPS.items():
    for tc in ts: EV.append([tc, 'clap', cn])
T_GO = 1.95

# ---------------- MOTIVATION: быстро начал, пошёл дождь — сидит на корточках, закрыв голову
per_m = lambda t: 0.95 * (1 + 0.7 * ramp(t, 8.6, 11.0))
st_m = schedule(T_GO + 0.1, per_m, stop=10.9)
T_Q_M = st_m[-1] + per_m(st_m[-1])
CROUCH_M = P(0.02, 0.56, -0.32, (0.2, 1.39), (0.31, 1.37), 1, hr=-0.25)
def mot(t):
    e = 1 - ramp(t, 8.0, 10.5)
    face = dict(smile=0.9 * e, brow=-0.5 * (1 - e), eyes=1 - 0.25 * (1 - e))
    if t < T_GO + 0.1: return pre(t, 'MOTIVATION', CLAPS['MOTIVATION'], face)
    i, u = cycle_at(t, st_m, per_m)
    if u is not None:
        x, y, _ = slot(i); keys = cycle_keys((x, y))
        if bump(t, 8.6, 8.9, 9.5, 9.8) > 0:     # гром: смотрит вверх
            ch = anim(u, keys, face); ch['head.r'] += 0.35 * bump(t, 8.6, 8.9, 9.5, 9.8); return ch
        return anim(u, keys, face)
    w = ramp(t, T_Q_M + 0.2, T_Q_M + 0.8)
    c = dict(CROUCH_M); c['px'] = 0.02 + 0.008 * math.sin(t * 31)
    return chan(mixP(hang(), c, w), dict(brow=-0.7, eyes=1 - 0.6 * w, mouth=0.15 * w))

# ---------------- EGO: пара кирпичей, потом фанерный фасад и селфи; ветер — фасад падает
per_e = lambda t: 1.7
st_e = schedule(T_GO + 0.2, per_e, n_max=2)
T_BOARD = st_e[-1] + 1.7 + 0.2          # поднимает фанерный фасад
T_TURN = T_BOARD + 0.9                  # отворачивается от фасада к телефону
T_WIND, T_FALL = 13.6, 14.5
SELFIES = [7.2, 8.5, 9.8, 11.0, 12.2]
AKIMBO = {'elbow': {'A': (-1, 0.2), 'B': (-1, 0.2)}}
def ego_selfie(t):
    sel = max([bump(t, s0 - 0.35, s0 - 0.12, s0 + 0.45, s0 + 0.75) for s0 in SELFIES] + [0])
    py = 1.02 + 0.01 * math.sin(t * 2.2)
    p = P(-0.02, py, 0.06 * sel, mix2((-0.02, py + 0.04), (-0.44, py + 0.8), sel), (0.02, py + 0.03), -1, hr=0.12 * sel, ex=AKIMBO)
    p['hr'] += 0.04 * math.sin(t * 3.0)
    return chan(p, dict(smile=0.6 + 0.35 * sel, look=(1.0 * sel, 0.8 * sel), eyes=1 - 0.2 * sel)), sel
def ego(t):
    if t < T_GO + 0.2: return pre(t, 'EGO', CLAPS['EGO'], dict(smile=0.5))
    i, u = cycle_at(t, st_e, per_e)
    if u is not None and t < T_BOARD:
        x, y, _ = slot(i); return anim(u, cycle_keys((x, y)), dict(smile=0.35))
    if t < T_TURN:             # толкает фасад вверх
        k = ramp(t, T_BOARD, T_BOARD + 0.7)
        p = P(0.08, 1.0, -0.15, (0.56, lerp(0.62, 1.42, k)), (0.46, lerp(0.5, 1.22, k)), 1)
        if t < T_BOARD + 0.12: return blend(chan(hang()), chan(p), ramp(t, T_BOARD - 0.2, T_BOARD + 0.12))
        if t > T_TURN - 0.18: return blend(chan(p, dict(smile=0.5)), ego_selfie(T_TURN)[0], ramp(t, T_TURN - 0.18, T_TURN))
        return chan(p, dict(smile=0.5 * k))
    if t < T_WIND:             # селфи на фоне «дома мечты»
        return ego_selfie(t)[0]
    hold_ = P(0.06, 1.0, -0.18, (0.58, 1.2), (0.46, 1.02), 1)
    if t < T_WIND + 0.2: return blend(ego_selfie(T_WIND)[0], chan(hold_, dict(mouth=0.4, brow=0.6)), ramp(t, T_WIND, T_WIND + 0.2))
    if t < T_FALL + 0.15: hold_['px'] += 0.015 * math.sin(t * 22); return chan(hold_, dict(mouth=0.5, brow=0.8, eyes=1.2))
    hips = P(0.0, 1.02, 0.0, (0.0, 1.06), (0.03, 1.05), 1, ex=AKIMBO)
    palm = P(0.0, 1.0, -0.08, (0.2, 1.73), (0.03, 1.05), 1, hr=-0.15, ex={'elbow': {'B': (-1, 0.2)}})
    w1 = ramp(t, T_FALL + 0.5, T_FALL + 1.0); w2 = ramp(t, T_FALL + 2.3, T_FALL + 2.7)
    face = dict(mouth=0.7 * bump(t, T_FALL, T_FALL + 0.1, T_FALL + 0.8, T_FALL + 1.2), brow=-0.4, eyes=1 - 0.85 * w2)
    a = blend(chan(hold_, face), chan(hips, face), w1)
    return blend(a, chan(palm, face), w2) if w2 > 0 else a

# ---------------- DISCIPLINE: кирпич каждые 1,5 с весь год; в таймлапсе — мельтешит; в финале сидит на ведре с чаем
per_d = lambda t: 0.32 if TL0 - 0.1 <= t < TL1 else 1.5
st_d = schedule(T_GO + 0.15, per_d, stop=T_RET0 - 1.6)
T_SIT_D = st_d[-1] + per_d(st_d[-1])
OWN_D = [i for i, s0 in enumerate(st_d) if s0 + U_PLACE * per_d(s0) < TL0]       # кирпичи, уложенные им до таймлапса
SIT_D = P(0.0, 0.46, 0.04, (0.32, 0.66), (0.3, 0.62), 1, fA=(0.4, ANKLE_H), fB=(0.32, ANKLE_H))
def dis(t):
    if t < T_GO + 0.15: return pre(t, 'DISCIPLINE', CLAPS['DISCIPLINE'], dict(brow=0.15))
    i, u = cycle_at(t, st_d, per_d)
    if u is not None:
        x, y, _ = slot(i % len(OWN_D) if i >= len(OWN_D) else i); return anim(u, cycle_keys((x, y)), dict(brow=0.15))
    w = ramp(t, T_SIT_D + 0.05, T_SIT_D + 0.65)
    sip = max([bump(t, s0, s0 + 0.35, s0 + 0.9, s0 + 1.25) for s0 in (27.4, 29.0)] + [0])
    s = dict(SIT_D); s['hA'] = mix2((0.32, 0.66), (0.19, 1.13), sip); s['hr'] = 0.14 * sip; s['tr'] = 0.04 + 0.06 * sip
    return chan(mixP(hang(), s, w), dict(smile=0.5 * w, eyes=1 - 0.75 * sip, brow=0.15 * (1 - w)))

# ---------------- OBSESSION: очень быстро и криво — стена рушится на него
per_o = lambda t: 0.72 - 0.14 * ramp(t, 6, 15)
st_o = schedule(T_GO + 0.05, per_o, stop=16.9)
T_COL = st_o[-1] + per_o(st_o[-1]) + 0.25          # обрушение
rnd_o = random.Random(7)
CROOK = [(1.0, rnd_o.uniform(-0.03, 0.03), rnd_o.uniform(-0.15, 0.15)) for _ in range(len(st_o))]
SIT_O = P(-0.12, 0.22, 0.25, (-0.42, 0.1), (-0.36, 0.1), 1, fA=(0.42, 0.07), fB=(0.34, 0.06))
def obs(t):
    face = dict(brow=1.0, mouth=0.4, eyes=1 + 0.2 * ramp(t, 13, 16))
    if t < T_GO + 0.05:
        ch = pre(t, 'OBSESSION', CLAPS['OBSESSION'], dict(brow=1.0)); ch['pelvis.y'] += 0.03 * abs(math.sin(t * 8)); return ch
    i, u = cycle_at(t, st_o, per_o)
    if u is not None and t < T_COL:
        x, y, _ = slot(i, CROOK[i]); return anim(u, cycle_keys((x, y)), face)
    if t < T_COL: return chan(hang(), face)
    k = ramp(t, T_COL + 0.15, T_COL + 0.55)           # удар — садится на землю, вокруг головы звёздочки
    s = dict(SIT_O); s['hr'] = 0.18 * math.sin(t * 6); s['tr'] = 0.25 + 0.05 * math.sin(t * 6 + 1)
    return chan(mixP(hang(), s, k), dict(eyes=1 - 0.65 * k, mouth=0.3 * k, brow=1 - 1.4 * k))

SIM = {'MOTIVATION': mot, 'EGO': ego, 'DISCIPLINE': dis, 'OBSESSION': obs}
QUIT = {'MOTIVATION': T_Q_M + 0.8, 'EGO': T_FALL + 0.3, 'OBSESSION': T_COL + 0.4}
COUNT = {'MOTIVATION': len(st_m), 'EGO': len(st_e), 'OBSESSION': 0}


# ---------------- полосы
def brick(name, parent, x, y, rot=0.0, z=0.0, mat='brick'):
    ob = poly(name, rrect(BW - 0.014, BH - 0.014, 0.012), SC.M(mat, '#c4603f'), z, parent, (x, y))
    poly(name + '_m', rrect(BW + 0.006, BH + 0.006, 0.014), SC.M('mortar', '#d9cbb8'), -0.002, ob)
    ob.rotation_euler.z = rot; return ob


def build_lane(i, cname, yc):
    rnd = random.Random(31 + i * 7); r = LN.root(i, yc); L = {'root': r, 'groups': {}}
    L['sun'], L['moon'] = SC.sky(i, r, rnd); SC.clouds(i, r, rnd)
    def grp(n, z): g = empty(f'{n}{i}', r, (0, 0, z)); L['groups'][n] = g; return g
    SC.houses(i, grp('far', 0.02), rnd)
    mid = grp('mid', 0.03); SC.trees(i, mid, rnd); SC.lamp(f'{i}a', mid, -3.4 + rnd.uniform(-0.3, 0.3)); SC.lamp(f'{i}b', mid, 3.4)
    SC.lawn(i, r); SC.mesh_fence(i, grp('near', 0.04))
    g = grp('ground', 0.05)
    an = empty(f'anchor{i}', g, (AX, GROUND, 0.15)); L['anchor'] = an
    poly(f'sandpad{i}', [(-1.4, 0.05), (2.9, 0.05), (3.05, -0.07), (-1.55, -0.07)], SC.M('sand', '#d9c9a3'), -0.14, an)
    fx1 = COL0 + 8.5 * BW + 0.1 if cname == 'DISCIPLINE' else COL0 + 1.5 * BW + 0.2
    poly(f'found{i}_ink', rrect(fx1 - COL0 + BW / 2 + 0.16, FOUND + 0.04, 0.02, (fx1 + COL0 - BW / 2 - 0.1) / 2, FOUND / 2), emis('c_#17121c', '#17121c'), -0.131, an)
    poly(f'found{i}', rrect(fx1 - COL0 + BW / 2 + 0.12, FOUND, 0.015, (fx1 + COL0 - BW / 2 - 0.1) / 2, FOUND / 2), SC.M('concrete', '#a3a3a8'), -0.13, an)
    poly(f'foundl{i}', rrect(fx1 - COL0 + BW / 2 + 0.12, 0.03, 0.01, (fx1 + COL0 - BW / 2 - 0.1) / 2, FOUND - 0.03), SC.M('concrete2', '#8c8c93'), -0.129, an)
    # штабель на поддоне (позади строителя)
    poly(f'pallet{i}_ink', rrect(0.66, 0.11, 0.02, PILE_X, 0.035), emis('c_#17121c', '#17121c'), -0.121, an)
    poly(f'pallet{i}', rrect(0.62, 0.07, 0.01, PILE_X, 0.035), SC.M('pallet', '#a07a4c'), -0.12, an)
    for lay in range(4):
        for k in range(2):
            x = PILE_X - 0.13 + k * 0.26
            brick(f'pb{i}_{lay}_{k}', an, x, PALLET_TOP + BH / 2 + lay * BH, 0.0, -0.11, 'brick2' if (lay + k) % 2 else 'brick')
    LN.frame(i, r); LN.label(i, cname, r)
    return L


lanes, riders, chans = {}, {}, {}
LN.background()
for i, (cname, yc) in enumerate(LN.LANES):
    L = build_lane(i, cname, yc); SC.parallax(L['groups'], i, 0.18)
    R = rigs.build_side(cname, L['anchor'])
    ch = [SIM[cname](T(f)) for f in range(FRAMES)]
    if cname != 'DISCIPLINE':
        for f in range(FRAMES):
            if T(f) >= 21.4: ch[f]['pelvis.s'] = 0.0
    bake_rig(R, ch, bake, front=False); lanes[cname], riders[cname], chans[cname] = L, R, ch
bake(riders['OBSESSION']['tail'], 'rotation_euler', 2, [0.25 * math.sin(T(f) * 14) for f in range(FRAMES)])


def hands_mid(cname, f):
    """середина между кистями (в координатах строителя) — где несомый кирпич"""
    c = chans[cname][f]; a, b = hand_w(c, 'A'), hand_w(c, 'B')
    return (a[0] + b[0]) / 2, (a[1] + b[1]) / 2


# ---------------- кирпичи: несомый и уложенные


carry_ivals = {}
for cname, starts, per in (('MOTIVATION', st_m, per_m), ('EGO', st_e, per_e), ('DISCIPLINE', st_d, per_d), ('OBSESSION', [s for s in st_o if s < T_COL], per_o)):
    an = lanes[cname]['anchor']; cb = brick(f'carry_{cname}', an, 0, 0, 0, 0.105, 'brick')
    vis = [0.0] * FRAMES; xs = [0.0] * FRAMES; ys = [0.0] * FRAMES
    for i, s0 in enumerate(starts):
        d = per(s0); f0, f1 = math.ceil((s0 + U_PICK * d) * FPS), math.ceil((s0 + U_PLACE * d) * FPS)
        for f in range(f0, min(FRAMES, f1)):
            if cname != 'DISCIPLINE' and T(f) > 21.4: continue
            x, y = hands_mid(cname, f); xs[f], ys[f], vis[f] = x, y, 1.0
        if not (TL0 - 0.2 <= s0 < TL1): EV.append([s0 + U_PICK * d, 'pick', cname]); EV.append([s0 + U_PLACE * d, 'place', cname])
    bake(cb, 'location', 0, xs); bake(cb, 'location', 1, ys); bake(cb, 'scale', 0, vis); bake(cb, 'scale', 1, vis)

placed = {}
def lay(cname, n, t_place, crook=None, z=-0.05):
    an = lanes[cname]['anchor']; x, y, rot = slot(n, crook)
    ob = brick(f'w_{cname}_{n}', an, x, y, rot, z, 'brick2' if n % 2 else 'brick')
    LN.show(ob, lambda t, tp=t_place: 1.0 if t >= tp else 0.0); placed.setdefault(cname, []).append(ob); return ob
def t_lay(s0, per): return math.ceil((s0 + U_PLACE * per(s0)) * FPS) / FPS - 1e-4
for i, s0 in enumerate(st_m): lay('MOTIVATION', i, t_lay(s0, per_m))
for i, s0 in enumerate(st_e): lay('EGO', i, t_lay(s0, per_e))
for i in OWN_D: lay('DISCIPLINE', i, t_lay(st_d[i], per_d))
obricks = [lay('OBSESSION', i, t_lay(s0, per_o), CROOK[i]) for i, s0 in enumerate(st_o) if s0 < T_COL]
# стена OBSESSION шатается и рушится: кирпичи падают и рассыпаются у его ног
for k, ob in enumerate(obricks):
    x0, y0, r0 = ob.location.x, ob.location.y, ob.rotation_euler.z; rr = random.Random(900 + k)
    vx = rr.uniform(-1.6, -0.2); vr = rr.uniform(-8, 8); yf = 0.06 + rr.uniform(0, 0.08); xs, ys, rs = [], [], []
    for f in range(FRAMES):
        t = T(f); u = t - T_COL
        if u < -0.4: xs.append(x0); ys.append(y0); rs.append(r0); continue
        if u < 0: w = 0.025 * math.sin(t * 40) * (y0 / 0.8); xs.append(x0 + w); ys.append(y0); rs.append(r0 + w); continue
        tf = math.sqrt(max(0, 2 * (y0 - yf) / 9.8)); uu = min(u, tf)
        xs.append(x0 + vx * uu); ys.append(max(yf, y0 - 4.9 * u * u)); rs.append(r0 + vr * uu)
    bake(ob, 'location', 0, xs); bake(ob, 'location', 1, ys); bake(ob, 'rotation_euler', 2, rs)
EV += [[T_COL - 0.4, 'wobble', 'OBSESSION'], [T_COL, 'collapse', 'OBSESSION'], [T_COL + 0.35, 'hit', 'OBSESSION']]
# звёздочки над головой OBSESSION
oan = lanes['OBSESSION']['anchor']
for k in range(3):
    stv = poly(f'dizzy{k}', [(0, 0.06), (0.018, 0.018), (0.06, 0), (0.018, -0.018), (0, -0.06), (-0.018, -0.018), (-0.06, 0), (-0.018, 0.018)], emis('c_#ffd23a', '#ffd23a'), 0.4, oan)
    xs, ys, ss = [], [], []
    for f in range(FRAMES):
        t = T(f); a = t * 5 + k * 2.09; hx, hy = head_w(chans['OBSESSION'][f])
        xs.append(hx + 0.24 * math.cos(a)); ys.append(hy + 0.25 + 0.06 * math.sin(a)); ss.append(ramp(t, T_COL + 0.5, T_COL + 0.7) * (1 if t < 21.4 else 0))
    bake(stv, 'location', 0, xs); bake(stv, 'location', 1, ys); bake(stv, 'scale', 0, ss); bake(stv, 'scale', 1, ss)

# ---------------- MOTIVATION: туча и дождь
ml = lanes['MOTIVATION']; man = ml['anchor']
rcm = emis('raincloud', '#3d4152', alpha=True); rc = empty('raincloud', ml['root'], (AX + 0.5, 1.05, 0.1))
for (ox, oy, r) in [(-0.5, 0, 0.24), (-0.15, 0.08, 0.3), (0.25, 0.03, 0.27), (0.58, -0.03, 0.2), (0.05, -0.08, 0.24)]:
    poly(f'rcl{ox}', circle_pts(r, 28, ox, oy), rcm, 0.0, rc)
key_alpha(rcm, [(0, 0), (8.4, 0), (9.1, 1), (21.6, 1), (21.8, 0), (30, 0)])
bake(rc, 'location', 0, [AX + 0.5 + 0.7 * (1 - ramp(T(f), 8.3, 9.3)) for f in range(FRAMES)])
rainm = emis('rain', '#9fc6ff', alpha=True); key_alpha(rainm, [(0, 0), (9.0, 0), (9.5, 0.75), (21.6, 0.75), (21.8, 0), (30, 0)])
for k in range(30):
    d = poly(f'drop{k}', [(-0.01, 0), (0.01, 0), (-0.025, -0.15), (-0.045, -0.15)], rainm, 0.5, man, (-1.0 + k * 0.08, 2.2))
    bake(d, 'location', 1, [2.25 - ((T(f) * 3.4 + k * 0.41) % 2.3) for f in range(FRAMES)])
EV += [[8.7, 'thunder', 'MOTIVATION']]

# ---------------- EGO: фанерный фасад «ДОМ МЕЧТЫ», вспышки селфи, падение назад
el = lanes['EGO']; ean = el['anchor']
board = empty('board', ean, (0.42, 0.0, -0.02))
poly('board_ink', rrect(1.66, 1.56, 0.03, 0.8, 0.78), emis('c_#17121c', '#17121c'), -0.002, board)
poly('board', rrect(1.6, 1.5, 0.02, 0.8, 0.78), SC.M('board', '#d8c7a6'), 0.0, board)
for rr_ in range(11):
    for cc in range(6):
        poly(f'bpaint{rr_}_{cc}', rrect(0.24, 0.1, 0.01, 0.15 + cc * 0.26 + (0.13 if rr_ % 2 else 0), 0.1 + rr_ * 0.12), SC.M('brick', '#c4603f'), 0.001, board)
for wx in (0.42, 1.18):
    poly(f'bwin{wx}', rrect(0.36, 0.36, 0.03, wx, 0.82), SC.M('frame', '#f2efe8'), 0.002, board)
    poly(f'bwing{wx}', rrect(0.3, 0.3, 0.02, wx, 0.82), emis('c_#8fd3ff', '#8fd3ff'), 0.003, board)
poly('bsignbg', rrect(1.25, 0.26, 0.05, 0.8, 1.38), emis('c_#ff4d8d', '#ff4d8d'), 0.004, board)
TY.text('bsign', 'ДОМ МЕЧТЫ', 0.17, '#ffffff', board, (0.8, 1.375), 0.005, outline=0)
for sx in (0.15, 1.45):
    poly(f'bprop{sx}', [(sx - 0.02, 0), (sx + 0.02, 0), (sx + 0.02, 1.3), (sx - 0.02, 1.3)], SC.M('plank', '#c9a46e'), -0.001, board)
sy_, by_ = [], []
for f in range(FRAMES):
    t = T(f); up = ramp(t, T_BOARD, T_BOARD + 0.7)
    fall = ramp(t, T_FALL - 0.15, T_FALL + 0.2) ** 2
    wob = 0.04 * math.sin(t * 14) * bump(t, T_WIND, T_WIND + 0.2, T_FALL - 0.2, T_FALL)
    s = max(0.0, up * (1 - 0.96 * fall) + wob)
    sy_.append(s if t >= T_BOARD else 0.0); by_.append(0.0)
bake(board, 'scale', 1, sy_)
LN.show(board, lambda t: 1.0 if t >= T_BOARD else 0.0); bake(board, 'scale', 1, sy_)
phone = empty('phone', ean, (0, 0, 0.18))
poly('phone_ink', rrect(0.1, 0.16, 0.02), emis('c_#17121c', '#17121c'), -0.001, phone)
poly('phonep', rrect(0.08, 0.14, 0.015), SC.M('phone', '#24242b'), 0.0, phone)
poly('phones', rrect(0.06, 0.1, 0.01), emis('c_#8fd3ff', '#8fd3ff'), 0.001, phone)
flash = poly('flash', circle_pts(0.3, 30), emis('flashm', '#ffffff', alpha=True), 0.3, phone)
pxs, pys = [], []
for f in range(FRAMES):
    hx, hy = hand_w(chans['EGO'][f], 'A'); pxs.append(hx - 0.02); pys.append(hy + 0.06)
bake(phone, 'location', 0, pxs); bake(phone, 'location', 1, pys)
LN.show(phone, lambda t: ramp(t, T_TURN - 0.05, T_TURN + 0.1) * (1 - ramp(t, T_WIND - 0.05, T_WIND + 0.05)))
light.bake_alpha(bpy.data.materials['flashm'], lambda t: max([0.85 * math.exp(-max(0, t - s0) * 14) if t >= s0 else 0 for s0 in SELFIES] + [0]))
wind = emis('windm', '#ffffff', alpha=True); light.bake_alpha(wind, lambda t: 0.6 * bump(t, T_WIND - 0.2, T_WIND, T_FALL + 0.3, T_FALL + 0.8))
for k in range(6):
    wl = poly(f'wind{k}', rrect(0.7, 0.025, 0.012), wind, 0.5, el['root'])
    bake(wl, 'location', 0, [4.5 - ((T(f) * 6 + k * 1.7) % 10) for f in range(FRAMES)]); bake(wl, 'location', 1, [-0.2 + k * 0.22 + 0.05 * math.sin(T(f) * 3 + k) for f in range(FRAMES)])
dust = emis('dustm', '#e8dcc4', alpha=True); light.bake_alpha(dust, lambda t: 0.7 * bump(t, T_FALL + 0.1, T_FALL + 0.2, T_FALL + 0.5, T_FALL + 1.2))
for k in range(7):
    dd = poly(f'dust{k}', circle_pts(0.12 + 0.04 * (k % 3), 18), dust, 0.4, ean, (0.5 + k * 0.22, 0.08))
    LN.show(dd, lambda t, k=k: 1 + 1.2 * ramp(t, T_FALL + 0.1, T_FALL + 1.2))
EV += [[T_BOARD, 'board_up', 'EGO']] + [[s0, 'shutter', 'EGO'] for s0 in SELFIES] + [[T_WIND, 'wind', 'EGO'], [T_FALL + 0.1, 'thud', 'EGO']]

# ---------------- DISCIPLINE: таймлапс года — дом растёт вокруг него
dl = lanes['DISCIPLINE']; dan = dl['anchor']
HCOLS, HROWS = 9, 10
WINS = [(2, 3, 3, 6), (5, 6, 3, 6)]       # окна: колонки c0..c1, ряды r0..r1 (включительно)
def in_hole(r, c):
    for c0, c1, r0, r1 in WINS:
        if r0 <= r <= r1 and c0 <= c <= (c1 if r % 2 == 0 else c1 - 1): return True
    return False
cells = [(r, c) for r in range(HROWS) for c in range(HCOLS) if not in_hole(r, c)]
done_by_him = {divmod(n, 2) for n in OWN_D}
rest = sorted([rc_ for rc_ in cells if rc_ not in done_by_him], key=lambda q: (q[0], q[1]))
for k, (r, c) in enumerate(rest):
    tp = TL0 + (TL1 - TL0) * k / len(rest)
    ob = brick(f'h_{r}_{c}', dan, COL0 + c * BW + (BW / 2 if r % 2 else 0), FOUND + BH / 2 + r * BH, 0, -0.05, 'brick2' if (r + c) % 2 else 'brick')
    LN.show(ob, lambda t, tp=tp: 1.0 if t >= tp else 0.0)
for r in range(HROWS):           # половинки по краям: нечётные ряды слева, чётные справа
    hx = COL0 - BW / 4 if r % 2 else COL0 + 8.5 * BW + BW / 4
    tp = TL0 + (TL1 - TL0) * r / HROWS if r > 6 or r % 2 == 0 else 2.0 + r
    ob = poly(f'hh_{r}', rrect(BW / 2 - 0.014, BH - 0.014, 0.012), SC.M('brick', '#c4603f'), -0.05, dan, (hx, FOUND + BH / 2 + r * BH))
    poly(f'hh_{r}_m', rrect(BW / 2 + 0.006, BH + 0.006, 0.014), SC.M('mortar', '#d9cbb8'), -0.002, ob)
    LN.show(ob, lambda t, tp=tp: 1.0 if t >= tp else 0.0)
hx0, hx1, htop = COL0 - BW / 2, COL0 + 9 * BW, FOUND + HROWS * BH
glass = emis('glasslit', '#8fd3ff')
for j, (c0, c1, r0, r1) in enumerate(WINS):
    x0, x1 = COL0 + c0 * BW - BW / 2, COL0 + c1 * BW + BW / 2; y0, y1 = FOUND + r0 * BH, FOUND + (r1 + 1) * BH
    wg = empty(f'win{j}', dan, ((x0 + x1) / 2, (y0 + y1) / 2, -0.04))
    poly(f'winf{j}', rrect(x1 - x0, y1 - y0, 0.02), SC.M('frame', '#f2efe8'), 0.0, wg)
    poly(f'wing{j}', rrect(x1 - x0 - 0.08, y1 - y0 - 0.08, 0.015), glass, 0.001, wg)
    poly(f'winx{j}', rrect(0.03, y1 - y0 - 0.08, 0.01), SC.M('frame', '#f2efe8'), 0.002, wg)
    LN.show(wg, lambda t, j=j: ramp(t, 24.3 + j * 0.15, 24.5 + j * 0.15))
light.bake_color(glass, lambda t: light.mixv([x * k for x, k in zip(light.h2s('#8fd3ff'), light.tint(t))], light.h2s('#ffd47a'), light.tod_vec(t, lambda s: [light.LIT[s]])[0] if t > 24.4 else 0))
roof = empty('roof', dan, (0, 0, -0.03))
RH = 0.62
poly('roofp_ink', [(hx0 - 0.19, htop - 0.025), (hx1 + 0.19, htop - 0.025), ((hx0 + hx1) / 2, htop + RH + 0.03)], emis('c_#17121c', '#17121c'), -0.002, roof)
poly('roofp', [(hx0 - 0.15, htop), (hx1 + 0.15, htop), ((hx0 + hx1) / 2, htop + RH)], SC.M('roofc', '#7a3b2e'), 0.0, roof)
for k in range(4):
    yy = htop + 0.08 + k * 0.13; ww = (hx1 - hx0 + 0.3) * (1 - (yy - htop) / RH)
    poly(f'rooft{k}', rrect(ww - 0.04, 0.03, 0.01, (hx0 + hx1) / 2, yy), SC.M('roof2', '#93473a'), 0.001, roof)
poly('chimney', rrect(0.18, 0.4, 0.01, hx1 - 0.45, htop + 0.45), SC.M('brick', '#c4603f'), -0.001, roof)
LN.show(roof, lambda t: ramp(t, 24.75, 25.1))
smoke = emis('smokem', '#e6e6ea', alpha=True); light.bake_alpha(smoke, lambda t: 0.6 * ramp(t, 25.2, 25.6))
for k in range(4):
    sp = poly(f'smoke{k}', circle_pts(0.07 + 0.02 * k, 16), smoke, 0.0, roof, (hx1 - 0.45, htop + 0.7))
    u_ = lambda t, k=k: ((t * 0.5 + k * 0.25) % 1.0)
    bake(sp, 'location', 1, [htop + 0.68 + 0.5 * u_(T(f)) for f in range(FRAMES)]); bake(sp, 'location', 0, [hx1 - 0.45 + 0.15 * u_(T(f)) for f in range(FRAMES)])
    LN.show(sp, lambda t, k=k: (1 - ((t * 0.5 + k * 0.25) % 1.0)) * 1.3 + 0.4)
bucket = empty('bucket', dan, (-0.03, 0.0, -0.06))
poly('bucketp', [(-0.15, 0.0), (0.15, 0.0), (0.12, 0.32), (-0.12, 0.32)], SC.M('bucket', '#2f6fb5'), 0.0, bucket)
poly('bucketr', rrect(0.27, 0.035, 0.012, 0, 0.02), emis('c_#1f4f85', '#1f4f85'), 0.001, bucket)
LN.show(bucket, lambda t: ramp(t, T_SIT_D - 0.3, T_SIT_D + 0.05))
cup = empty('cup', dan, (0, 0, 0.17))
poly('cupp', rrect(0.1, 0.11, 0.02), SC.M('cup', '#ffffff'), 0.0, cup)
poly('cuph', circle_pts(0.03, 12, 0.06, 0.0), SC.M('cup', '#ffffff'), -0.001, cup)
steam = emis('steamm', '#ffffff', alpha=True); key_alpha(steam, [(0, 0), (T_SIT_D + 0.6, 0), (T_SIT_D + 1.0, 0.5), (30, 0.5)])
for k in range(3):
    sp = poly(f'steam{k}', circle_pts(0.03, 10), steam, 0.001, cup)
    bake(sp, 'location', 1, [0.07 + 0.25 * ((T(f) * 0.8 + k / 3) % 1) for f in range(FRAMES)]); bake(sp, 'location', 0, [0.02 * math.sin(T(f) * 4 + k) for f in range(FRAMES)])
xs, ys = [], []
for f in range(FRAMES):
    a = hand_w(chans['DISCIPLINE'][f], 'A'); xs.append(a[0] + 0.01); ys.append(a[1] + 0.035)
bake(cup, 'location', 0, xs); bake(cup, 'location', 1, ys); LN.show(cup, lambda t: ramp(t, T_SIT_D + 0.4, T_SIT_D + 0.6))
# сезонные частицы в его полосе
for k in range(16):
    rr = random.Random(500 + k); col = rr.choice(['#e0892e', '#d9541e', '#f2b14a', '#b8452a'])
    lf = poly(f'leaf{k}', [(0, 0.05), (0.03, 0), (0, -0.05), (-0.03, 0)], emis('c_' + col, col), 0.5, dl['root'])
    x0 = rr.uniform(-1.6, 3.6); t0 = rr.uniform(22.9, 23.6); vy = rr.uniform(0.9, 1.3); ph = rr.uniform(0, 6)
    bake(lf, 'location', 0, [x0 + 0.25 * math.sin((T(f) - t0) * 3 + ph) - 0.2 * (T(f) - t0) for f in range(FRAMES)])
    bake(lf, 'location', 1, [1.45 - vy * (T(f) - t0) for f in range(FRAMES)]); bake(lf, 'rotation_euler', 2, [(T(f) - t0) * 2.5 for f in range(FRAMES)])
    LN.show(lf, lambda t, t0=t0, vy=vy: 1.0 if t >= t0 and 1.45 - vy * (t - t0) > GROUND else 0.0)
snowm = emis('snowflake', '#ffffff', alpha=True); key_alpha(snowm, [(0, 0), (23.95, 0), (24.15, 0.95), (25.1, 0.95), (25.35, 0)])
for k in range(46):
    rr = random.Random(700 + k); x0 = rr.uniform(-1.8, 4.0); ph = rr.uniform(0, 3)
    fl = poly(f'flake{k}', circle_pts(rr.uniform(0.014, 0.03), 8), snowm, 0.5, dl['root'], (x0, 0))
    bake(fl, 'location', 1, [1.42 - ((T(f) * 0.9 + ph) % 2.75) for f in range(FRAMES)])
LN.expand(2, dl['root'], AX + 1.0, T_EXP0, T_EXP1, (T_RET0, T_RET1), S=2.1)

# ---------------- через год: трава у брошенных строек
for i, (cname, _) in enumerate(LN.LANES):
    if cname == 'DISCIPLINE': continue
    an = lanes[cname]['anchor']
    for k, (wx, s) in enumerate([(-0.9, 1.1), (-0.3, 0.8), (0.5, 1.2), (0.9, 1.0), (1.3, 1.3), (1.7, 0.9), (2.2, 1.1)]):
        wg = empty(f'weed{i}_{k}', an, (wx, 0.02, 0.04)); poly(f'weedp{i}_{k}', SC.tuft(0, s, 1 if k % 2 else -1), SC.M('weed' if k % 2 else 'weed2', '#4f9a4a'), 0.0, wg)
        LN.show(wg, lambda t, k=k: ramp(t, 23 + k * 0.1, 24.5 + k * 0.1))

# ---------------- статусы, затемнение
def plural(n): return 'КИРПИЧ' if n % 10 == 1 and n % 100 != 11 else ('КИРПИЧА' if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14 else 'КИРПИЧЕЙ')
TAGS = {'MOTIVATION': 'СДАЛСЯ', 'EGO': 'ФАСАД\nУПАЛ', 'OBSESSION': 'ВСЁ\nРУХНУЛО'}
for i, (cname, _) in enumerate(LN.LANES):
    if cname == 'DISCIPLINE': LN.dim_keys(i, None); continue
    n = COUNT[cname]; LN.tag(i, cname, lanes[cname]['root'], f'{TAGS[cname]}\n{n} {plural(n)}', QUIT[cname] + 0.3, 0.55 if '\n' in TAGS[cname] else 0.6)
    LN.dim_keys(i, QUIT[cname] + 0.3)

# ---------------- текст
def bricks(t):
    done = sum(1 for i in OWN_D if t_lay(st_d[i], per_d) <= t)
    if t < TL0: return done
    return int(lerp(done, 8000, sm((t - TL0) / (T_RET1 - 0.3 - TL0))))
lab, val = LN.counter('СТРОИМ ДОМ', '0 КИРПИЧЕЙ', out=(27.0, 27.2), beat=T_RET1)
LN.hook('КТО ПОСТРОИТ\nДОМ?'); LN.start()
LN.final('fin1', 'ДОМ НЕ СТРОЯТ\nЗА ДЕНЬ.', 6.35, 0.8, '#ffffff', 27.2)
LN.final('fin2', 'ЕГО СТРОЯТ\nКАЖДЫЙ ДЕНЬ.', -4.25, 0.82, '#ffd23a', 28.3, 0.06)
EV += [[1.93, 'start', ''], [T_EXP0, 'whoosh', ''], [T_EXP1, 'boom', ''], [22.45, 'build_fast', ''], [22.9, 'leaves', ''], [24.0, 'snow', ''],
       [25.6, 'birds', ''], [T_RET0, 'whoosh', ''], [T_RET1, 'hit', ''], [27.2, 'hit', ''], [28.3, 'hit2', '']]

# ---------------- свет, камера
light.apply(); light.sky_bodies(list(lanes.values()))
camera.build(punches=[(2.0, 0.5), (T_COL, 0.4), (T_EXP1, 0.45), (T_RET1, 0.55), (28.3, 0.35)])
json.dump({'events': sorted(EV), 'quit': QUIT, 'count': COUNT}, open(os.path.join(HERE, 'events.json'), 'w'), ensure_ascii=False)
if '--save' in argv: bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, 'po_kirpichu.blend'))
spec = arg('--frames')
if spec:
    fl = list(range(*[int(v) + k for k, v in enumerate(spec.split('-'))])) if '-' in spec and ',' not in spec else [int(x) for x in spec.split(',')]
    def before(f):
        n = bricks(T(f)); TY.set_body(val, f'{n:,} {plural(n)}'.replace(',', ' '))
        TY.set_body(lab, 'СТРОИМ ДОМ' if T(f) < T_RET1 - 0.05 else 'ДОМ ГОТОВ')
    rendering.render_frames(fl, os.path.join(HERE, arg('--out', 'frames')), before)
print('OK', {k: round(v, 2) for k, v in QUIT.items()}, COUNT, 'bricks D', len(st_d), 'O', len(obricks))
