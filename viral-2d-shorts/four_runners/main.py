# «Финиша нет» — сборка проекта Blender: сцена → персонажи → анимация → окружение → камера → текст → рендер.
# blender -b -P main.py -- [--frames A-B|list] [--pct 50] [--samples 8] [--out frames] [--save]
import sys, os, json, math
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import bpy
from mathutils import Matrix
import scene_setup as S
from scene_setup import FPS, FRAMES, emis, key_alpha, poly, empty, bake, circle_pts, rrect
import characters as C
import running_animation as RA
from running_animation import ramp, sm, lerp
import environment as ENV
import lighting, camera, typography as TY, rendering

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
def arg(name, default=None):
    return argv[argv.index(name) + 1] if name in argv else default
PCT, SAMPLES = int(arg('--pct', 100)), int(arg('--samples', 8))
sc = S.setup(PCT, SAMPLES)

LANES = [('MOTIVATION', 4.2), ('EGO', 1.4), ('DISCIPLINE', -1.4), ('OBSESSION', -4.2)]
RUN_X = 0.9
def bump(t, a, b, c, d): return ramp(t, a, b) * (1 - ramp(t, c, d))

# ---------------- истории (темп c — шагов-циклов в секунду)
T_FIN = 25.6
CFG = {
    'MOTIVATION': dict(S=0.6, lift=0.36, bounce=0.05, lean=0.12, arm=0.9, elbow=1.35,
        cadence=lambda t: 0 if t < 2 else lerp(0, 1.8, ramp(t, 2, 2.35)) * (1 - ramp(t, 8, 10.3) * 0.45) * (1 - ramp(t, 11.6, 12.9)),
        walk=lambda t: ramp(t, 9.8, 11.2),
        poses=[('ready', lambda t: 1 - ramp(t, 2, 2.3)), ('stand', lambda t: ramp(t, 12.7, 13.2)), ('sit', lambda t: ramp(t, 13.3, 14.2))]),
    'EGO': dict(S=0.56, lift=0.3, bounce=0.045, lean=0.02, arm=0.75, elbow=1.2,
        cadence=lambda t: 0 if t < 2 else lerp(0, 1.5, ramp(t, 2, 2.4)) * (1 - ramp(t, 14.4, 15.9)),
        walk=lambda t: ramp(t, 14.2, 15.2),
        poses=[('ready', lambda t: 1 - ramp(t, 2, 2.3)), ('wave', lambda t: bump(t, 5.0, 5.4, 7.4, 7.8)), ('stand', lambda t: ramp(t, 15.8, 16.4))]),
    'DISCIPLINE': dict(S=0.58, lift=0.3, bounce=0.04, lean=0.14, arm=0.7, elbow=1.4,
        cadence=lambda t: 0 if t < 2 else lerp(0, 1.42, ramp(t, 2, 2.45)),
        poses=[('ready', lambda t: 1 - ramp(t, 2, 2.3))]),
    'OBSESSION': dict(S=0.62, lift=0.4, bounce=0.05, lean=0.38, arm=1.05, elbow=1.5,
        cadence=lambda t: 0 if t < 2 else lerp(0, 1.95, ramp(t, 2, 2.3)) * (1 + 0.15 * ramp(t, 6, 14)) * (1 - ramp(t, 17.1, 17.6)),
        poses=[('ready', lambda t: 1 - ramp(t, 2, 2.3)), ('fallen', lambda t: ramp(t, 17.3, 17.75))]),
}
def ego_extra(t, p):
    if t > 16.3:   # оглядывается: трибуны пусты
        p['head'] = -0.1 + 0.32 * math.sin((t - 16.3) * 2.4) * min(1, (t - 16.3) / 0.6)
    if 5.0 < t < 7.8: p['head'] = p['head'] + 0.25 * bump(t, 5.0, 5.4, 7.4, 7.8)
    return p
def obs_extra(t, p):
    w = bump(t, 14.8, 15.6, 17.0, 17.3)
    p['torso'] += 0.2 * w * math.sin(t * 12); p['head'] += 0.25 * w * math.sin(t * 17 + 1)
    return p
def ready_breath(t, p):
    if t < 2.2: p['hip'] += 0.012 * math.sin(t * 6) * (1 - ramp(t, 2, 2.2))
    return p
