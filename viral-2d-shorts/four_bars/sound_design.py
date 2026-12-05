# Звук по журналу событий сцены (events.json): выдохи/усилие на каждом повторе, металл перекладины, хлопки магнезии,
# соскоки, события историй, атмосфера сезонов, музыка с развитием. Громкость −14 LUFS.
import json, os, subprocess, hashlib, wave
import numpy as np
from scipy.ndimage import maximum_filter1d, uniform_filter1d
HERE = os.path.dirname(os.path.abspath(__file__)); os.chdir(HERE)
SR, DUR = 48000, 30.0; N = int(SR * DUR)
FR = '/home/user/SabScript/viral-2d-shorts/four_runners/'; VZ = '/home/user/SabScript/vizavi-cars/'
src = json.load(open('snd/sources.json'))
src += [dict(x, file=FR + x['file']) for x in json.load(open(FR + 'snd/sources.json'))]
src += [dict(x, file=VZ + x['file']) for x in json.load(open(VZ + 'zvuk/sources.json'))]
byk = {}
for s in src: byk.setdefault(s['key'], []).append(s)
USED = set()


def load(p):
    r = subprocess.run(['ffmpeg', '-v', 'error', '-i', p, '-f', 'f32le', '-ac', '2', '-ar', str(SR), '-'], capture_output=True)
    if r.returncode: return None
    return np.frombuffer(r.stdout, np.float32).reshape(-1, 2).T.astype(np.float64)
_c = {}
def raw(p):
    if p not in _c: _c[p] = load(p)
    return _c[p]
def fade(x, fi=0.004, fo=None):
    x = x.copy(); n = x.shape[1]; a = min(n, int(fi * SR)); b = min(n, int((fo if fo else max(0.03, n / SR * 0.25)) * SR))
    x[:, :a] *= np.linspace(0, 1, a); x[:, n - b:] *= np.linspace(1, 0, b) ** 2; return x
def norm(x): return x / (np.abs(x).max() + 1e-9)
def prep(p, maxlen=None):
    x = raw(p)
    if x is None or x.size == 0 or np.abs(x).max() < 1e-5: return None
    a = np.abs(x).max(0); on = max(0, np.argmax(a > a.max() * 0.1) - int(0.003 * SR)); x = x[:, on:]
    if maxlen: x = x[:, :int(maxlen * SR)]
    return norm(fade(x))
def bursts(p, maxlen=0.9, thr=0.18, minlen=0.1):
    """отдельные звуки внутри длинной записи (серия хлопков, стонов, ударов)"""
    x = raw(p)
    if x is None or x.size == 0: return []
    env = uniform_filter1d(np.abs(x).max(0), int(0.02 * SR)); on = env > env.max() * thr
    segs, i, n = [], 0, len(on)
    while i < n:
        if on[i]:
            j = i
            while j < n and (on[j] or (j + int(0.08 * SR) < n and on[j:j + int(0.08 * SR)].any())): j += 1
            if j - i > minlen * SR: segs.append((max(0, i - int(0.01 * SR)), min(n, j + int(0.08 * SR), i + int(maxlen * SR))))
            i = j
        i += 1
    return [norm(fade(x[:, a:b], 0.003, 0.05)) for a, b in segs]
POOL = {}
def pool(key, maxlen=0.9, minlen=0.1):
    if key not in POOL:
        out = []
        for s in byk.get(key, []):
            b = bursts(s['file'], maxlen, minlen=minlen)
            if b: out += b; USED.add(s['file'])
        POOL[key] = out
    return POOL[key]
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
def h(s): return int(hashlib.md5(s.encode()).hexdigest(), 16)
def pick(key, salt, maxlen=None):
    c = [s for s in byk.get(key, []) if raw(s['file']) is not None]
    if not c: return None
    s = c[h(f'{key}{salt}') % len(c)]; USED.add(s['file']); return prep(s['file'], maxlen)
def by_title(key, part):
    for s in byk.get(key, []):
        if part.lower() in (s['title'] or '').lower(): USED.add(s['file']); return s['file']
    USED.add(byk[key][0]['file']); return byk[key][0]['file']
