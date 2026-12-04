# Проверка скольжения: в фазе опоры лодыжка должна смещаться так же, как разметка дорожки.
import sys, os; sys.argv = sys.argv[:sys.argv.index('--') + 1] if '--' in sys.argv else sys.argv
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
exec(open(os.path.join(HERE, 'main.py')).read().split('# ---------------- рендер')[0])
import bpy
res = {}
for cname in ('MOTIVATION', 'EGO', 'DISCIPLINE', 'OBSESSION'):
    R = riders[cname]; marks = lanes[cname]['scroll']['marks']; errs = []; prev = None
    for f in range(120, 240):
        sc.frame_set(f)
        a = R['footA'].matrix_world.translation; m = marks.matrix_world.translation
        lane_scale = lanes[cname]['root'].matrix_world.to_scale().x
        ground_y = lanes[cname]['root'].matrix_world.translation.y + (ENV.GROUND + 0.05) * lane_scale
        on = abs(a.y - ground_y) < 0.004
        if prev and on and prev[2]:
            da, dm = a.x - prev[0], m.x - prev[1]
            if abs(dm) < 1: errs.append(abs(da - dm))   # без шага обёртки плитки
        prev = (a.x, m.x, on)
    res[cname] = (len(errs), round(max(errs) * 100, 2) if errs else None, round(sum(errs) / max(1, len(errs)) * 100, 3))
print('SLIP (кадров в опоре, макс. px, средн. px):', res)
