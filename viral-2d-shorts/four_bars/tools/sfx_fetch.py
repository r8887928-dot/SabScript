# Звуки для «турников»: Openverse / Freesound, только cc0 / by / by-sa / pdm. Пишет snd/sources.json.
import json, os, time, urllib.request, urllib.parse
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); RAW = os.path.join(ROOT, 'snd'); os.makedirs(RAW, exist_ok=True)
Q = {
 'grunt': ['male grunt effort', 'effort grunt exertion', 'man straining grunt'],
 'breath': ['heavy breathing exhale', 'exhale breath effort', 'panting breath'],
 'bar': ['metal bar creak', 'pull up bar', 'metal pipe squeak creak'],
 'clap': ['hand clap chalk', 'single hand clap', 'clap hands dust'],
 'land': ['jump landing feet', 'land on ground thud feet', 'footstep jump land'],
 'shutter': ['camera shutter', 'phone camera shutter'],
 'notif': ['phone notification', 'message notification ping'],
 'power_off': ['power down electronic', 'battery low beep shut down'],
 'birds': ['birds morning chirping', 'spring birds dawn chorus', 'birdsong park'],
 'leaves': ['leaves rustle wind', 'autumn leaves wind'],
 'snow': ['winter wind snow', 'snowstorm wind howl'],
 'tick': ['clock ticking fast', 'clock tick'],
 'sparkle': ['sparkle shine', 'magic sparkle chime', 'glint shine sound'],
 'body_fall': ['body fall thud', 'body fall ground', 'person falling floor'],
}
OK = {'cc0', 'by', 'by-sa', 'pdm'}
UA = {'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36'}
get = lambda u, t=40: urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=t)
def search(q):
    url = 'https://api.openverse.org/v1/audio/?' + urllib.parse.urlencode({'q': q, 'page_size': 20, 'source': 'freesound'})
    for _ in range(3):
        try: return json.load(get(url))['results']
        except Exception: time.sleep(2)
    return []
src = []
LIM = {'birds': (8, 600), 'snow': (5, 600), 'leaves': (3, 600), 'tick': (2, 60)}
for key, qs in Q.items():
    res = []
    for q in qs: res += search(q); time.sleep(1.1)
    seen = set(); res = [r for r in res if not (r['id'] in seen or seen.add(r['id']))]
    dmin, dmax = LIM.get(key, (0.2, 12)); got = 0
    for r in res:
        if r.get('license') not in OK: continue
        d = (r.get('duration') or 0) / 1000
        if not (dmin <= d <= dmax): continue
        fn = os.path.join(RAW, f'{key}_{got}.mp3')
        if not os.path.exists(fn):
            try: open(fn, 'wb').write(get(r.get('url'), 60).read())
            except Exception: continue
        src.append({'key': key, 'file': os.path.relpath(fn, ROOT), 'title': r.get('title'), 'creator': r.get('creator'), 'license': r.get('license'), 'url': r.get('foreign_landing_url')})
        got += 1
        if got >= 3: break
    print(key, len(res), got, flush=True)
json.dump(src, open(os.path.join(RAW, 'sources.json'), 'w'), ensure_ascii=False, indent=1)
