# Звук по журналу событий сцены (events.json): шаги на касаниях стоп, события историй, музыка с развитием. −14 LUFS.
import json, os, subprocess, sys, hashlib
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); os.chdir(HERE)
SR, DUR = 48000, 30.0; N = int(SR * DUR)
VZ = '/home/user/SabScript/vizavi-cars/'
src = json.load(open('snd/sources.json')) + [dict(x, file=VZ + x['file']) for x in json.load(open(VZ + 'zvuk/sources.json'))]
byk = {}
for s in src: byk.setdefault(s['key'], []).append(s)

def load(p):
    r = subprocess.run(['ffmpeg', '-v', 'error', '-i', p, '-f', 'f32le', '-ac', '2', '-ar', str(SR), '-'], capture_output=True)
    if r.returncode: return None
    return np.frombuffer(r.stdout, np.float32).reshape(-1, 2).T.astype(np.float64)
_c = {}
def prep(p, maxlen=None, trim=True):
    k = (p, maxlen)
    if k in _c: return _c[k]
    x = load(p)
    if x is None or x.size == 0 or np.abs(x).max() < 1e-5: _c[k] = None; return None
    if trim:
        a = np.abs(x).max(0); on = max(0, np.argmax(a > a.max() * 0.1) - int(0.003 * SR)); x = x[:, on:]
    if maxlen: x = x[:, :int(maxlen * SR)]
    n = x.shape[1]; fi = min(n, int(0.004 * SR)); fo = min(n, int(max(0.03, n / SR * 0.25) * SR))
    x[:, :fi] *= np.linspace(0, 1, fi); x[:, n - fo:] *= np.linspace(1, 0, fo) ** 2
    x /= np.abs(x).max() + 1e-9; _c[k] = x; return x
def db(v): return 10 ** (v / 20)
def pitch(x, f):
    n = x.shape[1]; m = max(2, int(n / f)); t = np.linspace(0, n - 1, m)
    return np.stack([np.interp(t, np.arange(n), x[c]) for c in range(2)])
def place(buf, x, t, g=1.0, pan=0.0):
    if x is None: return
    i = int(t * SR)
    if i < 0: x = x[:, -i:]; i = 0
    if i >= N: return
    n = min(x.shape[1], N - i); L, R = min(1, 1 - pan), min(1, 1 + pan)
    buf[0, i:i + n] += x[0, :n] * g * L; buf[1, i:i + n] += x[1, :n] * g * R
def pick(key, salt, maxlen=None):
    c = [s for s in byk.get(key, []) if prep(s['file'], maxlen) is not None]
    if not c: return None, 0
    h = int(hashlib.md5(f'{key}{salt}'.encode()).hexdigest(), 16); return prep(c[h % len(c)]['file'], maxlen), h