CFG['EGO']['extra'] = lambda t, p: ready_breath(t, ego_extra(t, p))
CFG['OBSESSION']['extra'] = lambda t, p: ready_breath(t, obs_extra(t, p))
CFG['MOTIVATION']['extra'] = ready_breath; CFG['DISCIPLINE']['extra'] = ready_breath

# ---------------- фон экрана, полосы, бегуны
poly('bg', [(-8, 11), (8, 11), (8, -11), (-8, -11)], emis('c_#0b0910', '#0b0910'), -2.0)
lanes, sims, riders = {}, {}, {}
for i, (cname, yc) in enumerate(LANES):
    L = ENV.build_lane(i, cname, yc, crowd=(cname == 'EGO'), seed=11 + i * 7)
    anchor = empty(f'anchor{i}', L['root'], (RUN_X, ENV.GROUND, 0.2))
    R = C.build(cname, anchor, 0.0)
    sh = C.shadow(f'shadow{i}', L['root'], 0.15); sh.location = (RUN_X + 0.02, ENV.GROUND + 0.01, 0.15)
    frames, ground, contacts = RA.simulate(CFG[cname])
    RA.apply(R, frames, bake)
    bake(sh, 'scale', 0, [max(0.55, 1 - (p['hip'] - 0.86) * 2.2) if p['pelvis_rot'] > -0.5 else 1.5 for p in frames])
    ENV.scroll(L, ground)
    TY.lane_label(i, cname, C.PALETTES[cname]['shirt'], L['root'])
    lanes[cname], sims[cname], riders[cname] = L, (frames, ground, contacts), R
emis('c_shadow', '#000000', alpha=True).node_tree.nodes['Mix Shader'].inputs[0].default_value = 0.28

# дистанция: по пути DISCIPLINE, 42,2 км на финише
g_dis = sims['DISCIPLINE'][1]; f_fin = int(T_FIN * FPS); g_fin = g_dis[f_fin]
def km(t): return 42.2 * g_dis[min(FRAMES - 1, int(t * FPS))] / g_fin
STOP = {'MOTIVATION': 13.0, 'EGO': 16.0, 'OBSESSION': 17.5}

# ---------------- истории в окружении
# MOTIVATION: туча и дождь
mot = lanes['MOTIVATION']['root']
rc = empty('raincloud', mot, (RUN_X + 0.1, 1.02, 0.7))
rcm = emis('raincloud', '#3d4152', alpha=True)
for (ox, oy, r) in [(-0.45, 0, 0.26), (-0.1, 0.1, 0.34), (0.3, 0.02, 0.28), (0.6, -0.04, 0.2), (0.05, -0.1, 0.25)]:
    poly(f'rcl{ox}', circle_pts(r, 28, ox, oy), rcm, 0.0, rc)
key_alpha(rcm, [(0, 0), (8.6, 0), (9.4, 1), (30, 1)])
rainm = emis('rain', '#9fc6ff', alpha=True); key_alpha(rainm, [(0, 0), (9.2, 0), (9.7, 0.8), (30, 0.8)])
drops = []
for k in range(26):
    d = poly(f'drop{k}', [(-0.012, 0), (0.012, 0), (-0.03, -0.16), (-0.054, -0.16)], rainm, 0.71, mot, (RUN_X - 0.9 + k * 0.075, 0.8)); drops.append(d)
for k, d in enumerate(drops):
    bake(d, 'location', 1, [0.85 - ((f / FPS * 3.2 + k * 0.37) % 1.85) for f in range(FRAMES)])
# EGO: болельщики подпрыгивают, когда он машет; уходят к 14,5 с
for (hd, r, k) in lanes['EGO'].get('fans', []):
    y0 = hd.location.y; seedp = (r * 7 + k * 3) % 11
    leave = 12.4 + (k % 11) * 0.18 + r * 0.1
    ys = []; sc_ = []
    for f in range(FRAMES):
        t = f / FPS; cheer = bump(t, 4.8, 5.2, 7.6, 8.0) * abs(math.sin(t * 9 + seedp)) * 0.06
        ys.append(y0 + cheer - 0.3 * ramp(t, leave, leave + 0.6)); sc_.append(1 - ramp(t, leave + 0.3, leave + 0.7))
    bake(hd, 'location', 1, ys); bake(hd, 'scale', 0, sc_); bake(hd, 'scale', 1, sc_)
