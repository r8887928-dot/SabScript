# Надпись в PNG (системный python3 + PIL): заливка и обводка рисуются растеризатором FreeType, поэтому наложенные контуры
# шрифта Inter не дают ни щелей, ни шипов. Раскладка повторяет текст Blender: кегль size → кегельная 0.679·size ед.,
# межстрочный 1.0·size, базовая линия по высоте заглавных (align_y CENTER), строки по центру или от левого края.
# python3 text_png.py <out.png> '<json: [body, size, col, outline, ocol, align]>'  → рядом <out>.json {w, h, ox, oy}
import sys, os, json
from PIL import Image, ImageDraw, ImageFont

FONT = '/usr/share/fonts/opentype/inter/InterDisplay-Black.otf'
P = 200                      # пикселей на единицу сцены (2× от кадра — запас на сглаживание)
CAP_U, CAP_EM = 0.4944, 0.728


def render(body, size, col, outline, ocol, align):
    f = ImageFont.truetype(FONT, CAP_U * size / CAP_EM * P)
    lines = body.split('\n'); n = len(lines); L = 1.0 * size; sw = max(0, round(outline * P))
    pos = []                                                   # (x пера, базовая линия) в единицах сцены
    for k, ln in enumerate(lines):
        adv = f.getlength(ln) / P
        pos.append((-adv / 2 if align == 'CENTER' else 0.0, -CAP_U * size / 2 + (n - 1) / 2 * L - k * L))
    x0 = y0 = 1e9; x1 = y1 = -1e9
    for (px, by), ln in zip(pos, lines):
        if not ln.strip(): continue
        a, b, c, d = f.getbbox(ln, anchor='ls', stroke_width=sw)
        x0, x1 = min(x0, px * P + a), max(x1, px * P + c); y0, y1 = min(y0, -by * P + b), max(y1, -by * P + d)
    pad = 4; ox, oy = pad - int(x0 // 1), pad - int(y0 // 1)
    W, H = int(x1 - x0) + 2 * pad + 2, int(y1 - y0) + 2 * pad + 2
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0)); dr = ImageDraw.Draw(im)
    if sw:
        for (px, by), ln in zip(pos, lines): dr.text((ox + px * P, oy - by * P), ln, font=f, fill=ocol, anchor='ls', stroke_width=sw, stroke_fill=ocol)
    for (px, by), ln in zip(pos, lines): dr.text((ox + px * P, oy - by * P), ln, font=f, fill=col, anchor='ls')
    return im, {'w': W, 'h': H, 'ox': ox, 'oy': oy}


if __name__ == '__main__':
    out = sys.argv[1]; body, size, col, outline, ocol, align = json.loads(sys.argv[2])
    im, meta = render(body, size, col, outline, ocol, align)
    tmp = f'{out}.{os.getpid()}.tmp'
    im.save(tmp, 'PNG'); os.replace(tmp, out)
    json.dump(meta, open(tmp, 'w')); os.replace(tmp, out[:-4] + '.json')
