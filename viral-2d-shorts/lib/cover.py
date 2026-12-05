# Обложка 1080×1920: кадр ролика + крупный вопрос внизу (первая строка жёлтая, вторая белая).
# python3 cover.py <кадр.png> <out.jpg> "СТРОКА 1" "СТРОКА 2"
import sys
from PIL import Image, ImageDraw, ImageFont
src, out, l1, l2 = sys.argv[1:5]
im = Image.open(src).convert('RGB').resize((1080, 1920)); d = ImageDraw.Draw(im)
F = '/usr/share/fonts/opentype/inter/InterDisplay-Black.otf'
def fit(t, size, w=1000):
    while ImageFont.truetype(F, size).getlength(t) > w: size -= 4
    return ImageFont.truetype(F, size)
y = 1585
for t, col in ((l1, '#ffd23a'), (l2, '#ffffff')):
    f = fit(t, 118); w = f.getlength(t)
    d.text(((1080 - w) / 2, y), t, font=f, fill=col, stroke_width=6, stroke_fill='#0b0910'); y += 150
im.save(out, quality=92)