def bed(buf, key, t0, t1, g, fade_s=1.0, idx=0, file=None):
    p = file or byk[key][idx % len(byk[key])]['file']; USED.add(p)
    x = norm(raw(p)); L = int((t1 - t0) * SR); y = np.concatenate([x] * (L // x.shape[1] + 2), 1)[:, :L]
    f = min(L // 2, int(fade_s * SR)); y[:, :f] *= np.linspace(0, 1, f); y[:, -f:] *= np.linspace(1, 0, f); place(buf, y, t0, g)


E = json.load(open('events.json'))['events']
fx, amb, mus = np.zeros((2, N)), np.zeros((2, N)), np.zeros((2, N))
PAN = {'MOTIVATION': -0.35, 'EGO': -0.12, 'DISCIPLINE': 0.12, 'OBSESSION': 0.35, '': 0.0}
VOICE = {'MOTIVATION': 1.12, 'EGO': 0.96, 'DISCIPLINE': 0.9, 'OBSESSION': 1.04}
grunts, breaths, bars, claps = pool('grunt', 0.7), pool('breath', 0.8), pool('bar', 0.6), pool('clap', 0.4, minlen=0.01)
lands = pool('land', 0.5)
print('pools', len(grunts), len(breaths), len(bars), len(claps), len(lands))
nrep = {}
for i, (t, typ, who) in enumerate(E):
    k = h(f'{typ}{i}'); pan = PAN.get(who, 0)
    if typ == 'rep':
        nrep[who] = nrep.get(who, 0) + 1
        solo = who == 'DISCIPLINE' and t > 20.8
        if t > 20.8 and who != 'DISCIPLINE': continue
        if who == 'DISCIPLINE':     # спокойный выдох на каждом повторе
            x = breaths[k % len(breaths)] if breaths else None; g = db(-15 if solo else -23)
        else:
            src_ = grunts if (who != 'OBSESSION' or nrep[who] % 2) else breaths
            x = src_[k % len(src_)] if src_ else None
            g = db({'MOTIVATION': -24, 'EGO': -25, 'OBSESSION': -23}[who] + (2 if who == 'OBSESSION' and t > 14 else 0))
        if x is not None:
            v = VOICE[who] * (1 + ((k >> 8) % 100 / 100 - 0.5) * 0.08)
            place(fx, pitch(x, v), t - 0.04, g * (1 + ((k >> 16) % 100 / 100 - 0.5) * 0.2), 0 if solo else pan)
        if bars and nrep[who] % 3 == 0:   # перекладина тихо поскрипывает
            place(fx, pitch(bars[(k >> 4) % len(bars)], 1.6), t + 0.12, db(-34 if not solo else -28), 0 if solo else pan)
    elif typ == 'clap' and claps:
        place(fx, pitch(claps[k % len(claps)], 1 + ((k >> 8) % 10) / 100), t, db(-15), pan)
    elif typ == 'grab' and bars:
        place(fx, pitch(bars[k % len(bars)], 1.25 + ((k >> 8) % 20) / 100), t, db(-17), pan)
    elif typ == 'release' and bars:
        place(fx, pitch(bars[k % len(bars)], 1.4), t, db(-22), pan)
    elif typ == 'land':
        place(fx, lands[k % len(lands)] if lands else pick('fall', i, 0.6), t, db(-11), pan)
    elif typ == 'slip' and bars:
        place(fx, pitch(bars[(k >> 3) % len(bars)], 1.8), t, db(-16), pan)
        place(fx, pick('whoosh', 3, 0.5), t - 0.05, db(-20), pan)
SFX = {'start': ('whistle', -10, 1.2, 0), 'thunder': ('thunder', -11, 4, 0), 'cheer': ('cheer', -16, 3.2, 0), 'crowd_leave': ('crowd_leave', -19, 3, 0),
       'power_off': ('power_off', -13, 1.5, 0), 'shutter': ('shutter', -15, 0.6, 0), 'crown_drop': ('glass', -14, 0.6, 0),
       'body_fall': ('fall', -8, 1.2, 0), 'body_fall2': ('body_fall', -10, 1.2, 0), 'whoosh': ('whoosh', -12, 1.4, 0.3), 'boom': ('boom', -6, 3.5, 0),
       'hit': ('boom', -9, 2.5, 0), 'hit2': ('boom', -7, 3.0, 0), 'sparkle': ('sparkle', -11, 2.0, 0)}
for i, (t, typ, who) in enumerate(E):
    if typ in SFX:
        key, g, L, pre = SFX[typ]; x = pick(key, i, L)
        place(fx, x, t - pre, db(g), PAN.get(who, 0) * 0.7)
        if typ == 'crown_drop':
            for dt, gg in ((0.4, -19), (0.58, -25)): place(fx, x, t + dt, db(gg), -0.1)
# атмосфера: двор, дождь у MOTIVATION, толпа у EGO, ночь, сезоны таймлапса
bed(amb, 'cheer', 2.2, 12.6, db(-31), 1.0, 1)
bed(amb, 'rain', 9.2, 21.6, db(-27), 1.5)
bed(amb, 'wind', 14.0, 22.0, db(-33), 2.0)
bed(amb, 'amb_night', 17.5, 21.8, db(-33), 1.5)
bed(amb, 'tick', 22.2, 25.95, db(-17), 0.3, 0)
bed(amb, 'leaves', 22.8, 24.2, db(-22), 0.4, 0)
bed(amb, 'snow', 23.95, 25.4, db(-21), 0.4, 2)
bed(amb, 'birds', 25.5, 30.0, db(-21), 0.8, 1)
# музыка: пад → перкуссия → подъём → удар → оркестр → финальный аккорд
def loop(key, part, t0, t1, g, fi=0.5, fo=1.0):
    p = by_title(key, part); x = norm(raw(p)); L = int((t1 - t0) * SR)
    y = np.concatenate([x] * (L // x.shape[1] + 2), 1)[:, :L]; a, b = int(fi * SR), int(fo * SR); y[:, :a] *= np.linspace(0, 1, a); y[:, -b:] *= np.linspace(1, 0, b)
    place(mus, y, t0, g)
loop('mus_pad', 'Dark Soul', 0, 21.5, db(-18), 0.8, 2)
loop('mus_beat', 'Percussion', 2.0, 20.6, db(-16), 0.02, 0.4)
place(mus, prep(by_title('riser', ''), 1.8), 20.5, db(-14))
loop('mus_beat', 'Epic Orchestra', 22.3, 29.7, db(-13), 0.02, 1.5)
place(mus, prep(by_title('mus_beat', 'Epic_End')), 27.2, db(-11))
# микс, −14 LUFS, ограничитель
mix = fx + amb + mus
def wav(p, x):
    y = (np.clip(x.T, -1, 1) * 32767).astype(np.int16)
    with wave.open(p, 'wb') as w: w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(y.tobytes())
tmp = 'snd/_pre.wav'; wav(tmp, mix * 0.5)
m = subprocess.run(['ffmpeg', '-hide_banner', '-i', tmp, '-af', 'loudnorm=I=-14:TP=-1.5:print_format=json', '-f', 'null', '-'], capture_output=True, text=True).stderr
I = float(json.loads(m[m.rindex('{'):m.rindex('}') + 1])['input_i'])
def limit(y):
    pk = maximum_filter1d(np.abs(y).max(0), 481); gr = uniform_filter1d(np.minimum(1, db(-1.2) / (pk + 1e-9)), 481)
    return y * np.minimum(gr, db(-1.0) / (np.abs(y).max(0) + 1e-9))
def lufs(y):
    wav(tmp, y); m = subprocess.run(['ffmpeg', '-hide_banner', '-i', tmp, '-af', 'loudnorm=I=-14:TP=-1.5:print_format=json', '-f', 'null', '-'], capture_output=True, text=True).stderr
    return float(json.loads(m[m.rindex('{'):m.rindex('}') + 1])['input_i'])
gain = db(-14 - I) * 0.5
for _ in range(4):                       # громкость после ограничителя → поправка усиления
    y = limit(mix * gain); L_ = lufs(y)
    if abs(L_ + 14) < 0.3: break
    gain *= db(-14 - L_)
wav('snd/mix.wav', y); os.remove(tmp)
with open('snd/источники.md', 'w') as f:
    f.write('# Источники звуков (Openverse / Freesound, CC0 / CC BY)\n\n')
    for s in src:
        if s['file'] in USED:
            f.write(f"- {os.path.basename(s['file'])}: «{s['title']}» — {s['creator']} ({s['license']}) {s['url']}\n")
print('mix ok, input', round(I, 1), 'LUFS, out', round(L_, 1))
