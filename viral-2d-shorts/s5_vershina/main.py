# «Вершина» — 30 с, 9:16. Четверо лезут по скальным столбам, вид со спины. Скала с зацепами — заранее нарисованная
# высокая текстура (make_rock.py), прокручивается внутри полосы; руки и ноги перехватывают те же зацепы (climb.py).
# python3 make_rock.py; blender -b -noaudio -P main.py -- [--frames A-B|list] [--pct 50] [--out frames] [--save]
import sys, os, json, math, random
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(HERE, '..', 'lib')]
import bpy
import scene_setup as S
from scene_setup import FPS, FRAMES, emis, key_alpha, poly, empty, bake, circle_pts, rrect
import rigs, light, camera, typography as TY, rendering, lanes as LN, scenery as SC
from solver import sm, lerp, ramp, bump, mix2, blend, bake_rig, base, solve, fk_hand
import climb as C

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
def arg(n, d=None): return argv[argv.index(n) + 1] if n in argv else d
sc = S.setup(int(arg('--pct', 100)), int(arg('--samples', 8)))
def T(f): return f / FPS

XC, Y0, RSC = 0.6, -0.45, 1.05             # ось маршрута в полосе, высота таза на экране, масштаб рига
ZL = [0.0, 0.95, 1.9, 2.85]
T_EXP0, T_EXP1 = 20.8, 22.3
TL0, TL1, T_TOP = C.TL0, C.TL1, C.T_TOP
META = json.load(open(os.path.join(HERE, 'tex', 'meta.json')))
EV = []
light.DAY.update({'mtn': '#7d8fb0', 'mtn2': '#6a7b9c', 'snowpk': '#eef3f8', 'pine': '#2f7d5a', 'pine2': '#276a4c', 'valley': '#3f9a62',
                  'valley2': '#348553', 'cloudsea': '#ffffff', 'cloudsea2': '#dfe6f2', 'rope': '#ff8a2a'})
PI = math.pi


def pose(px, py, hands, feet, tr=0.0, hr=0.0, fx=1.0, extra=None):
    p = base(py); p.update(px=px, tr=tr, hr=hr); p['hands'] = dict(hands); p['feet'] = dict(feet)
    if extra: p.update(extra)
    ch = solve(p, front=True); ch['pelvis.fx'] = fx; return ch


def climb_pose(cn, c, dpx=0.0, dpy=0.0, hr=0.0, hands=None):
    h = {k: C.limb_pos(cn, 'h' + k, c)[0] for k in 'AB'}; ft = {k: C.limb_pos(cn, 'f' + k, c)[0] for k in 'AB'}
    h = {k: (v[0], v[1] + 0.02) for k, v in h.items()}; ft = {k: (v[0], v[1] + 0.07) for k, v in ft.items()}
    if hands: h.update(hands)
    px, py = C.body(cn, c)
    return pose(px + dpx, py + dpy, h, ft, -0.15 * px, hr)


def harness_sit(px, py, hr=0.0, hA=None, hB=None, feet_dy=0.0, fx=1.0):
    """висит в обвязке: ноги упёрты в скалу, руки на верёвке"""
    return pose(px, py, {'A': hA or (px + 0.04, py + 1.0), 'B': hB or (px - 0.02, py + 0.82)},
                {'A': (px + 0.33, py - 0.45 + feet_dy), 'B': (px - 0.31, py - 0.43 + feet_dy)}, 0.0, hr, fx)


def limp(px, py, t, fx=1.0):
    return pose(px, py, {'A': (px + 0.27 + 0.03 * math.sin(t * 2), py - 0.02), 'B': (px - 0.26, py + 0.0)},
                {'A': (px + 0.16, py - 0.86), 'B': (px - 0.13, py - 0.88)}, 0.08 * math.sin(t * 1.3), 0.45, fx)


# ---------------- MOTIVATION: рванул, посмотрел вниз — дрожит, его спускают
T_LOOK, T_LET = 8.3, 9.9
def mot(f):
    t = T(f); c = C.CYC['MOTIVATION'][f]
    if t < T_LOOK: return climb_pose('MOTIVATION', c)
    sh = 0.018 * math.sin(t * 47) * ramp(t, T_LOOK, T_LOOK + 0.3)
    b = climb_pose('MOTIVATION', c, sh, -0.06 * ramp(t, T_LOOK, T_LOOK + 0.4), 0.45 * ramp(t, T_LOOK, T_LOOK + 0.35))
    if t < T_LET: return b
    px, py = C.body('MOTIVATION', c); u = t - T_LET
    drop = 1.9 * max(0.0, u - 0.25) + 0.12 * abs(math.sin(u * 7))
    return blend(b, harness_sit(px, py - 0.25 - drop, 0.25, feet_dy=0.1 * abs(math.sin(u * 7))), ramp(t, T_LET, T_LET + 0.35))


