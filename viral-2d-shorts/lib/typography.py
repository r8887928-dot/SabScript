# Надписи: имена с цветными индикаторами, статусы, счётчик дистанции, заголовки. Жирный Inter + тёмная обводка.
import bpy
from scene_setup import emis, poly, circle_pts, rrect, empty

FONT_PATH = '/usr/share/fonts/opentype/inter/InterDisplay-Black.otf'
_font = None


def font():
    global _font
    if _font is None: _font = bpy.data.fonts.load(FONT_PATH)
    return _font


def text(name, body, size, col, parent=None, loc=(0, 0), z=0.5, align='CENTER', outline=0.045, ocol='#0b0910'):
    """текст + обводка (тот же текст с утолщением offset позади)"""
    holder = empty(name, parent, (loc[0], loc[1], z))
    objs = []
    for i, (c, off, dz) in enumerate(((ocol, outline, 0.0), (col, 0.0, 0.002))):
        if i == 0 and outline <= 0: continue
        cu = bpy.data.curves.new(f'{name}_cu{i}', 'FONT'); cu.body = body; cu.font = font(); cu.size = size
        cu.align_x = align; cu.align_y = 'CENTER'; cu.offset = off; cu.resolution_u = 6
        ob = bpy.data.objects.new(f'{name}_t{i}', cu); bpy.context.scene.collection.objects.link(ob)
        ob.parent = holder; ob.location = (0, 0, dz); ob.data.materials.append(emis('c_' + c, c)); objs.append(ob)
    holder['texts'] = [o.name for o in objs]
    return holder


def set_body(holder, body):
    for n in holder['texts']: bpy.data.objects[n].data.body = body


def lane_label(idx, cname, col, lane_root):
    """имя персонажа: буквы ≥48 px (размер 0.66 ед. при 100 px/ед.)"""
    g = empty(f'label{idx}', lane_root, (-4.95, 0.98, 0.6))
    wbg = 0.44 * len(cname) + 0.75
    poly(f'labelbg{idx}', rrect(wbg, 0.74, 0.22, wbg / 2 - 0.2, 0), emis('c_#0b0910', '#0b0910'), 0.0, g)
    poly(f'labeldot{idx}', circle_pts(0.15, 24), emis('c_' + col, col), 0.003, g, (0.1, 0))
    text(f'labeltx{idx}', cname, 0.66, '#ffffff', g, (0.36, 0.0), 0.004, align='LEFT', outline=0)
    return g
