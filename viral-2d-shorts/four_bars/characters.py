# Риги персонажей, вид спереди: таз → корпус → голова / плечо → предплечье → кисть; таз → бедро → голень → стопа.
# Каждая деталь — заливка + контур (тушь) чуть больше, позади; контур — дочерний объект детали, вращается вместе с ней.
# Пропорции — общие константы (1 ед. = 100 px), по ходу ролика не меняются.
import math
from scene_setup import emis, poly, capsule, circle_pts, rrect, empty

INK = '#17121c'
OUT = 0.024
L_THIGH, L_SHIN = 0.47, 0.45
W_THIGH, W_SHIN = 0.16, 0.13
L_TORSO, W_TORSO = 0.58, 0.40
L_UARM, L_FARM = 0.30, 0.28
W_UARM, W_FARM = 0.11, 0.10
R_HEAD = 0.19
ANKLE_H = 0.06          # лодыжка над землёй, когда стоит
SHOULDER = (0.17, L_TORSO - 0.07)   # плечевой сустав в координатах корпуса (±x)
HIP = (0.105, -0.04)                # тазобедренный сустав в координатах таза (±x)
HEAD_Y = L_TORSO + 0.17

PALETTES = {
    'MOTIVATION': dict(shirt='#3BA7FF', shirt2='#2a7fd0', shorts='#1E4F99', shoe='#FFFFFF', skin='#F2C29B', skin2='#d9a77f', hair='#3b2a20', accent='#FFE14A'),
    'EGO': dict(shirt='#8E4DFF', shirt2='#6d36cc', shorts='#3B1E73', shoe='#FFD23A', skin='#E8B48C', skin2='#cc9670', hair='#1d1420', accent='#FFD23A'),
    'DISCIPLINE': dict(shirt='#FFC21A', shirt2='#d99e05', shorts='#3D4A6B', shoe='#FF8A00', skin='#C98E66', skin2='#ad7552', hair='#141014', accent='#2B2B33'),
    'OBSESSION': dict(shirt='#FF3B3B', shirt2='#cc2424', shorts='#5A0E14', shoe='#18181b', skin='#F0BE98', skin2='#d4a27c', hair='#26150f', accent='#B3121B'),
}
CROWN = [(-0.14, 0.0), (0.14, 0.0), (0.16, 0.16), (0.08, 0.08), (0.0, 0.2), (-0.08, 0.08), (-0.16, 0.16)]


def part(name, ptsfn, col, z, parent, loc=(0, 0), ink=True):
    fill = poly(name, ptsfn(0), emis('c_' + col, col), z, parent, loc)
    if ink:
        poly(name + '_ink', ptsfn(OUT), emis('c_' + INK, INK), -0.004, fill, (0, 0))
    return fill