# ---------------- EGO: селфи на 20 метрах, «НЕТ СЕТИ», ищет сеть рукой вверх — спускается, глядя в телефон
T_PHONE, T_NOSIG, T_SEARCH, T_LOWER = 4.95, 7.0, 7.4, 9.4
def ego(f):
    t = T(f); c = C.CYC['EGO'][f]; px, py = C.body('EGO', c)
    a = climb_pose('EGO', c)
    if t < T_PHONE: return a
    selfie = climb_pose('EGO', c, hr=-0.3, hands={'B': (px - 0.42, py + 0.93 + 0.02 * math.sin(t * 3))})
    if t < T_SEARCH: return blend(a, selfie, ramp(t, T_PHONE, T_PHONE + 0.4))
    search = climb_pose('EGO', c, 0.03 * math.sin(t * 3), hr=-0.15, hands={'B': (px - 0.28 + 0.1 * math.sin(t * 6), py + 1.04)})
    if t < T_LOWER: return blend(selfie, search, ramp(t, T_SEARCH, T_SEARCH + 0.35))
    u = t - T_LOWER; drop = 1.4 * max(0.0, u - 0.3)
    return blend(search, harness_sit(px, py - 0.2 - drop, -0.35, hB=(px - 0.1, py - 0.2 - drop + 0.55)), ramp(t, T_LOWER, T_LOWER + 0.4))


# ---------------- OBSESSION: лезет рывками, большой прыжок — промах, срыв, верёвка ловит, висит
T_JUMP, T_MISS, T_CATCH = C.T_DYNO + 0.3, C.T_DYNO + 0.65, C.T_DYNO + 1.2
FALL = 2.4
def obs(f):
    t = T(f); c = C.CYC['OBSESSION'][f]; px, py = C.body('OBSESSION', c)
    hop = 0.06 * abs(math.sin(2 * PI * c))
    if t < C.T_DYNO: return climb_pose('OBSESSION', c, 0.0, hop)
    a = climb_pose('OBSESSION', c)
    crouch = climb_pose('OBSESSION', c, 0.0, -0.2)
    if t < T_JUMP: return blend(a, crouch, ramp(t, C.T_DYNO, T_JUMP))
    target = py + 1.75
    if t < T_MISS:                                      # прыжок: обе руки к далёкому зацепу
        u = ramp(t, T_JUMP, T_MISS); y = py - 0.2 + 0.85 * math.sin(PI / 2 * u)
        return pose(px, y, {'A': (0.12, y + 1.0), 'B': (-0.05, y + 1.02)}, {'A': (0.25, y - 0.8), 'B': (-0.22, y - 0.78)}, 0.0, -0.2)
    y_ap = py + 0.65
    if t < T_CATCH:                                     # срыв: падает, руки вверх, ноги врозь
        u = (t - T_MISS) / (T_CATCH - T_MISS); y = y_ap - FALL * u * u
        return pose(px, y, {'A': (0.42, y + 0.85 + 0.1 * math.sin(t * 30)), 'B': (-0.4, y + 0.9 - 0.1 * math.sin(t * 30))},
                    {'A': (0.42, y - 0.72), 'B': (-0.38, y - 0.75)}, 0.1 * math.sin(t * 20), 0.2)
    u = t - T_CATCH; y = y_ap - FALL + 0.3 * math.exp(-u * 3.5) * math.sin(u * 13) - 0.05
    fx = 1 - 0.55 * math.sin(u * 1.6) ** 2
    return limp(px, y, t, fx)


# ---------------- DISCIPLINE: ровно, три точки опоры; таймлапс — вершина: выбирается на площадку, руки вверх
YT = C.y_top()
def dis(f):
    t = T(f); c = C.CYC['DISCIPLINE'][f]
    a = climb_pose('DISCIPLINE', c)
    if t < T_TOP: return a
    px, py = C.body('DISCIPLINE', c)
    mant = pose(0.0, YT - 0.25, {'A': (0.3, YT + 0.04), 'B': (-0.3, YT + 0.04)}, {'A': (0.24, YT - 0.82), 'B': (-0.2, YT - 0.7)}, 0.0, 0.0)
    stand = pose(0.0, YT + 1.0, {'A': (0.3, YT + 0.93), 'B': (-0.3, YT + 0.94)}, {'A': (0.14, YT + 0.08), 'B': (-0.14, YT + 0.08)}, 0.0, 0.0)
    win = pose(0.0, YT + 1.0 + 0.02 * math.sin(t * 5), {'A': (0.44, YT + 1.98), 'B': (-0.44, YT + 1.98)}, {'A': (0.14, YT + 0.08), 'B': (-0.14, YT + 0.08)}, 0.0, -0.1)
    if t < T_TOP + 0.45: return blend(a, mant, ramp(t, T_TOP, T_TOP + 0.45))
    if t < T_TOP + 1.0: return blend(mant, stand, ramp(t, T_TOP + 0.45, T_TOP + 1.0))
    return blend(stand, win, ramp(t, T_TOP + 1.1, T_TOP + 1.45))

