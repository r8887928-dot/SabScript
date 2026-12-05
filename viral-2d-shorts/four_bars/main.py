# «Железо ржавеет» — сборка проекта Blender: сцена → персонажи → анимация → окружение → камера → текст → рендер.
# blender -b -noaudio -P main.py -- [--frames A-B|list] [--pct 50] [--samples 8] [--out frames] [--save]
import sys, os, json, math, random
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import bpy
import scene_setup as S
from scene_setup import FPS, FRAMES, emis, key_alpha, poly, empty, bake, circle_pts, rrect
import characters as C
import pullup_animation as PA
from pullup_animation import (sm, lerp, ramp, bump, solve, blend, base_pose, stand_pose, hang_pose, jump_pose, drop_curve, drop_time,
                              integrate, rep_h, shoulder_y, mix2, BAR_H, GRIP, PEL_HANG, PEL_TOP, PEL_STAND, G)
from characters import HIP, HEAD_Y, ANKLE_H
import environment as ENV
import lighting, camera, typography as TY, rendering

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
def arg(name, default=None): return argv[argv.index(name) + 1] if name in argv else default
sc = S.setup(int(arg('--pct', 100)), int(arg('--samples', 8)))

LANES = [('MOTIVATION', 4.2), ('EGO', 1.4), ('DISCIPLINE', -1.4), ('OBSESSION', -4.2)]
T_HIDE = 21.4                     # выбывшие исчезают под затемнением
T_EXP0, T_EXP1 = 20.8, 22.3       # полоса DISCIPLINE выезжает
T_RET0, T_RET1 = 25.9, 26.7       # и возвращается: прошёл год
T_SLIP = 17.25
EV = []                           # журнал звуковых событий


def day(t):
    if t < 2: return 1
    if t < T_EXP0: return 1 + 59 * ((t - 2) / (T_EXP0 - 2)) ** 1.5
    return 60 + 305 * sm((t - T_EXP0) / (T_RET1 - T_EXP0))


def claps(t, times):
    c = 0.0
    for tc in times: c = max(c, 1 - abs(t - tc) / 0.14)
    return sm(c)


def legs_together(p, spread=0.06):
    hy = p['py'] + HIP[1]; return {'A': (p['px'] + spread, hy - 0.91), 'B': (p['px'] - spread, hy - 0.91)}


def rest_hands(p):
    sy = shoulder_y(p['py']); return {'A': (p['px'] + 0.25, sy - 0.555), 'B': (p['px'] - 0.25, sy - 0.555)}


def drop_pose(t, t_rel, py0, face):
    """соскок с перекладины: кисти отпускают, свободное падение, приземление на обе ноги"""
    py, kh, landed = drop_curve(t, t_rel, py0)
    p = base_pose(); p['py'] = py
    rh = rest_hands(p)
    for side, sx in (('A', 1), ('B', -1)): p['hands'][side] = mix2((sx * GRIP, BAR_H), rh[side], kh)
    hy = py + HIP[1]
    if landed: p['feet'] = {'A': (0.12, ANKLE_H), 'B': (-0.12, ANKLE_H)}
    else: p['feet'] = {'A': (0.09, max(ANKLE_H, hy - 0.91)), 'B': (-0.09, max(ANKLE_H, hy - 0.91))}
    p.update(face)
    return p


TG = {'MOTIVATION': 1.97, 'EGO': 2.06, 'DISCIPLINE': 2.0, 'OBSESSION': 1.94}
CLAPS = {'MOTIVATION': [0.45, 0.72, 0.99], 'EGO': [0.8], 'DISCIPLINE': [0.55, 0.95], 'OBSESSION': [0.3, 0.5, 0.7, 0.9, 1.1]}
for cn, ts in CLAPS.items():
    for tc in ts: EV.append([tc, 'clap', cn])


def pre(cname, t, **face):
    p = stand_pose(t, look_up=ramp(t, 1.2, 1.55), clap=claps(t, CLAPS[cname]), seed=len(cname))
    p.update(face); return p


# ---------------- MOTIVATION: взрывной старт, дождь, сдался — сидит в телефоне
rate_m = lambda t: 1.2 * (1 - 0.6 * ramp(t, 8.3, 11.0))
phi_m, tops_m, ts_m = integrate(rate_m, TG['MOTIVATION'] + 0.55, stop_req=10.9, a=0.36, hold=0.04)
T_REL_M = ts_m + 0.45; T_LAND_M = T_REL_M + drop_time(PEL_HANG); T_SIT_M = T_LAND_M + 1.0
def mot(f):
    t = f / FPS; tg = TG['MOTIVATION']
    if t < tg: return solve(pre('MOTIVATION', t, smile=0.9))
    if t < tg + 0.57:
        p = jump_pose(t, tg, legs_together); p['smile'] = 0.9; return solve(p)
    if t < T_REL_M:
        e = 1 - ramp(t, 7.5, 10.2); u = phi_m[f] % 1; h = rep_h(u, 0.36, 0.04)
        p = hang_pose(h, 1.03 - 0.3 * ramp(t, 9.0, 11.0), px=0.015 * math.sin(t * 2.4))
        hy = p['py'] + HIP[1]; spr = 0.06 + 0.21 * e * h * h; up = 0.12 * e * h * h
        p['feet'] = {'A': (p['px'] + spr, hy - 0.91 + up), 'B': (p['px'] - spr, hy - 0.91 + up)}
        p['smile'] = 0.9 * e; p['mouth'] = 0.3 * e * h + 0.35 * (1 - e) * h
        p['brow'] = 0.6 * h * (1 - e) - 0.55 * ramp(t, ts_m, ts_m + 0.3)
        lu = bump(t, 8.7, 8.95, 9.6, 9.9)
        p['look'] = (0.0, lerp(0.6 * (1 - h), 1.0, lu) - 1.4 * ramp(t, ts_m, ts_m + 0.3))
        return solve(p)
    face = dict(brow=-0.55, look=(0, -0.7), smile=0.0)
    c0 = solve(drop_pose(t, T_REL_M, PEL_HANG, face))
    w = ramp(t, T_SIT_M, T_SIT_M + 0.8)
    if w <= 0: return c0
    s = base_pose(); s['py'] = 0.24 + 0.006 * math.sin(t * 2.2)
    sy = shoulder_y(s['py'])
    s['feet'] = {'A': (0.1, 0.06), 'B': (-0.1, 0.06)}
    s['hands'] = {'A': (0.075, sy - 0.27), 'B': (-0.075, sy - 0.27)}
    s['look'] = (0.0, -1.0); s['brow'] = -0.55; s['hr'] = 0.03 * math.sin(t * 0.9)
    s['look'] = (0.15 * math.sin(t * 1.3), -1.0)
    return blend(c0, solve(s), w)


