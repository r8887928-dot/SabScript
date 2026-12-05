# Досборка: усилие/выдох и металл турника (более широкие запросы и длительности).
import json, os, time, urllib.request, urllib.parse
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); RAW = os.path.join(ROOT, 'snd')
Q = {'grunt': ['grunt', 'exertion', 'effort voice', 'weightlifting grunt', 'man effort'],
     'bar': ['metal pipe hit', 'metal bar', 'metal squeak', 'gym equipment metal', 'metal clang']}
OK = {'cc0', 'by', 'by-sa', 'pdm'}
UA = {'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36'}
get = lambda u, t=40: urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=t)
src = json.load(open(os.path.join(RAW, 'sources.json')))
for key, qs in Q.items():
    res = []
    for q in qs:
        for _ in range(3):
            try: res += json.load(get('https://api.openverse.org/v1/audio/?' + urllib.parse.urlencode({'q': q, 'page_size': 20, 'source': 'freesound'})))['results']; break
            except Exception: time.sleep(2)
        time.sleep(1.1)
    seen = set(); res = [r for r in res if not (r['id'] in seen or seen.add(r['id']))]; got = 0
    for r in res:
        if r.get('license') not in OK: continue
        d = (r.get('duration') or 0) / 1000
        if not (0.15 <= d <= 30): continue
        fn = os.path.join(RAW, f'{key}_{got}.mp3')
        try: open(fn, 'wb').write(get(r.get('url'), 60).read())
        except Exception: continue
        src.append({'key': key, 'file': os.path.relpath(fn, ROOT), 'title': r.get('title'), 'creator': r.get('creator'), 'license': r.get('license'), 'url': r.get('foreign_landing_url')})
        got += 1
        if got >= 4: break
    print(key, len(res), got, flush=True)
json.dump(src, open(os.path.join(RAW, 'sources.json'), 'w'), ensure_ascii=False, indent=1)