SIM = {'MOTIVATION': mot, 'EGO': ego, 'DISCIPLINE': dis, 'OBSESSION': obs}
QUIT = {'MOTIVATION': T_LET, 'EGO': T_LOWER, 'OBSESSION': T_CATCH}
CH = {cn: [SIM[cn](f) for f in range(FRAMES)] for cn in C.LANES}
PY = {cn: [ch['pelvis.y'] for ch in CH[cn]] for cn in C.LANES}
FREEZE = {'MOTIVATION': T_LET, 'EGO': T_LOWER}
SCROLL = {}
for cn in C.LANES:
    v = list(PY[cn])
    if cn in FREEZE:
        k = int(FREEZE[cn] * FPS); v = v[:k] + [v[k]] * (FRAMES - k)
    if cn == 'OBSESSION':                              # в прыжке и срыве камера ведёт плотно, после рывка верёвки — мягко
        taus = [0.45 if T(f) < T_JUMP - 0.15 else (0.14 if T(f) < T_MISS else (0.05 if T(f) < T_CATCH else 0.3)) for f in range(FRAMES)]
        s_, out = v[0], []
        for x, tau in zip(v, taus): s_ += (x - s_) * min(1.0, 1 / (FPS * tau)); out.append(s_)
        SCROLL[cn] = out
    else: SCROLL[cn] = C.follow(v, 0.32)
SC0 = {cn: SCROLL[cn][0] for cn in C.LANES}
def meters(cn, f): return int(round(25 * (PY[cn][f] - PY[cn][0]) / 5) * 5)


# ---------------- полоса
def M(n, c='#ff00ff', alpha=False): return SC.M(n, light.DAY.get(n, c), alpha)
def E(c): return emis('c_' + c, c)
def A(name, col, a):
    m = emis(name, col, alpha=True); key_alpha(m, a if isinstance(a, list) else [(0, a), (30, a)]); return m
def pine(name, parent, x, y, s, z):
    poly(name + 't', [(x - 0.035 * s, y), (x + 0.035 * s, y), (x + 0.035 * s, y + 0.2 * s), (x - 0.035 * s, y + 0.2 * s)], M('trunk', '#6b4a35'), z, parent)
    for k, (w, y0, y1) in enumerate([(0.42, 0.15, 0.6), (0.34, 0.42, 0.85), (0.24, 0.66, 1.05)]):
        poly(f'{name}c{k}', [(x - w * s, y + y0 * s), (x + w * s, y + y0 * s), (x, y + y1 * s)], M('pine' if k % 2 == 0 else 'pine2'), z + 0.0005 * k, parent)


def node_bake(nt, path, index, values):
    if nt.animation_data is None: nt.animation_data_create()
    if nt.animation_data.action is None: nt.animation_data.action = bpy.data.actions.new(nt.name + '_nt')
    act = nt.animation_data.action; fc = act.fcurves.find(path, index=index)
    if fc: act.fcurves.remove(fc)
    fc = act.fcurves.new(path, index=index); fc.keyframe_points.add(FRAMES); co = []
    for f, v in enumerate(values): co += [f, v]
    fc.keyframe_points.foreach_set('co', co); fc.keyframe_points.foreach_set('interpolation', [1] * FRAMES); fc.update()


