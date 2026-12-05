# Сбор звуков с Openverse (Freesound), только CC0 / CC BY / CC BY-SA / PDM.
# python3 sfx_fetch.py <папка_проекта> 'ключ=запрос1|запрос2' ... [--n 4] [--maxdur 30]
import json, os, sys, time, urllib.request, urllib.parse
P = os.path.abspath(sys.argv[1]); RAW = os.path.join(P, 'snd'); os.makedirs(RAW, exist_ok=True)
args = sys.argv[2:]; NMAX = int(args[args.index('--n') + 1]) if '--n' in args else 4
MAXD = float(args[args.index('--maxdur') + 1]) if '--maxdur' in args else 30
Q = dict(a.split('=', 1) for a in args if '=' in a and not a.startswith('--'))
OK = {'cc0', 'by', 'by-sa', 'pdm'}
UA = {'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36'}
get = lambda u, t=40: urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=t)
SJ = os.path.join(RAW, 'sources.json'); src = json.load(open(SJ)) if os.path.exists(SJ) else []
for key, qs in Q.items():
    res = []
    for q in qs.split('|'):
        for _ in range(3):
            try: res += json.load(get('https://api.openverse.org/v1/audio/?' + urllib.parse.urlencode({'q': q, 'page_size': 20, 'source': 'freesound'})))['results']; break
            except Exception: time.sleep(2)
        time.sleep(1.1)
    seen = set(); res = [r for r in res if not (r['id'] in seen or seen.add(r['id']))]
    got = sum(1 for s in src if s['key'] == key)
    for r in res:
        if got >= NMAX: break
        if r.get('license') not in OK: continue
        d = (r.get('duration') or 0) / 1000
        if not (0.15 <= d <= MAXD): continue
        fn = os.path.join(RAW, f'{key}_{got}.mp3')
        try: open(fn, 'wb').write(get(r.get('url'), 60).read())
        except Exception: continue
        src.append({'key': key, 'file': os.path.relpath(fn, P), 'title': r.get('title'), 'creator': r.get('creator'), 'license': r.get('license'), 'url': r.get('foreign_landing_url')})
        got += 1
    print(key, len(res), got, flush=True)
json.dump(src, open(SJ, 'w'), ensure_ascii=False, indent=1)
