# «Вершина»: кинематика лазания без bpy (общая для сцены и генератора текстуры скалы).
# Координаты стены (ед. рига): x — от оси маршрута, y — вверх. Цикл = 4 перехвата: правая рука, левая нога, левая рука, правая нога.
import math, random
FPS, FRAMES = 30, 900
def T(f): return f / FPS
def sm(u): u = min(1, max(0, u)); return u * u * (3 - 2 * u)
def lerp(a, b, t): return a + (b - a) * t
def ramp(t, a, b): return sm((t - a) / (b - a)) if b != a else float(t >= a)
def bump(t, a, b, c, d): return ramp(t, a, b) * (1 - ramp(t, c, d))

STEP, MOVE = 0.4, 0.2
T_GO = 1.95
TL0, TL1 = 22.4, 24.6
LANES = ['MOTIVATION', 'EGO', 'DISCIPLINE', 'OBSESSION']
LIMBS = {'hA': (0.0, 0.32, 1.28), 'fB': (0.25, -0.22, 0.0), 'hB': (0.5, -0.32, 1.48), 'fA': (0.75, 0.22, 0.0)}   # фаза, x, y зацепа 0

T_STOP_M, T_STOP_E, T_DYNO = 8.1, 4.8, 13.3
def c_m(t): return 0.0 if t < T_GO else (0.8 if t < 5.5 else lerp(0.8, 0.3, ramp(t, 5.5, 7.6))) * (1 - ramp(t, 7.7, T_STOP_M))
def c_e(t): return 0.0 if t < T_GO else 0.6 * (1 - ramp(t, 4.5, T_STOP_E))
def c_o(t): return 0.0 if t < T_GO else 1.05 * (1 - ramp(t, T_DYNO - 0.25, T_DYNO))
def c_d(t): return 0.0 if t < T_GO else 0.55 + 2.6 * bump(t, TL0, TL0 + 0.5, TL1 - 0.4, TL1 + 0.05)
RATE = {'MOTIVATION': c_m, 'EGO': c_e, 'DISCIPLINE': c_d, 'OBSESSION': c_o}


def integ(fn):
    out, acc = [], 0.0
    for f in range(FRAMES): out.append(acc); acc += fn(T(f)) / FPS
    return out
CYC = {k: integ(v) for k, v in RATE.items()}
C_TOP = CYC['DISCIPLINE'][int((TL1 + 0.05) * FPS)]
CYC['DISCIPLINE'] = [min(c, C_TOP) for c in CYC['DISCIPLINE']]
T_TOP = TL1 + 0.05


def jit(cn, limb, j):
    a = 0.12 if limb[0] == 'h' else 0.08
    r = random.Random(f'{cn}/{limb}/{j}'); return r.uniform(-a, a), r.uniform(-0.04, 0.04)
def hold(cn, limb, j):
    ph, x0, y0 = LIMBS[limb]; dx, dy = jit(cn, limb, j)
    return (x0 + dx, y0 + STEP * j + (dy if j else 0.0))


def limb_pos(cn, limb, c):
    """положение конечности при цикле c: на зацепе или в перехвате (дуга наружу)"""
    ph = LIMBS[limb][0]; k = c - ph
    if k < 0: return hold(cn, limb, 0), 0.0
    n = int(math.floor(k)); u = (k - n) / MOVE
    if u >= 1: return hold(cn, limb, n + 1), 0.0
    a, b = hold(cn, limb, n), hold(cn, limb, n + 1); s = sm(u); side = 1 if LIMBS[limb][1] > 0 else -1
    arc = math.sin(math.pi * s)
    return (lerp(a[0], b[0], s) + side * 0.07 * arc, lerp(a[1], b[1], s) + (0.06 if limb[0] == 'h' else 0.03) * arc), arc


def body(cn, c):
    fa, _ = limb_pos(cn, 'fA', c); fb, _ = limb_pos(cn, 'fB', c)
    return 0.05 * math.sin(2 * math.pi * (c - 0.1)), (fa[1] + fb[1]) / 2 + 0.72


def holds_used(cn):
    """все зацепы маршрута до максимального цикла (+ запас выше)"""
    cmax = max(CYC[cn]) + 6
    out = []
    for limb in LIMBS:
        for j in range(int(cmax) + 2):
            x, y = hold(cn, limb, j); out.append((limb, j, x, y))
    return out


def follow(vals, tau=0.32):
    out, s = [], vals[0]
    for v in vals: s += (v - s) * min(1.0, 1 / (FPS * tau)); out.append(s)
    return out


def y_top():
    """край вершины у DISCIPLINE: чуть выше последнего зацепа правой руки"""
    j = int(math.floor(C_TOP)) + 1
    return hold('DISCIPLINE', 'hA', j)[1] + 0.04