# ---------------- EGO: медленно и напоказ, машет в камеру одной рукой; зрители уходят — бросает
rate_e = lambda t: 0.6
phi_e, tops_e, ts_e = integrate(rate_e, TG['EGO'] + 0.55, stop_req=14.3, pause=(5.0, 7.8), a=0.45, hold=0.25)
T_PAUSE = next(f / FPS for f in range(1, FRAMES) if f / FPS >= 5.0 and phi_e[f] == phi_e[f - 1])
T_REL_E = ts_e + 0.5; T_LAND_E = T_REL_E + drop_time(PEL_HANG); T_CROWN = T_LAND_E + 1.6
def ego(f):
    t = f / FPS; tg = TG['EGO']
    if t < tg:
        p = pre('EGO', t, smile=0.5); p['look'] = (-0.8 * bump(t, 0.2, 0.4, 1.0, 1.25), p['look'][1]); return solve(p)
    if t < tg + 0.57:
        p = jump_pose(t, tg, lambda q: {'A': (q['px'] - 0.03, q['py'] + HIP[1] - 0.9), 'B': (q['px'] + 0.05, q['py'] + HIP[1] - 0.9)})
        p['smile'] = 0.5; return solve(p)
    if t < T_REL_E:
        u = phi_e[f] % 1; h = rep_h(u, 0.45, 0.25)
        w = bump(t, T_PAUSE + 0.05, T_PAUSE + 0.4, 7.35, 7.75)
        p = hang_pose(h * (1 - 0.22 * w), 0.93, px=0.17 * w, pr=0.15 * w)
        wave = (-0.62 + 0.09 * math.sin(t * 9), BAR_H + 0.25 + 0.05 * math.sin(t * 18))
        p['hands']['B'] = mix2((-GRIP, BAR_H), wave, w)
        hy = p['py'] + HIP[1]
        p['feet'] = {'A': (p['px'] - 0.03, hy - 0.9), 'B': (p['px'] + 0.05, hy - 0.9)}
        top = sm((h - 0.7) / 0.3)
        lookx = -0.9 * max(top, w) * (1 - ramp(t, 12.4, 12.8)) + 0.9 * bump(t, 12.6, 12.9, 13.6, 13.9) - 0.9 * bump(t, 13.7, 14.0, 14.6, 14.9)
        p['look'] = (lookx, 0.5 * (1 - h)); p['smile'] = (0.5 + 0.4 * w) * (1 - ramp(t, 12.5, 13.2)); p['mouth'] = 0.3 * w
        p['brow'] = 0.2 * h - 0.4 * ramp(t, 12.8, 13.4)
        return solve(p)
    tl = T_LAND_E
    face = dict(brow=-0.35, look=(0.0, 0.0), smile=0.0)
    p = drop_pose(t, T_REL_E, PEL_HANG, face)
    w = ramp(t, tl + 0.2, tl + 0.6)
    if w > 0:
        hip = {'A': (0.27, p['py'] - 0.01), 'B': (-0.27, p['py'] - 0.01)}
        for s in 'AB': p['hands'][s] = mix2(p['hands'][s], hip[s], w)
        k = max(0, t - tl - 0.4)
        p['look'] = (0.9 * math.sin(k * 2.1) * w, 0.0); p['hr'] = 0.09 * math.sin(k * 2.1) * w
        p['py'] += 0.01 * math.sin(t * 2.4) * w
        if t > T_CROWN: p['look'] = (0.0, -0.9 * ramp(t, T_CROWN + 0.2, T_CROWN + 0.5)); p['hr'] = 0.0
    return solve(p)


# ---------------- DISCIPLINE: ровный темп весь ролик
rate_d = lambda t: 1 / 1.3
phi_d, tops_d, _ = integrate(rate_d, TG['DISCIPLINE'] + 0.55)
def dis(f):
    t = f / FPS; tg = TG['DISCIPLINE']
    if t < tg: return solve(pre('DISCIPLINE', t))
    if t < tg + 0.57: return solve(jump_pose(t, tg, legs_together))
    h = rep_h(phi_d[f] % 1, 0.42, 0.1)
    p = hang_pose(h, 1.0, px=0.008 * math.sin(t * 2.0))
    p['feet'] = legs_together(p, 0.055); p['brow'] = 0.35 * h; p['look'] = (0.0, 0.5 * (1 - h)); p['smile'] = 0.35 * ramp(t, 26.7, 27.2)
    return solve(p)