def build(cname, anchor):
    """anchor — пустышка в точке земли под серединой перекладины. Возвращает словарь суставов и деталей лица."""
    p = PALETTES[cname]; R = {}
    pelvis = empty(cname + '_pelvis', anchor, (0, 1.2, 0.0)); R['pelvis'] = pelvis
    # --- ноги (A — справа на экране, B — слева)
    for side, sx in (('A', 1), ('B', -1)):
        th = part(f'{cname}_thigh{side}', lambda g: capsule(L_THIGH + g, W_THIGH + 2 * g), p['skin'], 0.02, pelvis, (sx * HIP[0], HIP[1]))
        part(f'{cname}_shortleg{side}', lambda g: capsule(0.1 + g, W_THIGH + 0.05 + 2 * g), p['shorts'], 0.006, th)
        shn = part(f'{cname}_shin{side}', lambda g: capsule(L_SHIN + g, W_SHIN + 2 * g), p['skin'], -0.006, th, (0, -L_THIGH))
        ft = part(f'{cname}_foot{side}', lambda g: rrect(0.16 + 2 * g, 0.12 + 2 * g, 0.05 + g, sx * 0.012, -0.02), p['shoe'], 0.004, shn, (0, -L_SHIN))
        poly(f'{cname}_sole{side}', rrect(0.16, 0.03, 0.012, sx * 0.012, -0.068), emis('c_#e9e9ee', '#e9e9ee'), 0.001, ft)
        R['thigh' + side], R['shin' + side], R['foot' + side] = th, shn, ft
    # --- корпус, шорты
    torso = part(cname + '_torso', lambda g: capsule(L_TORSO + g, W_TORSO + 2 * g, down=False), p['shirt'], 0.05, pelvis); R['torso'] = torso
    poly(cname + '_collar', rrect(0.13, 0.05, 0.02, 0, L_TORSO + 0.13), emis('c_' + p['shirt2'], p['shirt2']), 0.001, torso)
    part(cname + '_shorts', lambda g: rrect(W_TORSO + 0.04 + 2 * g, 0.26 + 2 * g, 0.08 + g, 0, -0.03), p['shorts'], 0.07, pelvis)
    poly(cname + '_waist', rrect(W_TORSO + 0.04, 0.035, 0.015, 0, 0.085), emis('c_' + p['shirt2'], p['shirt2']), 0.071, pelvis)
    # --- голова
    head = empty(cname + '_head', torso, (0, HEAD_Y, 0.07)); R['head'] = head
    part(cname + '_neck', lambda g: rrect(0.12 + 2 * g, 0.2 + 2 * g, 0.05 + g, 0, -0.17), p['skin2'], -0.01, head)
    for sx in (1, -1):
        part(f'{cname}_ear{sx}', lambda g: circle_pts(0.045 + g, 16), p['skin2'], -0.003, head, (sx * R_HEAD * 0.98, -0.015))
    part(cname + '_face', lambda g: circle_pts(R_HEAD + g, 44), p['skin'], 0.0, head)
    hair = [(math.cos(a) * R_HEAD * 1.04, math.sin(a) * R_HEAD * 1.04 + 0.006) for a in [math.pi * i / 24 for i in range(25)]]
    hair += [(-R_HEAD * 0.98, 0.03), (-0.1, 0.075), (0.02, 0.06), (0.12, 0.08), (R_HEAD * 0.98, 0.03)][::-1][::-1]
    poly(cname + '_hair', hair, emis('c_' + p['hair'], p['hair']), 0.004, head)
    look = empty(cname + '_look', head, (0, 0, 0.006)); R['look'] = look
    R['eyes'] = []
    for sx in (1, -1):
        e = poly(f'{cname}_eye{sx}', circle_pts(0.03, 16, 0, 0, 0.85, 1.0), emis('c_' + INK, INK), 0.0, look, (sx * 0.068, -0.005)); R['eyes'].append(e)
        b = poly(f'{cname}_brow{sx}', rrect(0.075, 0.02, 0.009), emis('c_' + p['hair'], p['hair']), 0.001, look, (sx * 0.07, 0.058)); R['brow' + ('A' if sx > 0 else 'B')] = b
    R['mouth'] = poly(cname + '_mouth', rrect(0.075, 0.022, 0.01), emis('c_#5a1a22', '#5a1a22'), 0.0, look, (0, -0.088))
    poly(cname + '_nose', circle_pts(0.018, 12, 0, 0, 1, 0.8), emis('c_' + p['skin2'], p['skin2']), 0.0005, look, (0, -0.035))
    # --- атрибуты
    if cname == 'EGO':
        R['crown'] = part(cname + '_crown', lambda g: [(x * (1 + g * 6), y * (1 + g * 4) - g) for x, y in CROWN], p['accent'], 0.012, head, (0, R_HEAD * 0.86))
        for k, (cx, cy) in enumerate([(-0.08, 0.06), (0, 0.075), (0.08, 0.06)]):
            poly(f'{cname}_gem{k}', circle_pts(0.018, 10, cx, cy), emis('c_#ff3b6b', '#ff3b6b'), 0.001, R['crown'])
    elif cname == 'MOTIVATION':
        bolt = [(0.03, 0.17), (-0.06, 0.0), (0.0, 0.0), (-0.04, -0.15), (0.07, 0.04), (0.01, 0.04), (0.05, 0.17)]
        poly(cname + '_bolt', bolt, emis('c_' + p['accent'], p['accent']), 0.002, torso, (0.0, 0.3))
    elif cname == 'DISCIPLINE':
        poly(cname + '_band', rrect(0.4, 0.065, 0.02, 0, 0.1), emis('c_#2B2B33', '#2B2B33'), 0.008, head)
        poly(cname + '_num', rrect(0.2, 0.16, 0.025, 0, 0.27), emis('c_#ffffff', '#ffffff'), 0.002, torso)
        poly(cname + '_num1', [(-0.005, 0.33), (0.025, 0.33), (0.025, 0.21), (-0.005, 0.21), (-0.005, 0.3), (-0.03, 0.29), (-0.03, 0.315)], emis('c_' + INK, INK), 0.003, torso)
    elif cname == 'OBSESSION':
        poly(cname + '_band', rrect(0.41, 0.07, 0.02, 0, 0.1), emis('c_' + p['accent'], p['accent']), 0.008, head)
        R['tail'] = poly(cname + '_tail', [(0, 0.025), (-0.24, 0.0), (-0.22, -0.07), (0, -0.02)], emis('c_' + p['accent'], p['accent']), -0.02, head, (-0.17, 0.1))
    # --- руки: перед корпусом и перекладиной (кисть обхватывает перекладину)
    for side, sx in (('A', 1), ('B', -1)):
        ua = part(f'{cname}_uarm{side}', lambda g: capsule(L_UARM + g, W_UARM + 2 * g), p['shirt'], 0.09, torso, (sx * SHOULDER[0], SHOULDER[1]))
        fa = part(f'{cname}_farm{side}', lambda g: capsule(L_FARM + g, W_FARM + 2 * g), p['skin'], 0.004, ua, (0, -L_UARM))
        hd = part(f'{cname}_hand{side}', lambda g: circle_pts(0.068 + g, 20), p['skin'], 0.012, fa, (0, -L_FARM))
        R['uarm' + side], R['farm' + side], R['hand' + side] = ua, fa, hd
    return R
