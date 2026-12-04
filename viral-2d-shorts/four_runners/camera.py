# Ортогональная камера сверху на плоскость XY: 19,2 ед. по вертикали = 1920 px. Лёгкий дрейф и «удары» зума на событиях.
import bpy, math
from scene_setup import bake, FPS, FRAMES


def build(punches=()):
    cam_data = bpy.data.cameras.new('cam'); cam_data.type = 'ORTHO'; cam_data.ortho_scale = 19.2; cam_data.sensor_fit = 'VERTICAL'
    cam_data.clip_start = 0.1; cam_data.clip_end = 200
    cam = bpy.data.objects.new('camera', cam_data); bpy.context.scene.collection.objects.link(cam)
    cam.location = (0, 0, 60); bpy.context.scene.camera = cam
    scale, xs, ys = [], [], []
    for f in range(FRAMES):
        t = f / FPS; s = 19.2
        for (tp, amt) in punches:                       # быстрый наезд и мягкий возврат
            if t >= tp: s -= amt * math.exp(-(t - tp) * 3.2) * min(1, (t - tp) / 0.08)
        scale.append(s)
        xs.append(0.03 * math.sin(t * 0.7) + 0.02 * math.sin(t * 1.9 + 1))
        ys.append(0.03 * math.sin(t * 0.55 + 2) + 0.015 * math.sin(t * 1.3))
    for f, s in enumerate(scale):
        cam_data.ortho_scale = s; cam_data.keyframe_insert('ortho_scale', frame=f)
    bake(cam, 'location', 0, xs); bake(cam, 'location', 1, ys)
    return cam