# EGO: корона падает в 18 с
ego = riders['EGO']; crown = ego['crown']; T_CROWN = 18.0
sc.frame_set(int(T_CROWN * FPS)); bpy.context.view_layer.update()
mw = lanes['EGO']['root'].matrix_world.inverted() @ crown.matrix_world
cx0, cy0 = mw.translation.x, mw.translation.y; rot0 = mw.to_euler().z
crown2 = poly('crown_fall', [(-0.14, 0), (0.14, 0), (0.16, 0.16), (0.08, 0.08), (0, 0.2), (-0.08, 0.08), (-0.16, 0.16)], emis('c_#FFD23A', '#FFD23A'), 0.35, lanes['EGO']['root'], (cx0, cy0))
crown2_ink = poly('crown_fall_ink', [(-0.16, -0.02), (0.16, -0.02), (0.19, 0.2), (0.08, 0.11), (0, 0.24), (-0.08, 0.11), (-0.19, 0.2)], emis('c_' + C.INK, C.INK), -0.004, crown2)
xs, ys, rs, vis = [], [], [], []
for f in range(FRAMES):
    t = f / FPS; u = t - T_CROWN
    if u < 0: xs.append(cx0); ys.append(cy0); rs.append(rot0); vis.append(0); continue
    # падение с ускорением и двумя отскоками, ложится на бок
    yfloor = ENV.GROUND + 0.02; h0 = cy0 - yfloor; tf = math.sqrt(2 * h0 / 9.8)
    if u < tf: y = cy0 - 0.5 * 9.8 * u * u
    else:
        uu = u - tf; v1 = 9.8 * tf * 0.35; t1 = 2 * v1 / 9.8
        if uu < t1: y = yfloor + v1 * uu - 0.5 * 9.8 * uu * uu
        else:
            uu -= t1; v2 = v1 * 0.3; t2 = 2 * v2 / 9.8
            y = yfloor + (v2 * uu - 0.5 * 9.8 * uu * uu if uu < t2 else 0)
    xs.append(cx0 + 0.35 * min(1, u / 0.9)); ys.append(y); rs.append(rot0 - 1.55 * sm(u / 0.7)); vis.append(1)
bake(crown2, 'location', 0, xs); bake(crown2, 'location', 1, ys); bake(crown2, 'rotation_euler', 2, rs)
bake(crown2, 'scale', 0, vis); bake(crown2, 'scale', 1, vis)
inv = [1 - v for v in vis]
for o in {o.name: o for o in [crown] + [o for o in bpy.data.objects if o.name.startswith('EGO_crown')]}.values():
    bake(o, 'scale', 0, inv); bake(o, 'scale', 1, inv)

# ---------------- статусы выбывших, затемнение полос
TAGS = {'MOTIVATION': ('СДАЛСЯ', 14.2), 'EGO': ('НЕКОМУ\nХВАСТАТЬ', 17.0), 'OBSESSION': ('ВЫГОРЕЛ', 18.2)}
for cname, (word, tshow) in TAGS.items():
    L = lanes[cname]; k = km(STOP[cname])
    tag = TY.text(f'tag_{cname}', f'{word}\n{k:.0f} КМ'.replace('.', ','), 0.6, '#ffd23a' if cname != 'OBSESSION' else '#ff6b6b', L['root'], (-2.75, -0.02), 1.0)
    sv = [sm((f / FPS - tshow) / 0.25) * (1 + 0.12 * math.sin(min(1, max(0, (f / FPS - tshow) / 0.25)) * math.pi)) * (1 - ramp(f / FPS, 20.6, 21.2)) for f in range(FRAMES)]
    bake(tag, 'scale', 0, sv); bake(tag, 'scale', 1, sv)
    key_alpha(emis(f'dim{LANES.index((cname, dict(LANES)[cname]))}', '#05040a', alpha=True), [(0, 0), (tshow, 0), (tshow + 0.6, 0.5), (20.6, 0.5), (21.6, 1.0), (30, 1.0)])
key_alpha(emis('dim2', '#05040a', alpha=True), [(0, 0), (30, 0)])

