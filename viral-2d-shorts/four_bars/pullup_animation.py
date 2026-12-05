# Подтягивания: полный повтор = вис → тяга (ускорение и торможение) → подбородок над перекладиной → опускание → вис.
# Кисти закреплены на перекладине (ИК плечо→локоть→кисть, локти наружу), ступни — ИК от бедра.
# Поза: цели кистей и лодыжек + положение таза; решатель переводит её в повороты суставов (каналы).
import math
from characters import L_THIGH, L_SHIN, L_UARM, L_FARM, ANKLE_H, SHOULDER, HIP, HEAD_Y
from scene_setup import FPS, FRAMES

BAR_H = 2.20                 # центр перекладины над землёй
GRIP = 0.34                  # хват (±x)
REACH = 0.565                # плечо→кисть в висе (рука почти прямая)
PEL_HANG = BAR_H - math.sqrt(REACH ** 2 - (GRIP - SHOULDER[0]) ** 2) - SHOULDER[1]
PEL_TOP = BAR_H - 0.03 - SHOULDER[1]      # подбородок над перекладиной
PEL_STAND = 1.02
G = 9.8


def sm(u): u = min(1, max(0, u)); return u * u * (3 - 2 * u)
def lerp(a, b, t): return a + (b - a) * t
def ramp(t, a, b): return sm((t - a) / (b - a)) if b != a else float(t >= a)
def bump(t, a, b, c, d): return ramp(t, a, b) * (1 - ramp(t, c, d))
def rot(v, a): c, s = math.cos(a), math.sin(a); return (v[0] * c - v[1] * s, v[0] * s + v[1] * c)
def add(a, b): return (a[0] + b[0], a[1] + b[1])
def mix2(a, b, t): return (lerp(a[0], b[0], t), lerp(a[1], b[1], t))


def ik2(root, target, L1, L2, out):
    """2 звена; out = +1/−1 — сустав (локоть/колено) наружу по x. Возвращает мировые углы звеньев (0 = вниз)."""
    dx, dy = target[0] - root[0], target[1] - root[1]
    d = max(abs(L1 - L2) + 1e-4, min(L1 + L2 - 1e-4, math.hypot(dx, dy)))
    a = math.atan2(dy, dx)
    A = math.acos(max(-1, min(1, (L1 * L1 + d * d - L2 * L2) / (2 * L1 * d))))
    best = None
    for s in (1, -1):
        e = (root[0] + L1 * math.cos(a + s * A), root[1] + L1 * math.sin(a + s * A))
        score = out * (e[0] - root[0])
        if best is None or score > best[0] + 1e-9: best = (score, e)
    e = best[1]; end = (root[0] + d * math.cos(a), root[1] + d * math.sin(a))
    t1 = math.atan2(e[0] - root[0], -(e[1] - root[1])); t2 = math.atan2(end[0] - e[0], -(end[1] - e[1]))
    return t1, t2


def base_pose():
    return dict(px=0.0, py=PEL_STAND, pr=0.0, tr=0.0, hr=0.0, s=1.0,
                hands={'A': (0.25, 0.95), 'B': (-0.25, 0.95)}, feet={'A': (0.12, ANKLE_H), 'B': (-0.12, ANKLE_H)},
                look=(0.0, 0.0), mouth=0.0, smile=0.0, brow=0.0, eyes=1.0)


def solve(p):
    """поза → каналы (локальные повороты и положения)"""
    P = (p['px'], p['py']); ch = {'pelvis.x': p['px'], 'pelvis.y': p['py'], 'pelvis.r': p['pr'], 'torso.r': p['tr'], 'head.r': p['hr'], 'pelvis.s': p['s']}
    tw = p['pr'] + p['tr']
    for side, sx in (('A', 1), ('B', -1)):
        S = add(P, rot(rot((sx * SHOULDER[0], SHOULDER[1]), p['tr']), p['pr']))
        if 'arm_fk' in p: t1, t2 = p['arm_fk'][side]; t1 += tw; t2 += t1
        else: t1, t2 = ik2(S, p['hands'][side], L_UARM, L_FARM, sx)
        ch['uarm' + side] = t1 - tw; ch['farm' + side] = t2 - t1
        H = add(P, rot((sx * HIP[0], HIP[1]), p['pr']))
        if 'leg_fk' in p: t1, t2 = p['leg_fk'][side]; t1 += p['pr']; t2 += t1
        else: t1, t2 = ik2(H, p['feet'][side], L_THIGH, L_SHIN, sx)
        ch['thigh' + side] = t1 - p['pr']; ch['shin' + side] = t2 - t1; ch['foot' + side] = -t2 + p.get('foot_tilt', 0.0) * sx
    ch['look.x'], ch['look.y'] = 0.03 * p['look'][0], 0.025 * p['look'][1]
    ch['mouth.sy'] = 1 + 3.2 * p['mouth'] + 0.6 * p['smile']; ch['mouth.sx'] = 1 - 0.3 * p['mouth'] + 0.35 * p['smile']
    ch['brow'] = p['brow']; ch['eyes'] = p['eyes']
    return ch


