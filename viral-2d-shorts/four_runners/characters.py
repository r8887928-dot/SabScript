# Риги персонажей: иерархия таз → корпус → голова/руки; таз → бедро → голень → стопа.
# Каждая часть — заливка + контур (тушь) чуть больше, позади. Пропорции — константы, общие для всех.
import math
from scene_setup import emis, poly, capsule, circle_pts, rrect, empty

INK = '#17121c'
OUT = 0.024          # толщина контура
L_THIGH, L_SHIN = 0.47, 0.45
W_THIGH, W_SHIN = 0.16, 0.13
L_TORSO, W_TORSO = 0.58, 0.32
L_UARM, L_FARM = 0.30, 0.28
W_UARM, W_FARM = 0.11, 0.10
R_HEAD = 0.19
ANKLE_H = 0.05       # лодыжка над землёй, когда стопа стоит

PALETTES = {
    'MOTIVATION': dict(shirt='#3BA7FF', shirt2='#2a7fd0', shorts='#1E4F99', shorts2='#173d77', shoe='#FFFFFF', shoe2='#d6dbe4', skin='#F2C29B', skin2='#d9a77f', hair='#3b2a20', accent='#FFE14A'),
    'EGO': dict(shirt='#8E4DFF', shirt2='#6d36cc', shorts='#3B1E73', shorts2='#2c1656', shoe='#FFD23A', shoe2='#d9ad1d', skin='#E8B48C', skin2='#cc9670', hair='#1d1420', accent='#FFD23A'),
    'DISCIPLINE': dict(shirt='#FFC21A', shirt2='#d99e05', shorts='#3d4a6b', shorts2='#2f3954', shoe='#FF8A00', shoe2='#d06d00', skin='#C98E66', skin2='#ad7552', hair='#141014', accent='#2B2B33'),
    'OBSESSION': dict(shirt='#FF3B3B', shirt2='#cc2424', shorts='#5A0E14', shorts2='#43090e', shoe='#18181b', shoe2='#0d0d0f', skin='#F0BE98', skin2='#d4a27c', hair='#26150f', accent='#B3121B'),
}


def part(name, ptsfn, col, z, parent, loc=(0, 0), ink=True):
    """заливка + контур; ptsfn(grow) -> точки"""
    fill = poly(name, ptsfn(0), emis('c_' + col, col), z, parent, loc)
    if ink:   # контур — дочерний объект самой детали: поворачивается вместе с ней
        poly(name + '_ink', ptsfn(OUT), emis('c_' + INK, INK), -0.004, fill, (0, 0))
    return fill