# ---------------- OBSESSION: на износ, срывается
rate_o = lambda t: 1.45 + 0.5 * ramp(t, 6, 15.5)
phi_o, tops_o, _ = integrate(rate_o, TG['OBSESSION'] + 0.55, a=0.4, hold=0.0)
tops_o = [x for x in tops_o if x < T_SLIP]
def obs_hang(f):
    t = f / FPS; h = rep_h(phi_o[f] % 1, 0.4, 0.0)
    wob = 0.03 + 0.13 * ramp(t, 13.5, 16.8); om = 2 * math.pi * 1.6
    p = hang_pose(h, 1.0, px=0.25 * wob * math.sin(om * t + 0.5), pr=wob * math.sin(om * t))
    hy = p['py'] + HIP[1]; w2 = 2 * math.pi * 2.3
    p['feet'] = {'A': (p['px'] + 0.07 + 0.12 * math.sin(w2 * t), hy - 0.88 + 0.04 * math.sin(w2 * t + 1)),
                 'B': (p['px'] - 0.07 + 0.12 * math.sin(w2 * t + math.pi), hy - 0.88 + 0.04 * math.sin(w2 * t + 1 + math.pi))}
    p['mouth'] = 0.35 + 0.45 * h; p['brow'] = 1.0; p['look'] = (0.0, 0.4 * (1 - h)); p['eyes'] = 1 + 0.2 * ramp(t, 14, 16)
    p['hr'] = 0.12 * ramp(t, 14.5, 16.8) * math.sin(t * 17)
    return p
PY_SLIP = obs_hang(int(T_SLIP * FPS))['py']
TF_O = math.sqrt(2 * (PY_SLIP - 0.9) / G); T_LAND_O = T_SLIP + TF_O
def obs(f):
    t = f / FPS; tg = TG['OBSESSION']
    if t < tg:
        p = pre('OBSESSION', t, brow=1.0); p['py'] += 0.03 * abs(math.sin(t * 8)); return solve(p)
    if t < tg + 0.57:
        p = jump_pose(t, tg, legs_together); p['brow'] = 1.0; return solve(p)
    if t < T_SLIP: return solve(obs_hang(f))
    u = t - T_SLIP
    def falling(py):
        p = base_pose(); p['py'] = py; p['arm_fk'] = {'A': (2.55, 0.5), 'B': (-2.55, -0.5)}
        p['feet'] = {'A': (0.13, max(ANKLE_H, py + HIP[1] - 0.92)), 'B': (-0.13, max(ANKLE_H, py + HIP[1] - 0.92))}
        p['mouth'] = 0.9; p['brow'] = 0.6; p['look'] = (0, 1.0); p['eyes'] = 1.25
        return p
    if u < TF_O:
        c_now = solve(falling(PY_SLIP - 0.5 * G * u * u))
        return blend(solve(obs_hang(int(T_SLIP * FPS))), c_now, min(1, u / 0.08))
    k = min(1, (t - T_LAND_O) / 0.45); ke = k ** 1.6
    c0 = solve(falling(0.9))
    ly = base_pose(); ly['px'] = 0.35 * ke; ly['py'] = 0.9 - 0.69 * ke; ly['pr'] = (math.pi / 2) * ke
    ly['arm_fk'] = {'A': (2.7, 0.5), 'B': (0.25, 0.2)}; ly['leg_fk'] = {'A': (0.14, -0.12), 'B': (-0.06, 0.18)}
    ly['eyes'] = 0.12; ly['mouth'] = 0.25; ly['brow'] = 0.0
    c1 = solve(ly)
    k2 = max(0, t - T_LAND_O - 0.45); c1['pelvis.y'] += 0.05 * math.exp(-7 * k2) * abs(math.sin(k2 * 11)) if k > 0.999 else 0
    c1['pelvis.x'] = 0.35 * ke; c1['pelvis.y'] = (0.9 - 0.69 * ke) + (0.05 * math.exp(-7 * k2) * abs(math.sin(k2 * 11)) if k > 0.999 else 0); c1['pelvis.r'] = (math.pi / 2) * ke
    cb = blend(c0, c1, sm(k * 1.3))
    cb['pelvis.x'], cb['pelvis.y'], cb['pelvis.r'] = c1['pelvis.x'], c1['pelvis.y'], c1['pelvis.r']
    return cb


SIM = {'MOTIVATION': mot, 'EGO': ego, 'DISCIPLINE': dis, 'OBSESSION': obs}
QUIT = {'MOTIVATION': T_LAND_M, 'EGO': T_LAND_E, 'OBSESSION': T_LAND_O}

# ---------------- фон экрана, полосы, персонажи
poly('bg', [(-8, 11), (8, 11), (8, -11), (-8, -11)], emis('c_#0b0910', '#0b0910'), -2.0)
lanes, riders, chans = {}, {}, {}
for i, (cname, yc) in enumerate(LANES):
    L = ENV.build_lane(i, cname, yc, seed=21 + i * 5); ENV.parallax(L, i)
    R = C.build(cname, L['anchor'])
    ch = [SIM[cname](f) for f in range(FRAMES)]
    if cname != 'DISCIPLINE':
        for f in range(FRAMES):
            if f / FPS >= T_HIDE: ch[f]['pelvis.s'] = 0.0
    PA.bake_channels(R, ch, bake)
    TY.lane_label(i, cname, C.PALETTES[cname]['shirt'], L['root'])
    lanes[cname], riders[cname], chans[cname] = L, R, ch
for cn, tops in (('MOTIVATION', [x for x in tops_m if x < ts_m]), ('EGO', [x for x in tops_e if x < ts_e]), ('DISCIPLINE', tops_d), ('OBSESSION', tops_o)):
    for x in tops: EV.append([x, 'rep', cn])
for cn in TG: EV.append([TG[cn] + 0.3, 'grab', cn])

