# Шоссейный велосипед в профиль (смотрит вправо). Начало координат — земля под кареткой.
# Колёса крутятся (спицы), шатуны с педалями крутятся вокруг каретки, цепь — две прямые от звезды к кассете.
import math
from scene_setup import emis, poly, circle_pts, rrect, empty, bake, FRAMES

INK = '#17121c'
R_W = 0.36                                  # радиус колеса
REAR, FRONT, BB = (-0.53, R_W), (0.54, R_W), (0.0, 0.30)
SEAT, HOODS = (-0.2, 0.94), (0.43, 1.03)    # верх седла, руки на рычагах
L_CRANK = 0.17


def seg_pts(p0, p1, w):
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]; L = math.hypot(dx, dy) or 1e-6; nx, ny = -dy / L * w / 2, dx / L * w / 2
    return [(p0[0] + nx, p0[1] + ny), (p1[0] + nx, p1[1] + ny), (p1[0] - nx, p1[1] - ny), (p0[0] - nx, p0[1] - ny)]


def ring_pts(ro, ri, n=40, cx=0.0, cy=0.0):
    out = [(cx + ro * math.cos(2 * math.pi * i / n), cy + ro * math.sin(2 * math.pi * i / n)) for i in range(n + 1)]
    inn = [(cx + ri * math.cos(2 * math.pi * i / n), cy + ri * math.sin(2 * math.pi * i / n)) for i in range(n, -1, -1)]
    return out + inn


def seg(name, p0, p1, w, col, z, parent, ink=True):
    ob = poly(name, seg_pts(p0, p1, w), emis('c_' + col, col), z, parent)
    if ink: poly(name + '_ink', seg_pts(p0, p1, w + 0.03), emis('c_' + INK, INK), -0.003, ob)
    return ob