# ---------------- финал: дорожка DISCIPLINE выезжает на весь экран
dis = lanes['DISCIPLINE']['root']
T_EXP0, T_EXP1 = 20.8, 22.4
sc_v, y_v, z_v, x_v = [], [], [], []
for f in range(FRAMES):
    u = sm((f / FPS - T_EXP0) / (T_EXP1 - T_EXP0)); s_ = lerp(1, 2.3, u); sc_v.append(s_); y_v.append(lerp(-1.4, 0.0, u)); z_v.append(3.0 if f / FPS > T_EXP0 else 0.0); x_v.append(-RUN_X * s_ * u)
bake(dis, 'scale', 0, sc_v); bake(dis, 'scale', 1, sc_v); bake(dis, 'location', 1, y_v); bake(dis, 'location', 0, x_v); bake(dis, 'location', 2, z_v, interp=0)
lab = bpy.data.objects['label2']; lv = [1 - ramp(f / FPS, T_EXP0, T_EXP0 + 0.4) for f in range(FRAMES)]
bake(lab, 'scale', 0, lv); bake(lab, 'scale', 1, lv)
# арка финиша и лента
arch = empty('arch', dis, (0, 0, 0.12))
xa = [RUN_X + 0.32 + (g_fin - g) for g in g_dis]; bake(arch, 'location', 0, xa)
amat = emis('c_#2b2f3a', '#2b2f3a')
poly('archpost_far', [(-0.22, ENV.GROUND - 0.05), (-0.16, ENV.GROUND - 0.05), (-0.16, 1.05), (-0.22, 1.05)], amat, -0.02, arch)
poly('archpost_near', [(0.16, ENV.GROUND - 0.2), (0.22, ENV.GROUND - 0.2), (0.22, 1.05), (0.16, 1.05)], amat, 0.5, arch)
poly('archbanner', rrect(2.3, 0.4, 0.08, 0, 1.12), emis('c_#ffc21a', '#ffc21a'), 0.51, arch)
TY.text('archtext', 'ФИНИШ  42,2 КМ', 0.24, '#141014', arch, (0, 1.11), 0.52, outline=0)
tape_r = poly('tape', [(-0.19, 0.05), (0.19, 0.05), (0.19, 0.0), (-0.19, 0.0)], emis('c_#ff2d55', '#ff2d55'), 0.25, arch, (0, ENV.GROUND + 1.0))
tr = []
for f in range(FRAMES):
    t = f / FPS; tr.append(0 if t < T_FIN + 0.03 else 1)
bake(tape_r, 'scale', 0, [1 - v for v in tr]); bake(tape_r, 'scale', 1, [1 - v for v in tr])
for side, x0 in (('l', -0.19), ('r', 0.19)):   # половинки ленты свисают после разрыва
    piece = poly(f'tape_{side}', [(0, 0.025), (0.19 * (1 if side == 'l' else -1), 0.025), (0.19 * (1 if side == 'l' else -1), -0.025), (0, -0.025)], emis('c_#ff2d55', '#ff2d55'), 0.25, arch, (x0, ENV.GROUND + 1.02))
    rot = [0 if t < T_FIN + 0.03 else (-1 if side == 'l' else 1) * 1.35 * sm((t - T_FIN) / 0.5) + 0.12 * math.sin((t - T_FIN) * 7) * math.exp(-(t - T_FIN)) for t in (f / FPS for f in range(FRAMES))]
    bake(piece, 'rotation_euler', 2, rot); bake(piece, 'scale', 0, tr); bake(piece, 'scale', 1, tr)
# табличка «ДЕНЬ 2»
T_DAY2 = 27.6
sign = empty('day2', dis, (0, 0, 0.11)); bake(sign, 'location', 0, [RUN_X + 1.2 + (g_dis[int(T_DAY2 * FPS)] - g) for g in g_dis])
poly('day2post', [(-0.03, -0.82), (0.03, -0.82), (0.03, 0.15), (-0.03, 0.15)], amat, 0.0, sign)
poly('day2board', rrect(1.25, 0.5, 0.08, 0, 0.35), emis('c_#0e7c4a', '#0e7c4a'), 0.01, sign)
poly('day2rim', rrect(1.33, 0.58, 0.1, 0, 0.35), emis('c_#ffffff', '#ffffff'), 0.005, sign)
TY.text('day2text', 'ДЕНЬ 2', 0.3, '#ffffff', sign, (0, 0.35), 0.02, outline=0)

