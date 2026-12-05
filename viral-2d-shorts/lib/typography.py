# Надписи: имена с цветными индикаторами, статусы, счётчик дистанции, заголовки. Жирный Inter + тёмная обводка.
# Каждая надпись — PNG (text_png.py: FreeType через PIL) на плоскости. Кривые-тексты Blender заливают наложенные контуры
# шрифта по чёт-нечет: внутри цифр 1, 2, 4, 7 появлялись щели и «шипы» обводки, заметные на светлом фоне.
import bpy, os, json, hashlib, shutil, subprocess
from scene_setup import emis, poly, circle_pts, rrect, empty

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, '.txtcache')
P = 200                       # пикселей PNG на единицу сцены — как в text_png.py
PY = shutil.which('python3') or '/usr/bin/python3'


def _png(body, spec):
    key = hashlib.md5(json.dumps([body] + spec, ensure_ascii=False).encode()).hexdigest()
    png = os.path.join(CACHE, key + '.png'); meta = png[:-4] + '.json'
    if not (os.path.exists(meta) and os.path.exists(png)):
        os.makedirs(CACHE, exist_ok=True)
        subprocess.run([PY, os.path.join(HERE, 'text_png.py'), png, json.dumps([body] + spec, ensure_ascii=False)], check=True)
    return png, json.load(open(meta))


def _fit(ob, meta):
    """плоскость 1×1 → размер картинки; точка начала текста (ox, oy) — в начале координат держателя"""
    w, h = meta['w'] / P, meta['h'] / P
    ob.scale = (w, h, 1.0); ob.location.x = w / 2 - meta['ox'] / P; ob.location.y = meta['oy'] / P - h / 2


def text(name, body, size, col, parent=None, loc=(0, 0), z=0.5, align='CENTER', outline=0.045, ocol='#0b0910'):
    """текст с обводкой (обводка рисуется в той же картинке под заливкой)"""
    holder = empty(name, parent, (loc[0], loc[1], z))
    spec = [size, col, outline, ocol, align]; png, meta = _png(body, spec)
    me = bpy.data.meshes.new(name + '_me')
    me.from_pydata([(-0.5, -0.5, 0), (0.5, -0.5, 0), (0.5, 0.5, 0), (-0.5, 0.5, 0)], [], [(0, 1, 2, 3)])
    uv = me.uv_layers.new()
    for i, c in enumerate([(0, 0), (1, 0), (1, 1), (0, 1)]): uv.data[i].uv = c
    img = bpy.data.images.load(png, check_existing=False); img.name = name + '_img'; img.alpha_mode = 'STRAIGHT'
    m = bpy.data.materials.new(name + '_m'); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial'); tx = nt.nodes.new('ShaderNodeTexImage'); tx.image = img
    tx.interpolation = 'Linear'; tx.extension = 'CLIP'
    em = nt.nodes.new('ShaderNodeEmission'); tr = nt.nodes.new('ShaderNodeBsdfTransparent'); mx = nt.nodes.new('ShaderNodeMixShader')
    nt.links.new(tx.outputs['Color'], em.inputs['Color']); nt.links.new(tx.outputs['Alpha'], mx.inputs[0])
    nt.links.new(tr.outputs[0], mx.inputs[1]); nt.links.new(em.outputs[0], mx.inputs[2]); nt.links.new(mx.outputs[0], out.inputs[0])
    m.blend_method = 'BLEND'; me.materials.append(m)
    ob = bpy.data.objects.new(name + '_t', me); bpy.context.scene.collection.objects.link(ob); ob.parent = holder
    _fit(ob, meta)
    holder['texts'] = [ob.name]; holder['spec'] = json.dumps(spec); holder['img'] = img.name
    return holder


def set_body(holder, body):
    png, meta = _png(body, json.loads(holder['spec']))
    img = bpy.data.images[holder['img']]
    if bpy.path.abspath(img.filepath) != png: img.filepath = png; img.reload()
    _fit(bpy.data.objects[holder['texts'][0]], meta)


def lane_label(idx, cname, col, lane_root):
    """имя персонажа: буквы ≥48 px (размер 0.66 ед. при 100 px/ед.)"""
    g = empty(f'label{idx}', lane_root, (-4.95, 0.98, 0.6))
    wbg = 0.44 * len(cname) + 0.75
    poly(f'labelbg{idx}', rrect(wbg, 0.74, 0.22, wbg / 2 - 0.2, 0), emis('c_#0b0910', '#0b0910'), 0.0, g)
    poly(f'labeldot{idx}', circle_pts(0.15, 24), emis('c_' + col, col), 0.003, g, (0.1, 0))
    text(f'labeltx{idx}', cname, 0.66, '#ffffff', g, (0.36, 0.0), 0.004, align='LEFT', outline=0)
    return g