def rock_material(i, cn, r):
    """текстура скалы в координатах полосы: x, y полосы → (u, v) картинки; v сдвигается вместе с прокруткой"""
    mt = META[cn]; W, H = mt['X1'] - mt['X0'], mt['YMAX'] - mt['YMIN']
    img = bpy.data.images.load(os.path.join(HERE, 'tex', f'rock_{i}.png'))
    m = bpy.data.materials.new(f'rock{i}'); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial'); tc = nt.nodes.new('ShaderNodeTexCoord'); tc.object = r
    mp = nt.nodes.new('ShaderNodeMapping'); mp.name = 'map'; mp.vector_type = 'POINT'
    tx = nt.nodes.new('ShaderNodeTexImage'); tx.image = img; tx.extension = 'CLIP'; tx.interpolation = 'Linear'
    mul = nt.nodes.new('ShaderNodeMixRGB'); mul.name = 'tint'; mul.blend_type = 'MULTIPLY'; mul.inputs[0].default_value = 1.0
    em = nt.nodes.new('ShaderNodeEmission'); tr = nt.nodes.new('ShaderNodeBsdfTransparent'); mix = nt.nodes.new('ShaderNodeMixShader')
    L = nt.links.new
    L(tc.outputs['Object'], mp.inputs['Vector']); L(mp.outputs['Vector'], tx.inputs['Vector'])
    L(tx.outputs['Color'], mul.inputs[1]); L(mul.outputs[0], em.inputs['Color'])
    L(tx.outputs['Alpha'], mix.inputs[0]); L(tr.outputs[0], mix.inputs[1]); L(em.outputs[0], mix.inputs[2]); L(mix.outputs[0], out.inputs[0])
    mp.inputs['Scale'].default_value = (1 / (RSC * W), 1 / (RSC * H), 1.0)
    mp.inputs['Location'].default_value = ((-XC / RSC - mt['X0']) / W, 0.0, 0.0)
    node_bake(nt, 'nodes["map"].inputs[1].default_value', 1, [(-Y0 / RSC + SCROLL[cn][f] - mt['YMIN']) / H for f in range(FRAMES)])
    for k in range(3):
        node_bake(nt, 'nodes["tint"].inputs[2].default_value', k, [light.s2l(max(0, min(1, light.tint(T(f))[k]))) for f in range(FRAMES)])
    return m


def build_lane(i, cname, yc):
    rnd = random.Random(41 + i * 13); r = LN.root(i, yc); r.location.z = ZL[i]; L = {'root': r}
    scr = SCROLL[cname]; s_ = [RSC * (v - SC0[cname]) for v in scr]
    L['sun'], L['moon'] = SC.sky(i, r, rnd, sun_x=-3.6 if i != 2 else 2.6, moon_x=-2.4 if i != 2 else 2.0); SC.clouds(i, r, rnd, 3, (0.6, 1.15))
    far = empty(f'far{i}', r, (0, 0, 0.02)); mid = empty(f'mid{i}', r, (0, 0, 0.03))
    x = -7.0
    while x < 9.0:
        w, hh = rnd.uniform(1.6, 2.6), rnd.uniform(1.0, 1.7); col = rnd.choice(['mtn', 'mtn2'])
        poly(f'mt{i}_{x:.1f}', [(x - w, -1.4), (x + w, -1.4), (x + 0.1, -0.85 + hh), (x - 0.1, -0.85 + hh)], M(col), 0.0, far)
        poly(f'mts{i}_{x:.1f}', [(x - w * 0.24, -0.85 + hh - 0.38), (x + w * 0.24, -0.85 + hh - 0.38), (x + 0.1, -0.85 + hh), (x - 0.1, -0.85 + hh)], M('snowpk'), 0.001, far)
        x += w * rnd.uniform(0.9, 1.3)
    bake(far, 'location', 1, [-0.04 * v for v in s_])
    x = -8.0
    while x < 9.0:
        w = rnd.uniform(1.4, 2.4); top = rnd.uniform(-0.75, -0.35)
        poly(f'hl{i}_{x:.1f}', [(x - w, -7.0)] + [(x + w * math.cos(a), top + 0.35 * math.sin(a)) for a in [PI * (1 - k / 12) for k in range(13)]] + [(x + w, -7.0)], M('valley'), 0.0, mid)
        for j in range(3): pine(f'hp{i}_{x:.1f}_{j}', mid, x + rnd.uniform(-w * 0.6, w * 0.6), top - 0.1 - rnd.uniform(0, 0.4), rnd.uniform(0.35, 0.5), 0.002)
        x += w * rnd.uniform(1.0, 1.4)
    bake(mid, 'location', 1, [-0.22 * v for v in s_])
    # скала: прямоугольник ровно по полосе, текстура едет по прокрутке
    rm = rock_material(i, cname, r); L['rockmat'] = rm
    poly(f'rock{i}', [(XC - 2.75, -1.4), (XC + 2.75, -1.4), (XC + 2.75, 1.4), (XC - 2.75, 1.4)], rm, 0.1, r)
    wall = empty(f'wall{i}', r, (XC, Y0, 0.2)); wall.scale = (RSC, RSC, 1); L['wall'] = wall
    bake(wall, 'location', 1, [Y0 - RSC * (v - 0.0) for v in scr])
    LN.frame(i, r); LN.label(i, cname, r)
    return L