def blend(a, b, w):
    if w <= 0: return a
    if w >= 1: return b
    return {k: lerp(a[k], b[k], w) for k in a}


def shoulder_y(py): return py + SHOULDER[1]


# ---------------- фаза повторов
def rep_h(u, a=0.42, hold=0.1):
    """высота повтора 0..1 по фазе u∈[0,1): тяга, задержка наверху, опускание"""
    if u < a: return sm(u / a)
    if u < a + hold: return 1.0
    return 1 - sm((u - a - hold) / (1 - a - hold))


def integrate(rate, t0, stop_req=None, pause=None, a=0.42, hold=0.1):
    """φ по кадрам. pause=(p0,p1): после p0 замирает на верхней точке до p1. stop_req: после — доделать повтор и остановиться в висе.
    Возвращает (phi[], tops[], t_stop)"""
    phi, tops, t_stop = [], [], None
    ph, paused, stopped, sub = 0.0, False, False, 6
    top_mid = a + hold / 2
    for f in range(FRAMES):
        t = f / FPS
        if t >= t0 and not stopped:
            for k in range(sub):
                tt = t + k / (FPS * sub); prev = ph
                if pause and pause[0] <= tt < pause[1]:
                    if not paused:
                        nxt = ph + rate(tt) / (FPS * sub)
                        if math.floor(ph) == math.floor(nxt) and (ph % 1) < top_mid <= (nxt % 1): ph = math.floor(ph) + top_mid; paused = True
                        elif math.floor(ph) == math.floor(nxt) and (ph % 1) >= top_mid and False: pass
                        else: ph = nxt
                    continue
                paused = False
                ph += rate(tt) / (FPS * sub)
                if (prev % 1) < 0.22 <= (ph % 1) or math.floor(ph) > math.floor(prev) and (ph % 1) >= 0.22: tops.append(round(tt, 3))
                if stop_req and tt >= stop_req and math.floor(ph) > math.floor(prev):
                    ph = math.floor(ph); stopped = True; t_stop = tt; break
        phi.append(ph)
    return phi, tops, t_stop


# ---------------- общие позы
def stand_pose(t, look_up=0.0, clap=0.0, breathe=0.012, seed=0.0):
    p = base_pose()
    p['py'] = PEL_STAND + breathe * math.sin(t * 2.6 + seed)
    sy = shoulder_y(p['py'])
    # хлопок: кисти сходятся перед грудью
    for side, sx in (('A', 1), ('B', -1)):
        rest = (sx * 0.25, sy - 0.555); cl = (sx * 0.035, sy - 0.2)
        p['hands'][side] = mix2(rest, cl, clap)
    p['look'] = (0.0, look_up); p['hr'] = 0.0
    return p


def hang_pose(h, topk=1.0, px=0.0, pr=0.0):
    p = base_pose()
    p['py'] = lerp(PEL_HANG, PEL_TOP, h * topk); p['px'] = px; p['pr'] = pr
    p['hands'] = {'A': (GRIP, BAR_H), 'B': (-GRIP, BAR_H)}
    hipy = p['py'] + HIP[1]
    p['feet'] = {'A': (px + 0.07, hipy - L_THIGH - L_SHIN + 0.01), 'B': (px - 0.07, hipy - L_THIGH - L_SHIN + 0.01)}
    p['look'] = (0.0, 0.6 * (1 - h)); p['brow'] = 0.5 * h; p['mouth'] = 0.0
    return p