# ---------------- верх: счётчик дистанции; крючок; итог
dist_label = TY.text('dist_label', 'МАРАФОН · 42,2 КМ', 0.62, '#9aa3b5', None, (0, 6.82), 2.5, outline=0)
counter = TY.text('counter', '0,0 КМ', 1.0, '#ffffff', None, (0, 6.08), 2.5)
hook_bg = poly('hook_bg', rrect(8.6, 2.3, 0.4, 0, 0), emis('c_#0b0910', '#0b0910'), 4.0)
hook = TY.text('hook', 'КТО ДОБЕЖИТ\nДО КОНЦА?', 0.95, '#ffffff', None, (0, 0.02), 4.1)
hv = [1 - ramp(f / FPS, 1.7, 1.95) for f in range(FRAMES)]
for o in (hook_bg, hook): bake(o, 'scale', 0, hv); bake(o, 'scale', 1, hv)
go = TY.text('go', 'СТАРТ!', 1.6, '#ffd23a', None, (0, 0), 4.2, outline=0.07)
gv = [bump(f / FPS, 1.95, 2.05, 2.55, 2.75) * (1 + 0.15 * (1 - ramp(f / FPS, 1.95, 2.3))) for f in range(FRAMES)]
bake(go, 'scale', 0, gv); bake(go, 'scale', 1, gv)
fin1 = TY.text('fin1', 'ФИНИША НЕТ.', 1.0, '#ffffff', None, (0, 4.55), 4.0)
fin2 = TY.text('fin2', 'ЕСТЬ ПРИВЫЧКА.', 1.0, '#ffd23a', None, (0, -4.45), 4.0)
for o, tp in ((fin1, 27.2), (fin2, 28.2)):
    v = [sm((f / FPS - tp) / 0.3) * (1 + 0.1 * math.sin(min(1, max(0, (f / FPS - tp) / 0.3)) * math.pi)) for f in range(FRAMES)]
    bake(o, 'scale', 0, v); bake(o, 'scale', 1, v)
# разделители полос гаснут при выезде дорожки
for i in range(4):
    sep = bpy.data.objects[f'sep{i}']; sv = [1 - ramp(f / FPS, T_EXP0, T_EXP0 + 0.6) if i != 2 else 1 for f in range(FRAMES)]
    bake(sep, 'scale', 1, sv)

# ---------------- свет, камера
lighting.apply_time_of_day(); lighting.sky_bodies(list(lanes.values()))
camera.build(punches=[(2.0, 0.6), (17.5, 0.35), (T_EXP1, 0.5), (T_FIN, 0.6)])

# ---------------- журнал звуковых событий
ev = []
for cname, (fr, gr, contacts) in sims.items():
    for t, side in contacts: ev.append([round(t, 3), 'step', cname])
ev += [[1.95, 'start', ''], [8.9, 'thunder', 'MOTIVATION'], [5.1, 'cheer', 'EGO'], [12.6, 'crowd_leave', 'EGO'], [T_CROWN, 'crown_drop', 'EGO'],
       [17.55, 'fall', 'OBSESSION'], [T_EXP0, 'whoosh', ''], [T_EXP1, 'boom', ''], [T_FIN, 'finish', ''], [27.2, 'hit', ''], [28.2, 'hit', ''], [T_DAY2 - 0.4, 'whoosh', '']]
json.dump({'events': sorted(ev), 'km': {k: round(km(v), 1) for k, v in STOP.items()}}, open(os.path.join(HERE, 'events.json'), 'w'), ensure_ascii=False)

if '--save' in argv:
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, 'finisha_net.blend'))

# ---------------- рендер
spec = arg('--frames')
if spec:
    if '-' in spec and ',' not in spec: a, b = map(int, spec.split('-')); fl = list(range(a, b + 1))
    else: fl = [int(x) for x in spec.split(',')]
    def before(f):
        t = f / FPS
        if t < T_DAY2 - 0.3:
            TY.set_body(counter, f'{min(42.2, km(t)):.1f} КМ'.replace('.', ',')); TY.set_body(dist_label, 'МАРАФОН · 42,2 КМ')
        else:
            TY.set_body(counter, f'{max(0.0, km(t) - km(T_DAY2 - 0.3)):.1f} КМ'.replace('.', ',')); TY.set_body(dist_label, 'ДЕНЬ 2 · СНОВА СТАРТ')
    rendering.render_frames(fl, os.path.join(HERE, arg('--out', 'frames')), before)
print('OK frames', FRAMES)