lanes, riders = {}, {}
LN.background()
for i, cname in enumerate(C.LANES):
    yc = LN.LANES[i][1]; L = build_lane(i, cname, yc)
    R = rigs.build(cname, L['wall'], back=True)
    pv = R['pelvis']; p = rigs.PALETTES[cname]
    poly(f'{cname}_belt', rrect(0.46, 0.07, 0.025, 0, 0.1), E('#2a2c33'), 0.073, pv)
    poly(f'{cname}_chalk', rrect(0.12, 0.14, 0.035, 0.0, 0.0), E(LN.COL[cname]), 0.075, pv)
    poly(f'{cname}_chalkr', rrect(0.12, 0.03, 0.012, 0.0, 0.07), E('#f4f1ea'), 0.076, pv)
    for s in 'AB': poly(f'{cname}_loop{s}', rrect(0.2, 0.05, 0.02, 0, -0.08), E('#2a2c33'), 0.008, R['thigh' + s])
    bake_rig(R, CH[cname], bake, front=True)
    lanes[cname], riders[cname] = L, R

# ---------------- верёвки: верхняя страховка — от обвязки вверх; у DISCIPLINE — нижняя (тянется вниз)
for i, cname in enumerate(C.LANES):
    L = lanes[cname]; r = L['root']
    rp = empty(f'ropeg{i}', r, (0, 0, 0.18))
    poly(f'rope{i}', [(-0.016, 0), (0.016, 0), (0.016, 1), (-0.016, 1)], M('rope'), 0.0, rp)
    xs, ys, rs, ls = [], [], [], []
    for f in range(FRAMES):
        t = T(f); ch = CH[cname][f]
        hx, hy = XC + RSC * ch['pelvis.x'], Y0 + RSC * (ch['pelvis.y'] + 0.06 - SCROLL[cname][f])
        if cname == 'DISCIPLINE':
            ty = lerp(-1.4, -3.95, ramp(t, T_EXP0, T_EXP1)); tx = XC - 0.2
        else:
            ty, tx = 1.4, XC + 0.05
        dx, dy = tx - hx, ty - hy
        xs.append(hx); ys.append(hy); ls.append(max(0.001, math.hypot(dx, dy))); rs.append(math.atan2(-dx, dy))
    bake(rp, 'location', 0, xs); bake(rp, 'location', 1, ys); bake(rp, 'rotation_euler', 2, rs); bake(rp, 'scale', 1, ls)
    if cname == 'DISCIPLINE': bake(rp, 'scale', 0, [1.0 if T(f) < T_TOP + 1.0 else 0.0 for f in range(FRAMES)])

# ---------------- MOTIVATION: капли пота, когда смотрит вниз
lm = lanes['MOTIVATION']
for k in range(3):
    dp = poly(f'sweat{k}', [(0, 0.06), (0.03, 0.0), (0.0, -0.03), (-0.03, 0.0)], E('#9fd8ff'), 0.4, lm['wall'])
    xs, ys, ss = [], [], []
    for f in range(FRAMES):
        t = T(f); ch = CH['MOTIVATION'][f]; ph = ((t - T_LOOK) * 1.6 + k / 3) % 1
        xs.append(ch['pelvis.x'] + (0.2 + 0.05 * k) * (1 if k % 2 else -1)); ys.append(ch['pelvis.y'] + 1.0 - 0.25 * ph)
        ss.append(bump(t, T_LOOK + 0.1, T_LOOK + 0.3, T_LET - 0.1, T_LET) * (1 - ph))
    bake(dp, 'location', 0, xs); bake(dp, 'location', 1, ys); bake(dp, 'scale', 0, ss); bake(dp, 'scale', 1, ss)
exc = TY.text('m_exc', '!!', 0.62, '#ffd23a', lm['wall'], (0, 0), 0.45, outline=0.05)
bake(exc, 'location', 0, [CH['MOTIVATION'][f]['pelvis.x'] + 0.5 for f in range(FRAMES)])
bake(exc, 'location', 1, [CH['MOTIVATION'][f]['pelvis.y'] + 1.05 for f in range(FRAMES)])
LN.pop(exc, T_LOOK + 0.05, 0.2, (T_LET - 0.1, T_LET + 0.1), 0.25)
EV += [[T_LOOK + 0.05, 'look_down', 'MOTIVATION'], [T_LET + 0.2, 'lower', 'MOTIVATION']]