def bed(buf, key, t0, t1, g, fade=1.0, idx=0):
    c = [s for s in byk.get(key, []) if prep(s['file']) is not None]
    if not c: return
    x = prep(c[idx % len(c)]['file']); L = int((t1 - t0) * SR); y = np.concatenate([x] * (L // x.shape[1] + 2), 1)[:, :L]
    f = min(L // 2, int(fade * SR)); y[:, :f] *= np.linspace(0, 1, f); y[:, -f:] *= np.linspace(1, 0, f); place(buf, y, t0, g)
def by_title(key, part):
    for s in byk.get(key, []):
        if part.lower() in (s['title'] or '').lower(): return s['file']
    return byk[key][0]['file']

E = json.load(open('events.json'))['events']
fx, amb, mus = np.zeros((2, N)), np.zeros((2, N)), np.zeros((2, N))
LANE_PAN = {'MOTIVATION': -0.35, 'EGO': -0.12, 'DISCIPLINE': 0.12, 'OBSESSION': 0.35}
for i, (t, typ, who) in enumerate(E):
    if typ == 'step':
        x, h = pick('step', i, 0.35)
        if x is None: continue
        solo = who == 'DISCIPLINE' and t > 20.8
        if t > 20.8 and who != 'DISCIPLINE': continue
        g = db(-17 if solo else -25 + (3 if who == 'DISCIPLINE' else 0)) * (1 + ((h % 100) / 100 - 0.5) * 0.25)
        place(fx, pitch(x, 1 + ((h >> 8) % 100 / 100 - 0.5) * 0.1), t, g, 0 if solo else LANE_PAN[who])
SFX = {'start': ('whistle', -10, 1.2), 'thunder': ('thunder', -11, 4), 'cheer': ('cheer', -16, 3.5), 'crowd_leave': ('crowd_leave', -20, 3),
       'crown_drop': ('glass', -14, 0.6), 'fall': ('fall', -9, 1.2), 'whoosh': ('whoosh', -12, 1.4), 'boom': ('boom', -6, 3.5), 'finish': ('cheer', -11, 4), 'hit': ('boom', -10, 2.5)}
for i, (t, typ, who) in enumerate(E):
    if typ in SFX:
        k, g, L = SFX[typ]; x, h = pick(k, i, L)
        pre = 0.3 if typ == 'whoosh' else 0.0
        place(fx, x, t - pre, db(g), LANE_PAN.get(who, 0))
        if typ == 'crown_drop':
            for dt, gg in ((0.42, -18), (0.62, -24)): place(fx, x, t + dt, db(gg), -0.12)
        if typ == 'finish': place(fx, pick('boom', 99, 3)[0], t, db(-7))
# атмосфера
bed(amb, 'cheer', 0.0, 13.2, db(-27), 1.0, 1)
bed(amb, 'rain', 9.2, 21.0, db(-29), 1.5)
bed(amb, 'wind', 14.0, 26.0, db(-30), 2.0)
bed(amb, 'amb_night', 18.0, 25.0, db(-34), 2.0)
# музыка: пад → перкуссия → тишина перед ударом → оркестр → финальный аккорд
def loop(key, part, t0, t1, g, fi=0.5, fo=1.0):
    p = by_title(key, part); x = prep(p, trim=False); L = int((t1 - t0) * SR)
    y = np.concatenate([x] * (L // x.shape[1] + 2), 1)[:, :L]; a, b = int(fi * SR), int(fo * SR); y[:, :a] *= np.linspace(0, 1, a); y[:, -b:] *= np.linspace(1, 0, b)
    place(mus, y, t0, g)
loop('mus_pad', 'Dark Soul', 0, 23, db(-17), 0.8, 2)
loop('mus_beat', 'Percussion', 2.0, 20.6, db(-15), 0.02, 0.4)
place(mus, prep(by_title('riser', ''), 2.0), 20.6, db(-14))
loop('mus_beat', 'Epic Orchestra', 22.4, 29.6, db(-12), 0.02, 1.5)
place(mus, prep(by_title('mus_beat', 'Epic_End')), 27.2, db(-11))
# микс, громкость −14 LUFS, ограничитель
mix = fx + amb + mus
tmp = 'snd/_pre.wav'
import wave
def wav(p, x):
    y = (np.clip(x.T, -1, 1) * 32767).astype(np.int16)
    with wave.open(p, 'wb') as w: w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(y.tobytes())
wav(tmp, mix * 0.5)
m = subprocess.run(['ffmpeg', '-hide_banner', '-i', tmp, '-af', 'loudnorm=I=-14:TP=-1.5:print_format=json', '-f', 'null', '-'], capture_output=True, text=True).stderr
I = float(json.loads(m[m.rindex('{'):m.rindex('}') + 1])['input_i'])
G = db(-14 - I) * 0.5
from scipy.ndimage import maximum_filter1d, uniform_filter1d
y = mix * G; pk = maximum_filter1d(np.abs(y).max(0), 481); gr = uniform_filter1d(np.minimum(1, db(-1.2) / (pk + 1e-9)), 481); y = y * np.minimum(gr, db(-1.0) / (np.abs(y).max(0) + 1e-9))
wav('snd/mix.wav', y); os.remove(tmp)
with open('snd/источники.md', 'w') as f:
    f.write('# Источники звуков (Openverse / Freesound, CC0 / CC BY)\n\n')
    for s in src:
        if s['key'] in ('step', 'cheer', 'thunder', 'rain', 'whistle', 'wind', 'fall', 'crowd_leave', 'glass', 'whoosh', 'boom', 'riser', 'amb_night', 'mus_pad', 'mus_beat'):
            f.write(f"- {os.path.basename(s['file'])}: «{s['title']}» — {s['creator']} ({s['license']}) {s['url']}\n")
print('mix ok, input', round(I, 1), 'LUFS')
