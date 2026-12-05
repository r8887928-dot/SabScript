# Решатель поз: цели кистей и лодыжек (ИК, 2 звена) + положение таза → повороты суставов (каналы) → ключи на каждом кадре.
# Общий для рига спереди/со спины (build) и профиля (build_side). Угол 0 = звено смотрит вниз.
import math
from rigs import L_THIGH, L_SHIN, L_UARM, L_FARM, ANKLE_H, SHOULDER, HIP, HEAD_Y, SIDE_SHOULDER_Y, SIDE_HEAD


def sm(u): u = min(1, max(0, u)); return u * u * (3 - 2 * u)
def lerp(a, b, t): return a + (b - a) * t
def ramp(t, a, b): return sm((t - a) / (b - a)) if b != a else float(t >= a)
def bump(t, a, b, c, d): return ramp(t, a, b) * (1 - ramp(t, c, d))
def rot(v, a): c, s = math.cos(a), math.sin(a); return (v[0] * c - v[1] * s, v[0] * s + v[1] * c)
def add(a, b): return (a[0] + b[0], a[1] + b[1])
def mix2(a, b, t): return (lerp(a[0], b[0], t), lerp(a[1], b[1], t))
def pulse(t, tc, w=0.14): return sm(max(0.0, 1 - abs(t - tc) / w))


def ik2(root, target, L1, L2, pref):
    """pref — куда сгибать сустав (вектор). Возвращает мировые углы звеньев."""
    dx, dy = target[0] - root[0], target[1] - root[1]
    d = max(abs(L1 - L2) + 1e-4, min(L1 + L2 - 1e-4, math.hypot(dx, dy)))
    a = math.atan2(dy, dx); A = math.acos(max(-1, min(1, (L1 * L1 + d * d - L2 * L2) / (2 * L1 * d))))
    best = None
    for s in (1, -1):
        e = (root[0] + L1 * math.cos(a + s * A), root[1] + L1 * math.sin(a + s * A))
        sc = (e[0] - root[0]) * pref[0] + (e[1] - root[1]) * pref[1]
        if best is None or sc > best[0] + 1e-9: best = (sc, e)
    e = best[1]; end = (root[0] + d * math.cos(a), root[1] + d * math.sin(a))
    return math.atan2(e[0] - root[0], -(e[1] - root[1])), math.atan2(end[0] - e[0], -(end[1] - e[1]))


def base(py=1.02):
    return dict(px=0.0, py=py, pr=0.0, tr=0.0, hr=0.0, s=1.0, hands={'A': (0.25, 0.95), 'B': (-0.25, 0.95)},
                feet={'A': (0.12, ANKLE_H), 'B': (-0.12, ANKLE_H)}, look=(0.0, 0.0), mouth=0.0, smile=0.0, brow=0.0, eyes=1.0)


def blend(a, b, w):
    if w <= 0: return a
    if w >= 1: return b
    return {k: lerp(a[k], b.get(k, 1.0 if k == 'pelvis.fx' else a[k]), w) for k in a}


def shoulder(p, side, front=True):
    """мировое положение плечевого сустава"""
    sx = 1 if side == 'A' else -1
    off = (sx * SHOULDER[0], SHOULDER[1]) if front else (0.0, SIDE_SHOULDER_Y)
    return add((p['px'], p['py']), rot(rot(off, p['tr']), p['pr']))


def solve(p, front=True):
    P = (p['px'], p['py']); tw = p['pr'] + p['tr']
    ch = {'pelvis.x': p['px'], 'pelvis.y': p['py'], 'pelvis.r': p['pr'], 'torso.r': p['tr'], 'head.r': p['hr'], 'pelvis.s': p['s']}
    for side, sx in (('A', 1), ('B', -1)):
        S = shoulder(p, side, front)
        if 'arm_fk' in p and side in p['arm_fk']: t1, t2 = p['arm_fk'][side]; t1 += tw; t2 += t1
        else:
            pref = p.get('elbow', {}).get(side, (sx, -0.2) if front else (-0.35, -1))
            t1, t2 = ik2(S, p['hands'][side], L_UARM, L_FARM, pref)
        ch['uarm' + side] = t1 - tw; ch['farm' + side] = t2 - t1
        H = add(P, rot((sx * HIP[0], HIP[1]) if front else (0.0, 0.0), p['pr']))
        if 'leg_fk' in p and side in p['leg_fk']: t1, t2 = p['leg_fk'][side]; t1 += p['pr']; t2 += t1
        else:
            pref = p.get('knee', {}).get(side, (sx, 0.0) if front else (1, 0.15))
            t1, t2 = ik2(H, p['feet'][side], L_THIGH, L_SHIN, pref)
        ch['thigh' + side] = t1 - p['pr']; ch['shin' + side] = t2 - t1
        ch['foot' + side] = -t2 + p.get('foot_ang', {}).get(side, 0.0)
    ch['look.x'], ch['look.y'] = 0.03 * p['look'][0], 0.025 * p['look'][1]
    ch['mouth.sy'] = 1 + 3.2 * p['mouth'] + 0.6 * p['smile']; ch['mouth.sx'] = 1 - 0.3 * p['mouth'] + 0.35 * p['smile']
    ch['brow'] = p['brow']; ch['eyes'] = p['eyes']
    return ch