# хвост повязки OBSESSION треплется
bake(riders['OBSESSION']['tail'], 'rotation_euler', 2, [0.25 * math.sin(f / FPS * 14) + 0.1 * math.sin(f / FPS * 31) for f in range(FRAMES)])

# ---------------- облачка магнезии при хлопках
chalk = emis('chalk', '#ffffff', alpha=True); chalk.node_tree.nodes[chalk['mix']].inputs[0].default_value = 0.75
for cname, ts in CLAPS.items():
    an = lanes[cname]['anchor']
    for j, tc in enumerate(ts):
        rnd = random.Random(j * 13 + len(cname))
        for k in range(5):
            ang = rnd.uniform(0.3, 2.84) * (1 if k % 2 else -1) + (0 if k % 2 else 0); r0 = rnd.uniform(0.035, 0.055)
            ob = poly(f'chalk_{cname}_{j}_{k}', circle_pts(r0, 16), chalk, 0.4, an, (0, shoulder_y(PEL_STAND) - 0.2))
            xs, ys, ss = [], [], []
            for f in range(FRAMES):
                u = f / FPS - tc
                xs.append(math.cos(ang) * 0.32 * sm(u / 0.45)); ys.append(shoulder_y(PEL_STAND) - 0.2 + abs(math.sin(ang)) * 0.1 * sm(u / 0.45) + 0.3 * max(0, u))
                ss.append(0 if u < 0 else sm(u / 0.1) * (1 - sm((u - 0.2) / 0.35)) * (1 + 0.6 * min(1, u / 0.5)))
            bake(ob, 'location', 0, xs); bake(ob, 'location', 1, ys); bake(ob, 'scale', 0, ss); bake(ob, 'scale', 1, ss)

# ---------------- MOTIVATION: туча, дождь, телефон
mot_l = lanes['MOTIVATION']; man = mot_l['anchor']
rcm = emis('raincloud', '#3d4152', alpha=True)
rc = empty('raincloud', mot_l['root'], (ENV.BAR_X + 0.05, ENV.GROUND + 2.42, 0.1))
for (ox, oy, r) in [(-0.5, 0, 0.24), (-0.15, 0.08, 0.3), (0.25, 0.03, 0.27), (0.58, -0.03, 0.2), (0.05, -0.08, 0.24)]:
    poly(f'rcl{ox}', circle_pts(r, 28, ox, oy), rcm, 0.0, rc)
key_alpha(rcm, [(0, 0), (8.5, 0), (9.2, 1), (21.6, 1), (21.8, 0), (30, 0)])
bake(rc, 'location', 0, [ENV.BAR_X + 0.05 + 0.6 * (1 - ramp(f / FPS, 8.4, 9.4)) for f in range(FRAMES)])
rainm = emis('rain', '#9fc6ff', alpha=True); key_alpha(rainm, [(0, 0), (9.1, 0), (9.6, 0.75), (21.6, 0.75), (21.8, 0), (30, 0)])
for k in range(30):
    d = poly(f'drop{k}', [(-0.01, 0), (0.01, 0), (-0.025, -0.15), (-0.045, -0.15)], rainm, 0.5, man, (-1.15 + k * 0.08, 2.2))
    bake(d, 'location', 1, [2.25 - ((f / FPS * 3.4 + k * 0.41) % 2.3) for f in range(FRAMES)])
EV += [[8.8, 'thunder', 'MOTIVATION'], [T_REL_M, 'release', 'MOTIVATION'], [T_LAND_M, 'land', 'MOTIVATION']]
phone = empty('mphone', man, (0, 0.48, 0.135))
poly('mphone_ink', rrect(0.16, 0.25, 0.035), emis('c_' + C.INK, C.INK), -0.001, phone)
poly('mphone_back', rrect(0.13, 0.22, 0.025), emis('phoneback', '#2a2d36'), 0.0, phone)
poly('mphone_cam', circle_pts(0.016, 10, -0.035, 0.07), emis('c_#0b0b0f', '#0b0b0f'), 0.001, phone)
scr = empty('mphone_scr', phone, (0, 0, 0.002))
poly('mphone_screen', rrect(0.12, 0.21, 0.02), emis('c_#b9c4d2', '#b9c4d2'), 0.0, scr)
for k, (a, b) in enumerate([((-0.01, 0.02), (0.05, 0.09)), ((-0.01, 0.02), (-0.05, -0.08)), ((-0.01, 0.02), (0.05, -0.04)), ((0.02, 0.05), (-0.05, 0.06))]):
    dx, dy = b[0] - a[0], b[1] - a[1]; n = math.hypot(dx, dy); nx, ny = -dy / n * 0.004, dx / n * 0.004
    poly(f'crack{k}', [(a[0] + nx, a[1] + ny), (b[0] + nx, b[1] + ny), (b[0] - nx, b[1] - ny), (a[0] - nx, a[1] - ny)], emis('c_#3a3f4a', '#3a3f4a'), 0.001, scr)
px_, py_, pr_, ps_, ss_ = [], [], [], [], []
for f in range(FRAMES):
    t = f / FPS; c = chans['MOTIVATION'][f]
    if t < 22.0:
        px_.append(c['pelvis.x']); py_.append(c['pelvis.y'] + C.SHOULDER[1] - 0.27); pr_.append(0.0); ps_.append(ramp(t, T_SIT_M + 0.35, T_SIT_M + 0.6) * (1 if t < T_HIDE else 0)); ss_.append(0)
    else:   # через год: телефон с разбитым экраном прислонён к стойке
        px_.append(-ENV.POST_DX + 0.16); py_.append(0.13); pr_.append(0.22); ps_.append(1); ss_.append(1)
