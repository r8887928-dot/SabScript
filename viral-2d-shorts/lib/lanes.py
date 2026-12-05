# Каркас «4 полосы»: корни полос, разделители и затемнение, подписи, статусы выбывших, выезд полосы на весь экран,
# счётчик сверху, крючок, «СТАРТ!», финальные надписи. Общий для всех роликов навыка.
import math, bpy
from scene_setup import emis, key_alpha, poly, empty, bake, circle_pts, rrect, FPS, FRAMES
from solver import sm, lerp, ramp, bump
import typography as TY

LANES = [('MOTIVATION', 4.2), ('EGO', 1.4), ('DISCIPLINE', -1.4), ('OBSESSION', -4.2)]
COL = {'MOTIVATION': '#3BA7FF', 'EGO': '#8E4DFF', 'DISCIPLINE': '#FFC21A', 'OBSESSION': '#FF3B3B'}
LANE_H = 2.8


def T(f): return f / FPS


def background():
    poly('bg', [(-8, 11), (8, 11), (8, -11), (-8, -11)], emis('c_#0b0910', '#0b0910'), -2.0)


def root(idx, yc): return empty(f'lane{idx}', None, (0, yc, 0))


def frame(idx, r):
    """разделитель снизу и затемнение полосы"""
    poly(f'sep{idx}', [(-15, -1.4), (15, -1.4), (15, -1.44), (-15, -1.44)], emis('sep', '#0e0b12'), 0.06, r)
    return poly(f'dim{idx}', [(-15, 1.4), (15, 1.4), (15, -1.44), (-15, -1.44)], emis(f'dim{idx}', '#05040a', alpha=True), 0.9, r)


def label(idx, cname, r): return TY.lane_label(idx, cname, COL[cname], r)


def pop(ob, t, dur=0.3, out=None, k=0.1):
    """появление с лёгким перелётом; out=(t0, t1) — исчезновение"""
    v = []
    for f in range(FRAMES):
        u = (T(f) - t) / dur; s = sm(u) * (1 + k * math.sin(min(1, max(0, u)) * math.pi))
        if out: s *= 1 - ramp(T(f), out[0], out[1])
        v.append(s)
    bake(ob, 'scale', 0, v); bake(ob, 'scale', 1, v)


def show(ob, fn):
    v = [fn(T(f)) for f in range(FRAMES)]; bake(ob, 'scale', 0, v); bake(ob, 'scale', 1, v)


def tag(idx, cname, r, text, t, size=0.6, col=None, pos=(-2.75, -0.3), hide=(20.5, 21.0)):
    ob = TY.text(f'tag_{cname}', text, size, col or ('#ff6b6b' if cname == 'OBSESSION' else '#ffd23a'), r, pos, 1.0)
    pop(ob, t, 0.25, hide, 0.12); return ob


def dim_keys(idx, t_quit, black=(20.5, 21.2), ret=(25.9, 26.7)):
    m = emis(f'dim{idx}', '#05040a', alpha=True)
    if t_quit is None: key_alpha(m, [(0, 0), (30, 0)]); return
    keys = [(0, 0), (t_quit, 0), (t_quit + 0.6, 0.45), (black[0], 0.45), (black[1], 1.0)]
    keys += [(ret[0], 1.0), (ret[1], 0.0), (30, 0.0)] if ret else [(30, 1.0)]
    key_alpha(m, keys)


def expand(idx, r, cx, t0, t1, ret=None, S=2.3, yc=-1.4, yto=0.0, z=3.0, z0=0.0):
    """полоса idx выезжает на весь экран (центр по x = cx в координатах полосы) и, если ret, возвращается"""
    sc_v, y_v, z_v, x_v = [], [], [], []
    for f in range(FRAMES):
        t = T(f); u = sm((t - t0) / (t1 - t0))
        if ret: u *= 1 - sm((t - ret[0]) / (ret[1] - ret[0]))
        s = lerp(1, S, u); sc_v.append(s); y_v.append(lerp(yc, yto, u)); x_v.append(-cx * s * u)
        z_v.append(z if t0 < t and (not ret or t < ret[1] + 0.05) else z0)
    bake(r, 'scale', 0, sc_v); bake(r, 'scale', 1, sc_v); bake(r, 'location', 0, x_v); bake(r, 'location', 1, y_v); bake(r, 'location', 2, z_v, interp=0)
    lab = bpy.data.objects[f'label{idx}']
    show(lab, lambda t: 1 - (bump(t, t0, t0 + 0.4, ret[1] - 0.2, ret[1] + 0.2) if ret else ramp(t, t0, t0 + 0.4)))
    for i in range(4):
        sep = bpy.data.objects[f'sep{i}']
        v = [1.0 if i == idx else 1 - (bump(T(f), t0, t0 + 0.6, ret[0], ret[1]) if ret else ramp(T(f), t0, t0 + 0.6)) for f in range(FRAMES)]
        bake(sep, 'scale', 1, v)


def counter(label_text, value_text, out=None, beat=None, lab_col='#9aa3b5', lab_outline=0):
    lab = TY.text('dist_label', label_text, 0.6, lab_col, None, (0, 6.82), 2.5, outline=lab_outline)
    val = TY.text('counter', value_text, 1.0, '#ffffff', None, (0, 6.08), 2.5)
    def fn(t):
        s = 1.0
        if beat: s += 0.18 * bump(t, beat, beat + 0.08, beat + 0.2, beat + 0.45)
        if out: s *= 1 - ramp(t, out[0], out[1])
        return s
    show(lab, fn); show(val, fn)
    return lab, val


def hook(text, t_out=1.93, size=0.92, w=8.2):
    bg = poly('hook_bg', rrect(w, 2.3, 0.4, 0, 0), emis('c_#0b0910', '#0b0910'), 4.0)
    tx = TY.text('hook', text, size, '#ffffff', None, (0, 0.02), 4.1)
    for o in (bg, tx): show(o, lambda t: 1 - ramp(t, t_out - 0.23, t_out))


def start(text='СТАРТ!', t=1.93, size=1.6):
    go = TY.text('go', text, size, '#ffd23a', None, (0, 0), 4.2, outline=0.07)
    show(go, lambda u: bump(u, t, t + 0.1, t + 0.62, t + 0.82) * (1 + 0.15 * (1 - ramp(u, t, t + 0.37))))


def final(name, text, y, size, col, t, outline=0.045, x=0.0, z=4.0):
    ob = TY.text(name, text, size, col, None, (x, y), z, outline=outline); pop(ob, t, 0.3); return ob
