# Общие функции звука роликов: загрузка источников (sources.json проекта + общие банки), нарезка серий на отдельные звуки,
# раскладка по событиям, подложки, музыка петлями, микс −14 LUFS с ограничителем, файл источников.
import json, os, subprocess, hashlib, wave
import numpy as np
from scipy.ndimage import maximum_filter1d, uniform_filter1d
SR, DUR = 48000, 30.0; N = int(SR * DUR)
BANKS = ['/home/user/SabScript/viral-2d-shorts/four_bars/', '/home/user/SabScript/viral-2d-shorts/four_runners/']
VZ = '/home/user/SabScript/vizavi-cars/'
src, byk, USED = [], {}, set()


def init(here):
    os.chdir(here)
    src.clear(); byk.clear()
    if os.path.exists('snd/sources.json'): src.extend(json.load(open('snd/sources.json')))
    for B in BANKS:
        if os.path.abspath(B) != os.path.abspath(here) + '/': src.extend(dict(x, file=B + x['file']) for x in json.load(open(B + 'snd/sources.json')))
    src.extend(dict(x, file=VZ + x['file']) for x in json.load(open(VZ + 'zvuk/sources.json')))
    for s in src: byk.setdefault(s['key'], []).append(s)
    return np.zeros((2, N)), np.zeros((2, N)), np.zeros((2, N))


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



def loop(mus, key, part, t0, t1, g, fi=0.5, fo=1.0):
    p = by_title(key, part); x = norm(raw(p)); L = int((t1 - t0) * SR)
    y = np.concatenate([x] * (L // x.shape[1] + 2), 1)[:, :L]; a, b = int(fi * SR), int(fo * SR); y[:, :a] *= np.linspace(0, 1, a); y[:, -b:] *= np.linspace(1, 0, b)
    place(mus, y, t0, g)

def wav(p, x):
    y = (np.clip(x.T, -1, 1) * 32767).astype(np.int16)
    with wave.open(p, 'wb') as w: w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(y.tobytes())
def finish(mix):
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
    print('mix ok, input', round(I, 1), 'LUFS, out', round(L_, 1)); return I, L_