def bake_rig(R, chans, bake, front=True):
    def col(k): return [c[k] for c in chans]
    pv = R['pelvis']
    bake(pv, 'location', 0, col('pelvis.x')); bake(pv, 'location', 1, col('pelvis.y')); bake(pv, 'rotation_euler', 2, col('pelvis.r'))
    fx = [c.get('pelvis.fx', 1.0) for c in chans]
    # поворот: |масштаб x| не меньше 0.3 — персонаж «переворачивается», а не исчезает в ниточку
    sx = [a * (1 if b >= 0 else -1) * max(0.45, abs(b)) for a, b in zip(col('pelvis.s'), fx)]
    bake(pv, 'scale', 0, sx); bake(pv, 'scale', 1, col('pelvis.s'))
    if not front and 'shorts' in R: bake(R['shorts'], 'rotation_euler', 2, [0.65 * v for v in col('torso.r')])
    if any(v != 1.0 for v in fx): bake(pv, 'rotation_euler', 2, [r * (1 if b >= 0 else -1) for r, b in zip(col('pelvis.r'), fx)])
    bake(R['torso'], 'rotation_euler', 2, col('torso.r')); bake(R['head'], 'rotation_euler', 2, col('head.r'))
    for s in 'AB':
        for j in ('uarm', 'farm', 'thigh', 'shin', 'foot'): bake(R[j + s], 'rotation_euler', 2, col(j + s))
    bake(R['mouth'], 'scale', 0, col('mouth.sx')); bake(R['mouth'], 'scale', 1, col('mouth.sy'))
    if front:
        bake(R['look'], 'location', 0, col('look.x')); bake(R['look'], 'location', 1, col('look.y'))
        bake(R['browA'], 'rotation_euler', 2, [-0.35 * b for b in col('brow')]); bake(R['browB'], 'rotation_euler', 2, [0.35 * b for b in col('brow')])
        for e in R['eyes']: bake(e, 'scale', 1, col('eyes'))
    else:
        bake(R['eye'], 'scale', 1, col('eyes'))
        if 'brow' in R: bake(R['brow'], 'rotation_euler', 2, [-0.3 * b for b in col('brow')])
        bake(R['eye'], 'location', 0, [0.105 + 0.6 * x for x in col('look.x')]); bake(R['eye'], 'location', 1, [0.02 + 0.6 * y for y in col('look.y')])


def fk_hand(ch, side, front=True):
    """положение кисти по каналам (прямая кинематика)"""
    p = {'px': ch['pelvis.x'], 'py': ch['pelvis.y'], 'pr': ch['pelvis.r'], 'tr': ch['torso.r']}
    S = shoulder(p, side, front); t1 = ch['uarm' + side] + p['pr'] + p['tr']; t2 = ch['farm' + side] + t1
    return (S[0] + L_UARM * math.sin(t1) + L_FARM * math.sin(t2), S[1] - L_UARM * math.cos(t1) - L_FARM * math.cos(t2))


def reach(target, feet, front=False, side='A', slack=0.52, PY=(0.5, 1.02), TR=(-1.25, 0.1), PX=(-0.15, 0.45)):
    """подбор таза и наклона корпуса, чтобы кисть дотянулась до target при стоящих ступнях feet (профиль: наклон вперёд = tr < 0)"""
    best = None
    for i in range(14):
        py = PY[0] + (PY[1] - PY[0]) * i / 13
        for j in range(16):
            tr = TR[0] + (TR[1] - TR[0]) * j / 15
            for k in range(13):
                px = PX[0] + (PX[1] - PX[0]) * k / 12
                if any(math.hypot(px - fx, py - fy) > L_THIGH + L_SHIN - 0.015 for fx, fy in feet): continue
                S = shoulder({'px': px, 'py': py, 'pr': 0.0, 'tr': tr}, side, front)
                d = math.hypot(target[0] - S[0], target[1] - S[1])
                cost = max(0, d - slack) * 30 + abs(tr) * 0.3 + (1.02 - py) * 0.6 + abs(px - sum(f[0] for f in feet) / len(feet)) * 0.5
                if best is None or cost < best[0]: best = (cost, px, py, tr, d)
    return best[1:]


def side_solve(px, py, tr, hands, feet, fx=1, hr=0.0, face=None, s=1.0, extra=None):
    """поза профиля в координатах полосы; fx = 1 смотрит вправо, -1 влево (решаем в «кадре взгляда» и зеркалим таз)"""
    m = lambda q: (fx * q[0], q[1])
    p = base(py); p['px'] = fx * px; p['tr'] = tr; p['hr'] = hr; p['s'] = s
    p['hands'] = {k: m(v) for k, v in hands.items()}; p['feet'] = {k: m(v) for k, v in feet.items()}
    if face: p.update(face)
    if extra: p.update(extra)
    ch = solve(p, front=False); ch['pelvis.x'] = px; ch['pelvis.fx'] = float(fx); return ch


def hand_w(ch, side):
    """мировое (в координатах полосы) положение кисти профиля с учётом зеркала и масштаба"""
    fx, s = ch.get('pelvis.fx', 1.0), ch['pelvis.s']
    fx = (1 if fx >= 0 else -1) * max(0.45, abs(fx))
    q = dict(ch); q['pelvis.x'] = 0.0; q['pelvis.y'] = 0.0
    x, y = fk_hand(q, side, False)
    return ch['pelvis.x'] + s * fx * x, ch['pelvis.y'] + s * y


def head_w(ch):
    """мировой центр головы профиля"""
    fx, s = ch.get('pelvis.fx', 1.0), ch['pelvis.s']
    fx = (1 if fx >= 0 else -1) * max(0.45, abs(fx))
    hx, hy = rot(rot(SIDE_HEAD, ch['torso.r']), ch['pelvis.r'])
    return ch['pelvis.x'] + s * fx * hx, ch['pelvis.y'] + s * hy