bake(phone, 'location', 0, px_); bake(phone, 'location', 1, py_); bake(phone, 'rotation_euler', 2, pr_)
bake(phone, 'scale', 0, ps_); bake(phone, 'scale', 1, ps_); bake(scr, 'scale', 0, ss_); bake(scr, 'scale', 1, ss_)

# ---------------- EGO: штатив с кольцевой лампой, зрители за забором, падение короны
ego_l = lanes['EGO']; ean = ego_l['anchor']
trip = empty('tripod', ean, (-1.42, 0.0, -0.05))
tm = emis('tripod', '#22252e')
for (bx, tx) in ((-0.22, -0.02), (0.22, 0.02), (0.03, 0.0)):
    poly(f'tleg{bx}', [(bx - 0.012, 0), (bx + 0.012, 0), (tx + 0.012, 0.8), (tx - 0.012, 0.8)], tm, 0.0, trip)
poly('tpole', [(-0.018, 0.78), (0.018, 0.78), (0.018, 1.22), (-0.018, 1.22)], tm, 0.001, trip)
ring_m = emis('ringlight', '#fff8e0'); glow_m = emis('ringglow', '#fff4c8', alpha=True)
poly('ringglow', circle_pts(0.42, 36, 0, 1.4), glow_m, 0.0005, trip)
for k in range(24):
    a0, a1 = 2 * math.pi * k / 24, 2 * math.pi * (k + 1.05) / 24
    poly(f'ring{k}', [(0.2 * math.cos(a0), 1.4 + 0.2 * math.sin(a0)), (0.2 * math.cos(a1), 1.4 + 0.2 * math.sin(a1)),
                      (0.15 * math.cos(a1), 1.4 + 0.15 * math.sin(a1)), (0.15 * math.cos(a0), 1.4 + 0.15 * math.sin(a0))], ring_m, 0.002, trip)
poly('tphone', rrect(0.11, 0.19, 0.02, 0, 1.4), emis('phoneback', '#2a2d36'), 0.003, trip)
rec = poly('trec', circle_pts(0.022, 12, 0.0, 1.46), emis('c_#ff2d2d', '#ff2d2d'), 0.004, trip)
T_OFF = 14.0
recv = [1 if (f / FPS < T_OFF and int(f / FPS * 2) % 2 == 0) else 0 for f in range(FRAMES)]
bake(rec, 'scale', 0, recv); bake(rec, 'scale', 1, recv)
def ring_on(t):
    fl = 1.0
    if 13.6 < t < T_OFF: fl = 0.35 if int(t * 22) % 3 == 0 else 1.0
    return (fl if t < T_OFF else 0.0)
lighting.bake_color(ring_m, lambda t: lighting.mixv(lighting.h2s('#3a3d47'), lighting.h2s('#fff8e0'), ring_on(t)))
lighting.bake_alpha(glow_m, lambda t: 0.3 * ring_on(t))
trot = [0 if f / FPS < 22.5 else 1.53 for f in range(FRAMES)]; bake(trip, 'rotation_euler', 2, trot)   # через год штатив лежит в траве
bake(trip, 'location', 1, [0.0 if f / FPS < 22.5 else 0.02 for f in range(FRAMES)])
EV += [[T_OFF, 'power_off', 'EGO']]
# зрители
near = ego_l['groups']['near']; fans = []
FAN_X = [-4.4, -3.75, -3.1, -2.45, -1.95, -0.55, 2.55, 3.15, 3.7, 4.3]
for k, fx in enumerate(FAN_X):
    rnd = random.Random(100 + k); g = empty(f'fan{k}', near, (fx, -0.95, -0.002)); s = rnd.uniform(0.85, 1.05)
    col = ['fanbody1', 'fanbody2', 'fanbody3', 'fanbody4'][k % 4]
    poly(f'fanb{k}', rrect(0.26 * s, 0.42 * s, 0.1 * s, 0, 0.21 * s), emis(col, '#ef476f'), 0.0, g)
    poly(f'fanh{k}', circle_pts(0.1 * s, 18, 0, 0.5 * s), emis('fanskin', '#e8b48c'), 0.001, g)
    poly(f'fanhr{k}', [(math.cos(a) * 0.105 * s, 0.5 * s + math.sin(a) * 0.105 * s) for a in [math.pi * i / 12 for i in range(13)]], emis('c_#2a1d18', '#2a1d18'), 0.002, g)
    arm = poly(f'fana{k}', rrect(0.06 * s, 0.26 * s, 0.03 * s, 0, 0.13 * s), emis(col, '#ef476f'), -0.001, g, (0.12 * s * (1 if k % 2 else -1), 0.32 * s))
    fans.append((g, arm, fx, k))