def jump_pose(t, t_go, legs_fn):
    """t_go — начало прыжка: присед 0–0.12 с, толчок и полёт до хвата 0.12–0.32 с, гашение маха до 0.5 с"""
    u = t - t_go
    st = stand_pose(t, look_up=1.0)
    hg = hang_pose(0.0); hg['feet'] = legs_fn(hg)
    if u < 0.12:                                  # присед: таз вниз, колени наружу, руки назад-вниз
        k = sm(u / 0.12); p = st; p['py'] -= 0.13 * k
        for side, sx in (('A', 1), ('B', -1)): p['hands'][side] = add(p['hands'][side], (sx * 0.06 * k, 0.05 * k))
        p['feet'] = {'A': (0.14, ANKLE_H), 'B': (-0.14, ANKLE_H)}
        return p
    if u < 0.32:                                  # полёт: таз по дуге вверх, руки через стороны к перекладине
        k = (u - 0.12) / 0.2; e = 1 - (1 - k) ** 2
        p = hang_pose(0.0); p['py'] = lerp(PEL_STAND - 0.13, PEL_HANG + 0.06, e)
        sy = shoulder_y(p['py'])
        for side, sx in (('A', 1), ('B', -1)):
            a0 = math.atan2(-0.55, sx * 0.25); a1 = math.atan2(BAR_H - sy, sx * GRIP)
            if sx < 0: a0 += 2 * math.pi           # левая рука идёт через левую сторону
            aa = lerp(a0, a1, sm(k * 1.15)); rr = lerp(0.56, math.hypot(sx * GRIP, BAR_H - sy), sm(k))
            p['hands'][side] = (rr * math.cos(aa), sy + rr * math.sin(aa))
        hipy = p['py'] + HIP[1]
        f0 = {'A': (0.14, ANKLE_H + 0.0), 'B': (-0.14, ANKLE_H)}; f1 = legs_fn(p)
        for side in 'AB':
            liftk = sm(k * 1.6)
            p['feet'][side] = mix2((f0[side][0], max(f0[side][1], hipy - 0.9)), f1[side], liftk)
        p['look'] = (0, 1.0); p['mouth'] = 0.3
        return p
    k = min(1, (u - 0.32) / 0.25)                 # гашение: таз чуть проседает и возвращается
    p = hang_pose(0.0); p['py'] = PEL_HANG + 0.06 * (1 - k) - 0.04 * math.sin(math.pi * k)
    p['feet'] = legs_fn(p); p['look'] = (0, lerp(1.0, 0.6, k))
    return p


def drop_curve(t, t_rel, py0):
    """соскок: свободное падение от виса до стойки, приземление с амортизацией. Возвращает (py, k_рук, приземлился)"""
    u = t - t_rel
    fall = py0 - PEL_STAND
    tf = math.sqrt(2 * fall / G)
    if u < tf: return py0 - 0.5 * G * u * u, min(1, u / (tf * 0.8)), False
    v = u - tf
    return PEL_STAND - 0.14 * math.sin(math.pi * min(1, v / 0.38)) * (1 if v < 0.38 else 0), 1.0, True


def drop_time(py0): return math.sqrt(2 * (py0 - PEL_STAND) / G)


def bake_channels(R, chans, bake):
    """каналы по кадрам → ключи объектов рига"""
    def col(k): return [c[k] for c in chans]
    bake(R['pelvis'], 'location', 0, col('pelvis.x')); bake(R['pelvis'], 'location', 1, col('pelvis.y')); bake(R['pelvis'], 'rotation_euler', 2, col('pelvis.r'))
    bake(R['pelvis'], 'scale', 0, col('pelvis.s')); bake(R['pelvis'], 'scale', 1, col('pelvis.s'))
    bake(R['torso'], 'rotation_euler', 2, col('torso.r')); bake(R['head'], 'rotation_euler', 2, col('head.r'))
    for s in 'AB':
        for j in ('uarm', 'farm', 'thigh', 'shin', 'foot'): bake(R[j + s], 'rotation_euler', 2, col(j + s))
    bake(R['look'], 'location', 0, col('look.x')); bake(R['look'], 'location', 1, col('look.y'))
    bake(R['mouth'], 'scale', 0, col('mouth.sx')); bake(R['mouth'], 'scale', 1, col('mouth.sy'))
    bake(R['browA'], 'rotation_euler', 2, [-0.35 * b for b in col('brow')]); bake(R['browB'], 'rotation_euler', 2, [0.35 * b for b in col('brow')])
    for e in R['eyes']: bake(e, 'scale', 1, col('eyes'))
