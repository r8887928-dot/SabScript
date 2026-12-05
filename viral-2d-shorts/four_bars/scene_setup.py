# Сцена: 1080×1920, 30 к/с, Cycles CPU, плоские эмиссионные материалы. 1 ед. Blender = 100 px.
import bpy, bmesh, math

FPS, DUR = 30, 30.0
FRAMES = int(FPS * DUR)
W, H = 10.8, 19.2


def srgb2lin(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def hex2lin(h, a=1.0):
    h = h.lstrip('#')
    return (*[srgb2lin(int(h[i:i + 2], 16) / 255) for i in (0, 2, 4)], a)


def setup(percent=100, samples=8):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'CPU'
    sc.cycles.samples = samples
    sc.cycles.use_denoising = False
    sc.cycles.max_bounces = 0
    sc.cycles.transparent_max_bounces = 16
    sc.cycles.pixel_filter_width = 1.1
    sc.render.resolution_x, sc.render.resolution_y = 1080, 1920
    sc.render.resolution_percentage = percent
    sc.render.fps = FPS
    sc.frame_start, sc.frame_end = 0, FRAMES - 1
    sc.view_settings.view_transform = 'Standard'
    sc.view_settings.look = 'None'
    sc.render.image_settings.file_format = 'PNG'
    w = bpy.data.worlds.new('World'); sc.world = w; w.use_nodes = True
    w.node_tree.nodes['Background'].inputs[0].default_value = (0, 0, 0, 1)
    return sc


# ---------------- материалы
_MATS = {}


def emis(name, hexcol, alpha=False):
    """плоский цвет; alpha=True — с прозрачностью (узел mix.fac = 1 - альфа)"""
    if name in _MATS: return _MATS[name]
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    em = nt.nodes.new('ShaderNodeEmission'); em.inputs['Color'].default_value = hex2lin(hexcol); em.inputs['Strength'].default_value = 1.0
    if alpha:
        tr = nt.nodes.new('ShaderNodeBsdfTransparent'); mix = nt.nodes.new('ShaderNodeMixShader')
        mix.inputs[0].default_value = 1.0
        nt.links.new(tr.outputs[0], mix.inputs[1]); nt.links.new(em.outputs[0], mix.inputs[2]); nt.links.new(mix.outputs[0], out.inputs[0])
        m['mix'] = mix.name
    else:
        nt.links.new(em.outputs[0], out.inputs[0])
    m['em'] = em.name
    _MATS[name] = m
    return m


def key_color(mat, keys):
    """keys: [(сек, '#hex'), ...] — анимация цвета материала"""
    em = mat.node_tree.nodes[mat['em']]
    for t, h in keys:
        em.inputs['Color'].default_value = hex2lin(h); em.inputs['Color'].keyframe_insert('default_value', frame=t * FPS)


def key_alpha(mat, keys):
    mix = mat.node_tree.nodes[mat['mix']]
    for t, a in keys:
        mix.inputs[0].default_value = a; mix.inputs[0].keyframe_insert('default_value', frame=t * FPS)


# ---------------- плоские формы (полигон в плоскости XY, камера смотрит вдоль −Z)
def poly(name, pts, mat, z=0.0, parent=None, loc=(0, 0)):
    me = bpy.data.meshes.new(name); bm = bmesh.new()
    vs = [bm.verts.new((x, y, 0)) for x, y in pts]
    f = bm.faces.new(vs)
    bmesh.ops.triangulate(bm, faces=[f])
    bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
    me.materials.append(mat)
    if parent: ob.parent = parent
    ob.location = (loc[0], loc[1], z)
    return ob


def circle_pts(r, n=40, cx=0, cy=0, sx=1, sy=1):
    return [(cx + r * sx * math.cos(2 * math.pi * i / n), cy + r * sy * math.sin(2 * math.pi * i / n)) for i in range(n)]


def capsule(length, width, down=True, n=12):
    """контур капсулы: полуокружность у сустава + полуокружность на конце"""
    r = width / 2; s = -1.0 if down else 1.0; pts = []
    for i in range(n + 1):            # у сустава: дуга «за» сустав
        a = math.pi * i / n
        pts.append((r * math.cos(a), -s * r * math.sin(a)))
    for i in range(n + 1):            # на конце
        a = math.pi + math.pi * i / n
        pts.append((r * math.cos(a), s * length - s * r * math.sin(a)))
    return pts


def rrect(w, h, r, cx=0, cy=0, n=6):
    pts = []
    for (qx, qy, a0) in [(w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180), (w / 2 - r, -h / 2 + r, 270)]:
        for i in range(n + 1):
            a = math.radians(a0 + 90 * i / n); pts.append((cx + qx + r * math.cos(a), cy + qy + r * math.sin(a)))
    return pts


def empty(name, parent=None, loc=(0, 0, 0)):
    ob = bpy.data.objects.new(name, None); bpy.context.scene.collection.objects.link(ob)
    if parent: ob.parent = parent
    ob.location = loc
    return ob


# ---------------- быстрые ключи: значения на каждом кадре
def bake(ob, path, index, values, interp=1):
    if ob.animation_data is None: ob.animation_data_create()
    if ob.animation_data.action is None: ob.animation_data.action = bpy.data.actions.new(ob.name + '_act')
    act = ob.animation_data.action
    fc = act.fcurves.find(path, index=index)
    if fc: act.fcurves.remove(fc)
    fc = act.fcurves.new(path, index=index)
    n = len(values); fc.keyframe_points.add(n)
    co = []
    for f, v in enumerate(values): co += [f, v]
    fc.keyframe_points.foreach_set('co', co)
    fc.keyframe_points.foreach_set('interpolation', [interp] * n)
    fc.update()