# ---------------- EGO: телефон (экран к нему — нам видно), вспышки, «НЕТ СЕТИ»
le = lanes['EGO']
ph = empty('phone', le['wall'], (0, 0, 0.3)); php = empty('phone_s', ph, (0, 0, 0)); php.scale = (1.45, 1.45, 1)
poly('ph_body', rrect(0.15, 0.26, 0.03), E('#1d1d22'), 0.0, php)
poly('ph_scr', rrect(0.125, 0.22, 0.02), E('#bfe7ff'), 0.001, php)
poly('ph_face', circle_pts(0.035, 16, 0, -0.01), E(rigs.PALETTES['EGO']['skin']), 0.002, php)
poly('ph_crown', [(-0.03, 0.025), (0.03, 0.025), (0.035, 0.055), (0.012, 0.04), (0.0, 0.06), (-0.012, 0.04), (-0.035, 0.055)], E('#FFD23A'), 0.002, php)
poly('ph_smile', rrect(0.03, 0.008, 0.004, 0, -0.03), E('#5a1a22'), 0.003, php)
fl = poly('ph_flash', rrect(0.125, 0.22, 0.02), E('#ffffff'), 0.004, php)
LN.show(fl, lambda t: max(bump(t, 5.7, 5.72, 5.8, 5.9), bump(t, 6.3, 6.32, 6.4, 6.5)))
nosig = poly('ph_nosig', rrect(0.125, 0.06, 0.01, 0, 0.07), E('#ff3b3b'), 0.005, php)
LN.show(nosig, lambda t: ramp(t, T_NOSIG, T_NOSIG + 0.1) * (1 if (t * 3) % 1 < 0.7 else 0.4))
xs, ys = [], []
for f in range(FRAMES):
    hx, hy = fk_hand(CH['EGO'][f], 'B', True); xs.append(hx); ys.append(hy + 0.1)
bake(ph, 'location', 0, xs); bake(ph, 'location', 1, ys)
LN.show(ph, lambda t: ramp(t, T_PHONE + 0.15, T_PHONE + 0.3))
pop = empty('nosig_pop', le['root'], (XC - 2.45, 0.22, 0.7))
poly('pop_bg', rrect(2.6, 0.72, 0.2), E('#ffffff'), 0.0, pop)
poly('pop_k', rrect(2.7, 0.82, 0.24), E('#17121c'), -0.001, pop)
poly('pop_tail', [(0.85, -0.3), (1.45, -0.55), (1.15, -0.28)], E('#ffffff'), 0.001, pop)
poly('pop_tailk', [(0.8, -0.33), (1.53, -0.6), (1.2, -0.24)], E('#17121c'), 0.0005, pop)
for k in range(4): poly(f'pop_bar{k}', rrect(0.07, 0.1 + 0.08 * k, 0.015, -1.0 + 0.11 * k, -0.17 + 0.04 * k), E('#9aa3b5'), 0.002, pop)
poly('pop_x', [(-1.12, 0.17), (-1.06, 0.23), (-0.6, -0.17), (-0.66, -0.23)], E('#e0262e'), 0.003, pop)
TY.text('pop_tx', 'НЕТ СЕТИ', 0.44, '#e0262e', pop, (0.28, -0.02), 0.002, outline=0)
LN.show(pop, lambda t: bump(t, T_NOSIG, T_NOSIG + 0.15, T_LOWER + 0.4, T_LOWER + 0.6) * (1 + 0.05 * math.sin(t * 20)))
EV += [[T_PHONE + 0.2, 'phone', 'EGO'], [5.7, 'shutter', 'EGO'], [6.3, 'shutter', 'EGO'], [T_NOSIG, 'error', 'EGO'], [T_LOWER + 0.2, 'lower', 'EGO']]

# ---------------- OBSESSION: звёздочки после срыва
lo = lanes['OBSESSION']
for k in range(3):
    stv = poly(f'dizzy{k}', [(0, 0.06), (0.018, 0.018), (0.06, 0), (0.018, -0.018), (0, -0.06), (-0.018, -0.018), (-0.06, 0), (-0.018, 0.018)], E('#ffd23a'), 0.4, lo['wall'])
    xs, ys, ss = [], [], []
    for f in range(FRAMES):
        t = T(f); a = t * 5 + k * 2.09; ch = CH['OBSESSION'][f]
        xs.append(ch['pelvis.x'] + 0.22 * math.cos(a)); ys.append(ch['pelvis.y'] + 1.05 + 0.05 * math.sin(a)); ss.append(ramp(t, T_CATCH + 0.3, T_CATCH + 0.5))
    bake(stv, 'location', 0, xs); bake(stv, 'location', 1, ys); bake(stv, 'scale', 0, ss); bake(stv, 'scale', 1, ss)
spd = empty('speed', lo['root'], (0, 0, 0.6)); rs2 = random.Random(5)
for k in range(9):
    x = XC + rs2.choice([-1, 1]) * rs2.uniform(0.75, 1.9); y = rs2.uniform(-1.2, 1.2); ln_ = rs2.uniform(0.5, 1.1)
    g = empty(f'spd{k}', spd, (x, 0, 0)); poly(f'spdl{k}', rrect(0.035, ln_, 0.017), A('spdm', '#ffffff', 0.75), 0.0, g)
    bake(g, 'location', 1, [((y * 0.7 + 9 * (T(f) - T_MISS) + 0.85) % 1.7) - 0.85 for f in range(FRAMES)])