def build(cname, anchor, zbase):
    """anchor — пустышка точки бегуна на дорожке (уровень земли). Возвращает словарь суставов."""
    p = PALETTES[cname]; R = {}
    pelvis = empty(cname + '_pelvis', anchor, (0, 0.9, zbase)); R['pelvis'] = pelvis
    # --- ноги: дальняя (B, темнее, позади) и ближняя (A)
    for side, zoff, dark in (('B', 0.00, True), ('A', 0.12, False)):
        sh, sk, so = (p['shorts2'], p['skin2'], p['shoe2']) if dark else (p['shorts'], p['skin'], p['shoe'])
        th = part(f'{cname}_thigh{side}', lambda g: capsule(L_THIGH + g, W_THIGH + 2 * g), sk, zoff + 0.01, pelvis)
        part(f'{cname}_shortleg{side}', lambda g: capsule(0.07 + g, W_THIGH + 0.035 + 2 * g), sh, 0.004, th)
        shn = part(f'{cname}_shin{side}', lambda g: capsule(L_SHIN + g, W_SHIN + 2 * g), sk, zoff + 0.006, th, (0, -L_THIGH))
        ft = part(f'{cname}_foot{side}', lambda g: rrect(0.27 + 2 * g, 0.1 + 2 * g, 0.045 + g, 0.07, -0.01), so, zoff + 0.012, shn, (0, -L_SHIN))
        sole = poly(f'{cname}_sole{side}', rrect(0.27, 0.035, 0.015, 0.07, -0.045), emis('c_#f2f2f2' if not dark else 'c_#bfc3c9', '#f2f2f2' if not dark else '#bfc3c9'), 0.0005, ft)
        R['thigh' + side], R['shin' + side], R['foot' + side] = th, shn, ft
    # --- корпус и голова
    torso = part(cname + '_torso', lambda g: capsule(L_TORSO + g, W_TORSO + 2 * g, down=False), p['shirt'], 0.06, pelvis); R['torso'] = torso
    part(cname + '_shorts', lambda g: capsule(0.12 + g, W_TORSO + 0.02 + 2 * g, down=False), p['shorts'], 0.065, pelvis, (0, -0.06))
    head = empty(cname + '_head', torso, (0.02, L_TORSO + 0.17, 0.0)); R['head'] = head
    part(cname + '_neck', lambda g: rrect(0.1 + 2 * g, 0.16 + 2 * g, 0.04 + g, 0, -0.12), p['skin'], 0.055, head)
    part(cname + '_face', lambda g: circle_pts(R_HEAD + g, 40), p['skin'], 0.07, head)
    poly(cname + '_hair', [(math.cos(a) * R_HEAD * 1.02 - 0.015, math.sin(a) * R_HEAD * 1.02 + 0.005) for a in [math.pi * (0.05 + 0.95 * i / 24) for i in range(25)]] + [(-R_HEAD * 0.95, -0.02)], emis('c_' + p['hair'], p['hair']), 0.074, head)
    poly(cname + '_eye', circle_pts(0.028, 16, 0.105, 0.02), emis('c_' + INK, INK), 0.076, head)
    poly(cname + '_ear', circle_pts(0.04, 16, -0.03, -0.01), emis('c_' + p['skin2'], p['skin2']), 0.075, head)
    poly(cname + '_mouth', rrect(0.05, 0.014, 0.006, 0.13, -0.08), emis('c_' + INK, INK), 0.076, head)
    # --- атрибуты
    if cname == 'EGO':
        crown = [(-0.14, 0.0), (0.14, 0.0), (0.16, 0.16), (0.08, 0.08), (0.0, 0.2), (-0.08, 0.08), (-0.16, 0.16)]
        R['crown'] = part(cname + '_crown', lambda g: [(x * (1 + g * 6), y * (1 + g * 4) - g) for x, y in crown], p['accent'], 0.078, head, (-0.01, R_HEAD * 0.82))
    elif cname == 'MOTIVATION':
        bolt = [(0.03, 0.17), (-0.06, 0.0), (0.0, 0.0), (-0.04, -0.15), (0.07, 0.04), (0.01, 0.04), (0.05, 0.17)]
        poly(cname + '_bolt', bolt, emis('c_' + p['accent'], p['accent']), 0.07, torso, (0.03, 0.32))
    elif cname == 'DISCIPLINE':
        poly(cname + '_band', rrect(0.4, 0.06, 0.02, -0.005, 0.07), emis('c_#2B2B33', '#2B2B33'), 0.077, head)
        poly(cname + '_num', rrect(0.18, 0.14, 0.02, 0.04, 0.3), emis('c_#ffffff', '#ffffff'), 0.07, torso)
    elif cname == 'OBSESSION':
        poly(cname + '_band', rrect(0.4, 0.06, 0.02, -0.005, 0.07), emis('c_' + p['accent'], p['accent']), 0.077, head)
        R['tail'] = poly(cname + '_tail', [(0, 0.02), (-0.28, 0.05), (-0.26, -0.03), (0, -0.02)], emis('c_' + p['accent'], p['accent']), -0.03, head, (-0.18, 0.07))
    # --- руки: дальняя позади корпуса, ближняя спереди
    for side, z, dark in (('B', -0.02, True), ('A', 0.1, False)):
        sh, sk = (p['shirt2'], p['skin2']) if dark else (p['shirt'], p['skin'])
        ua = part(f'{cname}_uarm{side}', lambda g: capsule(L_UARM + g, W_UARM + 2 * g), sh, z, torso, (0, L_TORSO - 0.08))
        fa = part(f'{cname}_farm{side}', lambda g: capsule(L_FARM + g, W_FARM + 2 * g), sk, -0.003 if side == 'B' else 0.004, ua, (0, -L_UARM))
        poly(f'{cname}_hand{side}', circle_pts(0.065, 20, 0, -L_FARM), emis('c_' + sk, sk), 0.002, fa)
        R['uarm' + side], R['farm' + side] = ua, fa
    return R


def shadow(name, parent, z):
    return poly(name, circle_pts(0.42, 36, 0, 0, 1, 0.14), emis('c_shadow', '#000000', alpha=True), z, parent)