for g, arm, fx, k in fans:
    leave = 12.25 + (k % 5) * 0.22 + (k // 5) * 0.1; dirx = -1 if fx < 0.8 else 1
    xs, ys, ar = [], [], []
    for f in range(FRAMES):
        t = f / FPS
        cheer = (bump(t, T_PAUSE, T_PAUSE + 0.3, 7.5, 7.9) + 0.4 * bump(t, 2.3, 2.6, 4.6, 5.0)) * abs(math.sin(t * 8 + k * 1.3))
        wl = max(0, t - leave); walk = 3.2 * wl * ramp(t, leave, leave + 0.3)
        xs.append(fx + dirx * walk); ys.append(-0.95 + 0.09 * cheer + (0.025 * abs(math.sin(wl * 9)) if wl > 0 else 0))
        ar.append(2.6 * cheer * (1 if k % 2 else -1))
    bake(g, 'location', 0, xs); bake(g, 'location', 1, ys); bake(arm, 'rotation_euler', 2, ar)
EV += [[T_PAUSE + 0.05, 'cheer', 'EGO'], [T_PAUSE + 0.3, 'shutter', 'EGO'], [T_PAUSE + 1.1, 'shutter', 'EGO'], [T_PAUSE + 1.8, 'shutter', 'EGO'],
       [12.3, 'crowd_leave', 'EGO'], [T_REL_E, 'release', 'EGO'], [T_LAND_E, 'land', 'EGO'], [T_CROWN, 'crown_drop', 'EGO']]
# корона падает в траву, а через год ржавеет
ego = riders['EGO']; crown = ego['crown']
sc.frame_set(int(T_CROWN * FPS)); bpy.context.view_layer.update()
mw = ean.matrix_world.inverted() @ crown.matrix_world
cx0, cy0 = mw.translation.x, mw.translation.y; rot0 = mw.to_euler().z
crm = emis('crownrust', '#FFD23A')
crown2 = poly('crown_fall', C.CROWN, crm, 0.16, ean, (cx0, cy0))
poly('crown_fall_ink', [(x * 1.15, y * 1.12 - 0.02) for x, y in C.CROWN], emis('c_' + C.INK, C.INK), -0.004, crown2)
xs, ys, rs, vis = [], [], [], []
yfloor = 0.03
for f in range(FRAMES):
    t = f / FPS; u = t - T_CROWN
    if u < 0: xs.append(cx0); ys.append(cy0); rs.append(rot0); vis.append(0); continue
    h0 = cy0 - yfloor; tf = math.sqrt(2 * h0 / G)
    if u < tf: y = cy0 - 0.5 * G * u * u
    else:
        uu = u - tf; v1 = G * tf * 0.35; t1 = 2 * v1 / G
        if uu < t1: y = yfloor + v1 * uu - 0.5 * G * uu * uu
        else:
            uu -= t1; v2 = v1 * 0.3; t2 = 2 * v2 / G; y = yfloor + (v2 * uu - 0.5 * G * uu * uu if uu < t2 else 0)
    xs.append(cx0 - 0.55 * min(1, u / 0.9)); ys.append(y); rs.append(rot0 + 1.5 * sm(u / 0.7)); vis.append(1)
bake(crown2, 'location', 0, xs); bake(crown2, 'location', 1, ys); bake(crown2, 'rotation_euler', 2, rs)
bake(crown2, 'scale', 0, vis); bake(crown2, 'scale', 1, vis)
bake(crown, 'scale', 0, [1 - v for v in vis]); bake(crown, 'scale', 1, [1 - v for v in vis])
lighting.bake_color(crm, lambda t: [x * k for x, k in zip(lighting.mixv(lighting.h2s('#FFD23A'), lighting.h2s('#8a5a35'), ramp(t, 23, 25)), lighting.tint(t))])

# ---------------- OBSESSION: пот, повязка на перекладине через год
obs_l = lanes['OBSESSION']; oan = obs_l['anchor']
sweat = emis('sweat', '#8fd3ff')
for k in range(8):
    rnd = random.Random(300 + k); d = poly(f'sweat{k}', [(0, 0.03), (0.018, -0.005), (0, -0.02), (-0.018, -0.005)], sweat, 0.4, oan)
    vx = (1 if k % 2 else -1) * rnd.uniform(0.7, 1.2); vy = rnd.uniform(0.6, 1.1); off = k * 0.07
    xs, ys, ss = [], [], []
    for f in range(FRAMES):
        t = f / FPS; u = (t - off) % 0.55; t0 = t - u
        on = 14.4 <= t0 < T_SLIP and u < 0.5
        f0 = min(FRAMES - 1, max(0, int(t0 * FPS))); c = chans['OBSESSION'][f0]
        hx, hy = c['pelvis.x'], c['pelvis.y'] + HEAD_Y
        xs.append(hx + vx * u * 0.6 + (1 if vx > 0 else -1) * 0.15); ys.append(hy + 0.05 + vy * u - 0.5 * G * 0.6 * u * u); ss.append(1 if on else 0)
    bake(d, 'location', 0, xs); bake(d, 'location', 1, ys); bake(d, 'scale', 0, ss); bake(d, 'scale', 1, ss)
EV += [[T_SLIP, 'slip', 'OBSESSION'], [T_LAND_O, 'body_fall', 'OBSESSION'], [T_LAND_O + 0.45, 'body_fall2', 'OBSESSION']]
band = empty('oband', oan, (-0.42, BAR_H, 0.1))
bm_ = emis('c_#B3121B', '#B3121B')
poly('oband_knot', rrect(0.11, 0.1, 0.03), bm_, 0.002, band)
poly('oband_t1', [(-0.03, -0.02), (0.0, -0.03), (-0.04, -0.42), (-0.08, -0.4)], bm_, 0.001, band)
poly('oband_t2', [(0.0, -0.02), (0.03, -0.02), (0.07, -0.36), (0.03, -0.37)], bm_, 0.001, band)
bv = [0 if f / FPS < 23 else 1 for f in range(FRAMES)]; bake(band, 'scale', 0, bv); bake(band, 'scale', 1, bv)
bake(band, 'rotation_euler', 2, [0.06 * math.sin(f / FPS * 2.3) for f in range(FRAMES)])

# ---------------- через год: ржавчина, трава, паутина у трёх турников
for i, (cname, _) in enumerate(LANES):
    L = lanes[cname]
    rust = (lambda t: ramp(t, 23, 25)) if cname != 'DISCIPLINE' else (lambda t: 0.0)
    for mname, steel, rcol in ((f'bar{i}', '#b9c3cf', '#8f4f2c'), (f'barhi{i}', '#eef3f8', '#b86a3a'), (f'post{i}', '#3b4252', '#6a3a22')):
        lighting.bake_color(bpy.data.materials[mname], lambda t, s=steel, r=rcol, ru=rust: [x * k for x, k in zip(lighting.mixv(lighting.h2s(s), lighting.h2s(r), ru(t)), lighting.tint(t))])
    if cname != 'DISCIPLINE':
        for k, wg in enumerate(L['weeds']):
            v = [ramp(f / FPS, 23 + k * 0.1, 24.5 + k * 0.1) for f in range(FRAMES)]; bake(wg, 'scale', 0, v); bake(wg, 'scale', 1, v)
key_alpha(emis('webm', '#e8eef5', alpha=True), [(0, 0), (24.2, 0), (25.2, 0.85), (30, 0.85)])

# ---------------- статусы выбывших, затемнение полос
def tagtext(cname, d):
    return {'MOTIVATION': f'СДАЛСЯ\nДЕНЬ {d}', 'EGO': f'НЕКОМУ\nХВАСТАТЬ\nДЕНЬ {d}', 'OBSESSION': f'ВЫГОРЕЛ\nДЕНЬ {d}'}[cname]
DAYS = {}
for i, (cname, _) in enumerate(LANES):
    dim = emis(f'dim{i}', '#05040a', alpha=True)
    if cname == 'DISCIPLINE': key_alpha(dim, [(0, 0), (30, 0)]); continue
    tq = QUIT[cname] + 0.35; DAYS[cname] = int(round(day(QUIT[cname])))
    tag = TY.text(f'tag_{cname}', tagtext(cname, DAYS[cname]), 0.55 if cname == 'EGO' else 0.6, '#ffd23a' if cname != 'OBSESSION' else '#ff6b6b', lanes[cname]['root'], (-2.75, -0.3), 1.0)
    sv = [sm((f / FPS - tq) / 0.25) * (1 + 0.12 * math.sin(min(1, max(0, (f / FPS - tq) / 0.25)) * math.pi)) * (1 - ramp(f / FPS, 20.5, 21.0)) for f in range(FRAMES)]
    bake(tag, 'scale', 0, sv); bake(tag, 'scale', 1, sv)
    key_alpha(dim, [(0, 0), (tq, 0), (tq + 0.6, 0.45), (20.5, 0.45), (21.2, 1.0), (T_RET0, 1.0), (T_RET1, 0.0), (30, 0.0)])

# ---------------- полоса DISCIPLINE: выезжает на весь экран, таймлапс года, возвращается
dl = lanes['DISCIPLINE']; dis_root = dl['root']; SX = 2.3
sc_v, y_v, z_v, x_v = [], [], [], []
for f in range(FRAMES):
    t = f / FPS; u = sm((t - T_EXP0) / (T_EXP1 - T_EXP0)) * (1 - sm((t - T_RET0) / (T_RET1 - T_RET0)))
    s_ = lerp(1, SX, u); sc_v.append(s_); y_v.append(lerp(-1.4, 0.0, u)); x_v.append(-ENV.BAR_X * s_ * u)
    z_v.append(3.0 if T_EXP0 < t < T_RET1 + 0.05 else 0.0)
bake(dis_root, 'scale', 0, sc_v); bake(dis_root, 'scale', 1, sc_v); bake(dis_root, 'location', 1, y_v); bake(dis_root, 'location', 0, x_v); bake(dis_root, 'location', 2, z_v, interp=0)
lab = bpy.data.objects['label2']; lv = [1 - bump(f / FPS, T_EXP0, T_EXP0 + 0.4, T_RET1 - 0.2, T_RET1 + 0.2) for f in range(FRAMES)]
bake(lab, 'scale', 0, lv); bake(lab, 'scale', 1, lv)
for i in range(4):
    sep = bpy.data.objects[f'sep{i}']; v = [1 - bump(f / FPS, T_EXP0, T_EXP0 + 0.6, T_RET0, T_RET1) if i != 2 else 1 for f in range(FRAMES)]
    bake(sep, 'scale', 1, v)
# осенние листья и снег — только в полосе DISCIPLINE (масштабируются вместе с ней)
LEAF = [(0, 0.05), (0.03, 0.0), (0.0, -0.05), (-0.03, 0.0)]
for k in range(16):
    rnd = random.Random(500 + k); col = rnd.choice(['#e0892e', '#d9541e', '#f2b14a', '#b8452a'])
    lf = poly(f'leaf{k}', LEAF, emis('c_' + col, col), 0.5, dis_root)
    x0 = rnd.uniform(-1.6, 3.6); t0 = rnd.uniform(22.9, 23.6); vy = rnd.uniform(0.9, 1.3); ph = rnd.uniform(0, 6)
    xs, ys, rs, ss = [], [], [], []
    for f in range(FRAMES):
        t = f / FPS; u = t - t0
        xs.append(x0 + 0.25 * math.sin(u * 3 + ph) - 0.2 * u); ys.append(1.45 - vy * u); rs.append(u * 2.5 + ph)
        ss.append(1.0 if 0 <= u and 1.45 - vy * u > ENV.GROUND else 0.0)
    bake(lf, 'location', 0, xs); bake(lf, 'location', 1, ys); bake(lf, 'rotation_euler', 2, rs); bake(lf, 'scale', 0, ss); bake(lf, 'scale', 1, ss)
snowm = emis('snowflake', '#ffffff', alpha=True); key_alpha(snowm, [(0, 0), (23.95, 0), (24.15, 0.95), (25.1, 0.95), (25.35, 0)])
for k in range(46):
    rnd = random.Random(700 + k); x0 = rnd.uniform(-1.8, 4.0); ph = rnd.uniform(0, 3); r = rnd.uniform(0.014, 0.03)
    fl = poly(f'flake{k}', circle_pts(r, 8), snowm, 0.5, dis_root, (x0, 0))
    bake(fl, 'location', 1, [1.42 - ((f / FPS * 0.9 + ph) % 2.75) for f in range(FRAMES)])
    bake(fl, 'location', 0, [x0 + 0.08 * math.sin(f / FPS * 2 + ph) for f in range(FRAMES)])
EV += [[T_EXP0, 'whoosh', ''], [T_EXP1, 'boom', ''], [22.9, 'leaves', ''], [24.0, 'snow', ''], [25.6, 'birds', ''], [T_RET0, 'whoosh', ''], [T_RET1, 'hit', '']]
# блик на блестящей перекладине
glint = empty('glint', dl['anchor'], (0, BAR_H + 0.01, 0.2))
star = [(0, 0.16), (0.03, 0.03), (0.16, 0), (0.03, -0.03), (0, -0.16), (-0.03, -0.03), (-0.16, 0), (-0.03, 0.03)]
poly('glint_star', star, emis('c_#ffffff', '#ffffff'), 0.0, glint)
T_GL = 28.55
gx, gs, gr = [], [], []
for f in range(FRAMES):
    u = (f / FPS - T_GL) / 0.55
    gx.append(lerp(-0.75, 0.75, sm(u))); gs.append(math.sin(math.pi * min(1, max(0, u))) * 1.2); gr.append(u * 1.5)
bake(glint, 'location', 0, gx); bake(glint, 'scale', 0, gs); bake(glint, 'scale', 1, gs); bake(glint, 'rotation_euler', 2, gr)
EV += [[T_GL, 'sparkle', '']]

# ---------------- верх: счётчик дней; крючок; итог
dist_label = TY.text('dist_label', 'ТУРНИК КАЖДЫЙ ДЕНЬ', 0.6, '#9aa3b5', None, (0, 6.82), 2.5, outline=0)
counter = TY.text('counter', 'ДЕНЬ 1', 1.0, '#ffffff', None, (0, 6.08), 2.5)
cv = [(1 + 0.18 * bump(f / FPS, T_RET1, T_RET1 + 0.08, T_RET1 + 0.2, T_RET1 + 0.45)) * (1 - ramp(f / FPS, 27.0, 27.2)) for f in range(FRAMES)]
for o in (dist_label, counter): bake(o, 'scale', 0, cv); bake(o, 'scale', 1, cv)
hook_bg = poly('hook_bg', rrect(8.2, 2.3, 0.4, 0, 0), emis('c_#0b0910', '#0b0910'), 4.0)
hook = TY.text('hook', 'КТО НЕ БРОСИТ\nЗА ГОД?', 0.92, '#ffffff', None, (0, 0.02), 4.1)
hv = [1 - ramp(f / FPS, 1.7, 1.93) for f in range(FRAMES)]
for o in (hook_bg, hook): bake(o, 'scale', 0, hv); bake(o, 'scale', 1, hv)
go = TY.text('go', 'СТАРТ!', 1.6, '#ffd23a', None, (0, 0), 4.2, outline=0.07)
gv = [bump(f / FPS, 1.93, 2.03, 2.55, 2.75) * (1 + 0.15 * (1 - ramp(f / FPS, 1.93, 2.3))) for f in range(FRAMES)]
bake(go, 'scale', 0, gv); bake(go, 'scale', 1, gv)
fin1 = TY.text('fin1', 'ЖЕЛЕЗО РЖАВЕЕТ\nБЕЗ ДЕЛА.', 0.8, '#ffffff', None, (0, 6.35), 4.0)
fin2 = TY.text('fin2', 'ТЫ — ТОЖЕ.', 1.05, '#ffd23a', None, (0, -4.2), 4.0, outline=0.06)
for o, tp in ((fin1, 27.2), (fin2, 28.3)):
    v = [sm((f / FPS - tp) / 0.3) * (1 + 0.1 * math.sin(min(1, max(0, (f / FPS - tp) / 0.3)) * math.pi)) for f in range(FRAMES)]
    bake(o, 'scale', 0, v); bake(o, 'scale', 1, v)
EV += [[1.93, 'start', ''], [27.2, 'hit', ''], [28.3, 'hit2', '']]

# ---------------- свет, камера
lighting.apply(); lighting.sky_bodies(list(lanes.values()))
camera.build(punches=[(2.0, 0.5), (T_LAND_O, 0.35), (T_EXP1, 0.45), (T_RET1, 0.55), (28.3, 0.35)])

json.dump({'events': sorted(EV), 'days': DAYS, 'times': {'M_land': T_LAND_M, 'E_land': T_LAND_E, 'O_land': T_LAND_O, 'pause': T_PAUSE}},
          open(os.path.join(HERE, 'events.json'), 'w'), ensure_ascii=False)
if '--save' in argv: bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, 'zhelezo.blend'))

spec = arg('--frames')
if spec:
    if '-' in spec and ',' not in spec: a, b = map(int, spec.split('-')); fl = list(range(a, b + 1))
    else: fl = [int(x) for x in spec.split(',')]
    def before(f):
        TY.set_body(counter, f'ДЕНЬ {int(day(f / FPS))}')
        TY.set_body(dist_label, 'ТУРНИК КАЖДЫЙ ДЕНЬ' if f / FPS < T_RET1 - 0.05 else 'ГОД ПРОШЁЛ')
    rendering.render_frames(fl, os.path.join(HERE, arg('--out', 'frames')), before)
print('OK frames', FRAMES, 'days', DAYS, 'M', round(T_LAND_M, 2), 'E', round(T_LAND_E, 2), 'O', round(T_LAND_O, 2), 'pause', T_PAUSE)