LN.show(spd, lambda t: bump(t, T_MISS + 0.05, T_MISS + 0.12, T_CATCH - 0.05, T_CATCH + 0.05))
scream = TY.text('o_scream', 'А-А-А!', 0.5, '#ffffff', lo['root'], (XC + 1.75, 0.55), 0.7, outline=0.05)
LN.pop(scream, T_MISS + 0.05, 0.15, (T_CATCH + 0.4, T_CATCH + 0.6), 0.3)
EV += [[T_JUMP, 'jump', 'OBSESSION'], [T_MISS, 'slip', 'OBSESSION'], [T_CATCH, 'catch', 'OBSESSION']]
for cn in C.LANES:                                       # перехваты: щелчок/шорох на каждый захват руки
    for f in range(1, FRAMES):
        c0, c1 = C.CYC[cn][f - 1], C.CYC[cn][f]
        for limb, (ph_, _, _) in C.LIMBS.items():
            if limb[0] == 'h' and math.floor(c1 - ph_ - C.MOVE) > math.floor(c0 - ph_ - C.MOVE) and c1 - ph_ - C.MOVE >= 0:
                EV.append([T(f), 'grab', cn])

# ---------------- DISCIPLINE: небо и скала дорастают при раскрытии, облака в таймлапсе, море облаков у вершины
dl = lanes['DISCIPLINE']; dr = dl['root']
eu = empty('ext_up', dr, (0, 1.39, 0.0)); ed = empty('ext_dn', dr, (0, -1.39, 0.0))
poly('ext_sky', [(-15, 0), (15, 0), (15, 3.6), (-15, 3.6)], M('sky_top', '#6fb6ff'), 0.0, eu)
rs_ = random.Random(907)
for k in range(22): poly(f'starx{k}', circle_pts(0.016 + rs_.random() * 0.022, 8), M('stars', '#ffffff', alpha=True), 0.0034, eu, (rs_.uniform(-3.0, 3.2), rs_.uniform(0.15, 3.4)))
poly('ext_rock_u', [(XC - 2.75, -0.01), (XC + 2.75, -0.01), (XC + 2.75, 3.6), (XC - 2.75, 3.6)], dl['rockmat'], 0.1, eu)
poly('ext_rock_d', [(XC - 2.75, 0.01), (XC + 2.75, 0.01), (XC + 2.75, -2.7), (XC - 2.75, -2.7)], dl['rockmat'], 0.1, ed)
sv = [sm((T(f) - 21.05) / (T_EXP1 - 21.05)) for f in range(FRAMES)]
for e_ in (eu, ed): bake(e_, 'scale', 1, sv); bake(e_, 'scale', 0, [1.0 if v > 0 else 0.0 for v in sv])
s_top = SCROLL['DISCIPLINE'][-1]
def bank(name, mat, top, amp, per, z, parent, ph=0.0, bottom=-9.0):
    pts = []; x = -8.0
    while x <= 8.0:
        for k in range(9):
            a = PI * k / 8; pts.append((x + per * k / 8, top + amp * math.sin(a) * (0.75 + 0.25 * math.sin(x * 1.7 + ph))))
        x += per
    return poly(name, pts + [(8.0 + per, bottom), (-8.0, bottom)], mat, z, parent)
cs = empty('cloudsea', dr, (0, 0, 0.035))
bank('cs_b', M('cloudsea2'), 0.18, 0.25, 1.0, 0.0, cs, 1.3); bank('cs_f', M('cloudsea'), 0.0, 0.2, 0.8, 0.001, cs)
bake(cs, 'location', 1, [-1.75 - 0.3 * RSC * (SCROLL['DISCIPLINE'][f] - s_top) for f in range(FRAMES)])
bake(cs, 'location', 0, [-((0.05 * T(f)) % 1.6) for f in range(FRAMES)])
LN.show(cs, lambda t: 1.0 if t > T_EXP1 else 0.0)
fog = empty('fog', dr, (0, 0, 0.45))                     # облака, сквозь которые пролезает в таймлапсе
fogm = A('fogm', '#ffffff', 0.55)
def blob(rx, ry, ph, n=56):
    pts = []
    for q in range(n):
        a = 2 * PI * q / n; up = math.sin(a) > 0
        r_ = 1 + (0.13 * math.sin(5 * a + ph) + 0.06 * math.sin(9 * a + 2 * ph) if up else 0.0)
        pts.append((rx * r_ * math.cos(a), ry * r_ * math.sin(a) * (1.0 if up else 0.4)))
    return pts
for k in range(7):
    side = -1 if k % 2 == 0 else 1
    g = empty(f'fog{k}', fog, (XC + side * (0.9 + 0.5 * (k % 3)), 0, 0.001 * k))
    poly(f'fogc{k}', blob(1.5 + 0.3 * (k % 2), 0.55, k * 1.3), fogm, 0.0, g)
    y0 = 5.2 + 1.9 * k
    bake(g, 'location', 1, [y0 - 15.5 * max(0.0, min(1.0, (T(f) - TL0) / (TL1 - TL0))) for f in range(FRAMES)])
