# Цикл бега: 8 фаз (контакт → амортизация → опора → толчок → полёт → вынос → приземление → смена ноги).
# Стопа в опоре движется назад ровно со скоростью земли → нет скольжения. Скорость земли = S·c/β.
import math
from characters import L_THIGH, L_SHIN, ANKLE_H
from scene_setup import FPS, FRAMES

LL = L_THIGH + L_SHIN


def sm(u): u = min(1, max(0, u)); return u * u * (3 - 2 * u)
def lerp(a, b, t): return a + (b - a) * t
def ramp(t, a, b): return sm((t - a) / (b - a)) if b != a else float(t >= a)


def foot(p, S, beta, lift):
    """положение лодыжки относительно проекции таза на землю: (x, y над землёй), угол стопы"""
    if p < beta:                       # опора: стопа стоит, едет назад вместе с землёй
        u = p / beta
        x = S / 2 - S * u; y = 0.0
        ang = -0.55 * sm((u - 0.7) / 0.3)            # толчок: носок вниз в конце опоры
    else:                               # мах: пятка к ягодице, вынос, приземление
        u = (p - beta) / (1 - beta)
        x = -S / 2 + S * sm(u)
        y = lift * math.sin(math.pi * u) ** 0.9 + 0.12 * lift * math.sin(2 * math.pi * u)
        ang = lerp(-0.55, 0.12, sm(u * 1.4)) * (1 - sm((u - 0.85) / 0.15)) + 0.0
    return x, y + ANKLE_H, ang


def ik(dx, dy):
    """2-звенная ИК, колено вперёд. dx, dy — от тазобедренного сустава к лодыжке. Возвращает (бедро, голень_локально, голень_мир)"""
    d = min(math.hypot(dx, dy), LL * 0.995)
    a = math.atan2(dx, -dy)
    cosA = (L_THIGH ** 2 + d * d - L_SHIN ** 2) / (2 * L_THIGH * d)
    al = math.acos(max(-1, min(1, cosA)))
    r1 = a + al
    kx, ky = L_THIGH * math.sin(r1), -L_THIGH * math.cos(r1)
    r2 = math.atan2(dx - kx, -(dy - ky))
    return r1, r2 - r1, r2


def run_pose(phi, P, t):
    """P — параметры бегуна (с учётом перехода на шаг). Возвращает словарь углов и высоту таза."""
    S, beta, lift, bounce, lean, arm, elbow = P['S'], P['beta'], P['lift'], P['bounce'], P['lean'], P['arm'], P['elbow']
    pA = phi % 1.0; pB = (phi + 0.5) % 1.0
    hip = P['hip'] + bounce * (-math.cos(4 * math.pi * (phi - beta / 2)))
    out = {'hip': hip, 'pelvis_rot': 0.0}
    for side, p in (('A', pA), ('B', pB)):
        fx, fy, fang = foot(p, S, beta, lift)
        r1, r2l, r2 = ik(fx, fy - hip)
        out['thigh' + side], out['shin' + side], out['foot' + side] = r1, r2l, -r2 + fang
        out['fx' + side] = fx
    xa = out['fxA'] / (S / 2)
    out['torso'] = -lean + 0.03 * math.sin(4 * math.pi * phi)
    out['uarmA'] = 0.15 - arm * xa; out['uarmB'] = 0.15 + arm * xa
    out['farmA'] = elbow + 0.25 * max(0, xa); out['farmB'] = elbow + 0.25 * max(0, -xa)
    out['head'] = lean * 0.6 - 0.04 * math.sin(4 * math.pi * phi)
    return out


POSES = {
    'ready': dict(hip=0.8, pelvis_rot=0.0, torso=-0.45, head=0.35, thighA=0.55, shinA=-0.85, footA=0.3, thighB=-0.25, shinB=-0.3, footB=0.5, uarmA=-0.5, farmA=1.2, uarmB=0.55, farmB=1.4),
    'stand': dict(hip=0.93, pelvis_rot=0.0, torso=-0.05, head=-0.15, thighA=0.05, shinA=-0.08, footA=0.03, thighB=-0.04, shinB=-0.04, footB=0.08, uarmA=0.08, farmA=0.25, uarmB=-0.05, farmB=0.2),
    'sit': dict(hip=0.2, pelvis_rot=0.0, torso=-0.55, head=-0.45, thighA=1.25, shinA=-1.55, footA=0.3, thighB=1.05, shinB=-1.2, footB=0.2, uarmA=0.95, farmA=0.55, uarmB=0.75, farmB=0.7),
    'fallen': dict(hip=0.17, pelvis_rot=-1.47, torso=0.0, head=0.35, thighA=0.12, shinA=-0.05, footA=0.6, thighB=-0.1, shinB=-0.2, footB=0.7, uarmA=2.7, farmA=0.25, uarmB=2.4, farmB=0.35),
    'wave': dict(uarmA=2.7, farmA=0.5),
}


def blend(base, pose, w):
    out = dict(base)
    for k, v in pose.items(): out[k] = lerp(base.get(k, 0.0), v, w)
    return out


def simulate(cfg):
    """cfg: cadence(t), walk(t) 0..1, poses [(name, w(t))], extra(t, pose)->pose. Возвращает список поз по кадрам и путь земли."""
    phi, g = 0.0, 0.0; frames, ground, contacts = [], [], []
    for f in range(FRAMES):
        t = f / FPS
        c = cfg['cadence'](t); wk = cfg.get('walk', lambda t: 0)(t)
        P = dict(S=lerp(cfg['S'], cfg['S'] * 0.62, wk), beta=lerp(0.38, 0.6, wk), lift=lerp(cfg['lift'], 0.06, wk), bounce=lerp(cfg['bounce'], 0.012, wk),
                 lean=lerp(cfg['lean'], 0.05, wk), arm=lerp(cfg['arm'], 0.3, wk), elbow=lerp(cfg['elbow'], 0.5, wk), hip=lerp(0.86, 0.9, wk))
        dphi = c / FPS
        prevA, prevB = phi % 1.0, (phi + 0.5) % 1.0
        phi += dphi; g += P['S'] * dphi / P['beta']
        if c > 0.2:
            if phi % 1.0 < prevA: contacts.append((t, 'A'))
            if (phi + 0.5) % 1.0 < prevB: contacts.append((t, 'B'))
        pose = run_pose(phi, P, t)
        for name, wf in cfg.get('poses', []):
            w = wf(t)
            if w > 0: pose = blend(pose, POSES[name], w)
        if 'extra' in cfg: pose = cfg['extra'](t, pose)
        frames.append(pose); ground.append(g)
    return frames, ground, contacts


def apply(R, frames, bake):
    """записывает позы в ключи объектов рига"""
    pel = R['pelvis']
    bake(pel, 'location', 1, [p['hip'] for p in frames])
    bake(pel, 'rotation_euler', 2, [p['pelvis_rot'] for p in frames])
    for k in ('torso', 'thighA', 'shinA', 'footA', 'thighB', 'shinB', 'footB', 'uarmA', 'farmA', 'uarmB', 'farmB', 'head'):
        bake(R[k], 'rotation_euler', 2, [p[k] for p in frames])