def build(name, parent, frame_col='#e63946', z=0.0, accent='#f2efe8'):
    B = {}
    root = empty(name, parent, (0, 0, z)); B['root'] = root
    body = empty(name + '_body', root, (0, 0, 0)); B['body'] = body
    seat_c = (-0.17, 0.86); head_t, head_b = (0.40, 0.89), (0.37, 0.73)
    for k, wc in (('rear', REAR), ('front', FRONT)):
        w = empty(f'{name}_{k}', body, (wc[0], wc[1], -0.02)); B[k] = w
        poly(f'{name}_{k}_tire', ring_pts(R_W, R_W - 0.045), emis('c_#1d1d22', '#1d1d22'), 0.0, w)
        poly(f'{name}_{k}_rim', ring_pts(R_W - 0.045, R_W - 0.07), emis('c_#b9bec8', '#b9bec8'), 0.001, w)
        sp = empty(f'{name}_{k}_sp', w, (0, 0, 0.002)); B[k + '_sp'] = sp
        for j in range(8):
            a = math.pi * j / 8; c, s = math.cos(a), math.sin(a)
            poly(f'{name}_{k}_s{j}', seg_pts((-c * (R_W - 0.06), -s * (R_W - 0.06)), (c * (R_W - 0.06), s * (R_W - 0.06)), 0.012), emis('c_#d6d9df', '#d6d9df'), 0.0, sp)
        poly(f'{name}_{k}_hub', circle_pts(0.035, 16), emis('c_#8a8f99', '#8a8f99'), 0.003, w)
    # дальний шатун (за рамой)
    cf = empty(name + '_crankB', body, (BB[0], BB[1], -0.01)); B['crankB'] = cf
    poly(name + '_crankB_a', seg_pts((0, 0), (L_CRANK, 0), 0.035), emis('c_#4a4e58', '#4a4e58'), 0.0, cf)
    pB = poly(name + '_pedalB', rrect(0.1, 0.03, 0.01), emis('c_#2a2c33', '#2a2c33'), 0.001, cf, (L_CRANK, 0)); B['pedalB'] = pB
    # цепь
    B['chain'] = empty(name + '_chain', body, (0, 0, 0.001))
    poly(name + '_ch1', seg_pts((BB[0], BB[1] + 0.1), (REAR[0], REAR[1] + 0.05), 0.016), emis('c_#3b3e46', '#3b3e46'), 0.0, B['chain'])
    poly(name + '_ch2', seg_pts((BB[0], BB[1] - 0.1), (REAR[0], REAR[1] - 0.05), 0.016), emis('c_#3b3e46', '#3b3e46'), 0.0, B['chain'])
    poly(name + '_cog', circle_pts(0.055, 18, REAR[0], REAR[1]), emis('c_#6d727c', '#6d727c'), 0.004, body)
    # рама
    for k, (a, b, w) in enumerate([(BB, seat_c, 0.05), (seat_c, head_t, 0.045), (BB, head_b, 0.055), (BB, REAR, 0.035), (seat_c, REAR, 0.03),
                                   (head_b, FRONT, 0.04), (head_t, head_b, 0.06)]):
        seg(f'{name}_tube{k}', a, b, w, frame_col, 0.01 + 0.0005 * k, body)
    seg(name + '_post', seat_c, (SEAT[0] + 0.01, SEAT[1] - 0.03), 0.03, '#2a2c33', 0.008, body)
    poly(name + '_saddle', [(-0.33, 0.95), (-0.07, 0.95), (-0.04, 0.93), (-0.3, 0.91)], emis('c_#1d1d22', '#1d1d22'), 0.02, body)
    seg(name + '_stem', head_t, (0.47, 0.95), 0.03, '#2a2c33', 0.02, body)
    poly(name + '_bar', [(0.45, 0.97), (0.5, 0.97), (0.53, 0.9), (0.5, 0.82), (0.46, 0.83), (0.48, 0.9)], emis('c_#1d1d22', '#1d1d22'), 0.021, body)
    poly(name + '_hood', rrect(0.06, 0.07, 0.02, HOODS[0] + 0.03, HOODS[1] - 0.06), emis('c_#2a2c33', '#2a2c33'), 0.022, body)
    poly(name + '_ring', circle_pts(0.1, 24, BB[0], BB[1]), emis('c_#9aa0aa', '#9aa0aa'), 0.025, body)
    poly(name + '_ring_ink', circle_pts(0.115, 24, BB[0], BB[1]), emis('c_' + INK, INK), 0.024, body)
    # ближний шатун (перед рамой)
    cn = empty(name + '_crankA', body, (BB[0], BB[1], 0.03)); B['crankA'] = cn
    poly(name + '_crankA_a', seg_pts((0, 0), (L_CRANK, 0), 0.04), emis('c_#c9ced6', '#c9ced6'), 0.0, cn)
    poly(name + '_crankA_ink', seg_pts((0, 0), (L_CRANK, 0), 0.065), emis('c_' + INK, INK), -0.001, cn)
    B['pedalA'] = poly(name + '_pedalA', rrect(0.11, 0.035, 0.01), emis('c_#2a2c33', '#2a2c33'), 0.001, cn, (L_CRANK, 0))
    poly(name + '_bb', circle_pts(0.03, 12, BB[0], BB[1]), emis('c_#2a2c33', '#2a2c33'), 0.032, body)
    return B


def pedals(theta):
    """положения педалей (ближняя A, дальняя B) при угле шатуна theta"""
    c, s = math.cos(theta), math.sin(theta)
    return (BB[0] + L_CRANK * c, BB[1] + L_CRANK * s), (BB[0] - L_CRANK * c, BB[1] - L_CRANK * s)


def bake_bike(B, theta, dist):
    """theta — угол шатуна (рад) по кадрам, dist — пройденный путь (для колёс)"""
    bake(B['crankA'], 'rotation_euler', 2, theta)
    bake(B['crankB'], 'rotation_euler', 2, [t + math.pi for t in theta])
    for p, th in ((B['pedalA'], theta), (B['pedalB'], [t + math.pi for t in theta])):
        bake(p, 'rotation_euler', 2, [-t for t in th])           # педаль остаётся горизонтальной
    for k in ('rear', 'front'): bake(B[k + '_sp'], 'rotation_euler', 2, [-d / R_W for d in dist])