LN.show(fog, lambda t: 1.0 if TL0 < t < TL1 + 0.3 else 0.0)
front = empty('frontcloud', dr, (0, 0, 0.5))
bank('fc', A('fcm', '#ffffff', 0.92), -2.15, 0.22, 0.9, 0.0, front, 0.4, -6.0)
bake(front, 'location', 0, [-((0.08 * T(f)) % 1.8) for f in range(FRAMES)])
LN.show(front, lambda t: ramp(t, T_TOP - 0.2, T_TOP + 0.4))
LN.expand(2, dr, XC, T_EXP0, T_EXP1, None, S=2.2, yto=-1.0, z=3.8, z0=ZL[2])
bake(bpy.data.objects['sep2'], 'scale', 1, [1.0 if T(f) < T_EXP0 + 0.1 else 0.0 for f in range(FRAMES)])
EV += [[T_TOP, 'summit', 'DISCIPLINE'], [T_TOP + 1.15, 'win', 'DISCIPLINE']]

# ---------------- статусы, затемнение, маска под нижней полосой
TAGS = {'MOTIVATION': f'ПОСМОТРЕЛ ВНИЗ\nНА {meters("MOTIVATION", int(T_LOOK * FPS))} М', 'EGO': 'СЕТИ НЕТ —\nСМЫСЛА НЕТ',
        'OBSESSION': f'СОРВАЛСЯ\nНА {meters("OBSESSION", int(T_MISS * FPS) - 12)} М'}
for i, cname in enumerate(C.LANES):
    if cname == 'DISCIPLINE': LN.dim_keys(i, None); continue
    LN.tag(i, cname, lanes[cname]['root'], TAGS[cname], QUIT[cname] + 0.3, 0.55, pos=(-3.55, -0.5))
    LN.dim_keys(i, QUIT[cname] + 0.3, ret=None)
poly('mask_bottom', [(-8, -5.64), (8, -5.64), (8, -12), (-8, -12)], E('#0b0910'), 3.77)

# ---------------- текст
H0 = PY['DISCIPLINE'][0]
def altD(t):
    f = min(FRAMES - 1, int(t * FPS)); v = 25 * (PY['DISCIPLINE'][f] - H0)
    v0 = 25 * (PY['DISCIPLINE'][int(TL0 * FPS)] - H0)
    if t >= TL0: v = lerp(v0, 1000, ramp(t, TL0, T_TOP))
    return int(round(v / 5) * 5)
lab, val = LN.counter('ВЫСОТА', '0 М', beat=T_TOP, lab_col='#ffffff', lab_outline=0.03)
lab.location.z = val.location.z = 4.6
LN.hook('КТО ДОЛЕЗЕТ\nДО ВЕРШИНЫ?'); LN.start()
LN.final('fin1', 'НА ВЕРШИНУ\nНЕ ЗАПРЫГНУТЬ.', 4.45, 0.84, '#ffffff', 26.6, z=5.0)
LN.final('fin2', 'ТОЛЬКО ЗАЦЕП\nЗА ЗАЦЕПОМ.', 2.55, 0.9, '#ffd23a', 27.8, 0.06, z=5.0)
EV += [[1.93, 'start', ''], [T_EXP0, 'whoosh', ''], [T_EXP1, 'boom', ''], [TL0, 'fast', ''], [26.6, 'hit', ''], [27.8, 'hit2', '']]

# ---------------- свет, камера
light.apply(); light.sky_bodies(list(lanes.values()))
camera.build(punches=[(2.0, 0.5), (T_CATCH, 0.4), (T_EXP1, 0.45), (T_TOP, 0.5), (27.8, 0.35)])
json.dump({'events': sorted(EV), 'quit': QUIT}, open(os.path.join(HERE, 'events.json'), 'w'), ensure_ascii=False)
if '--save' in argv: bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, 'vershina.blend'))
def before(f):
    t = T(f); TY.set_body(val, f'{altD(t):,} М'.replace(',', ' ')); TY.set_body(lab, 'ВЕРШИНА' if t > T_TOP else 'ВЫСОТА')
spec = arg('--frames')
if spec:
    fl = list(range(*[int(v) + k for k, v in enumerate(spec.split('-'))])) if '-' in spec and ',' not in spec else [int(x) for x in spec.split(',')]
    rendering.render_frames(fl, os.path.join(HERE, arg('--out', 'frames')), before)
print('OK', {k: round(v, 2) for k, v in QUIT.items()}, 'YT', round(YT, 2), 'tags', TAGS)
