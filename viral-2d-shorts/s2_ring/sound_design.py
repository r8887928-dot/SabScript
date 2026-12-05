# Звук «Ринга» по журналу событий: удары по груше (у каждого своя сила), цепь, гонг, затвор камеры и «REC»,
# свинг-удар и нокаут, хруст запястья, падение перчаток, шаги, листки календаря, арена с толпой. −14 LUFS.
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..', 'lib'))
import numpy as np
import sound as S
from sound import db, pitch, place, h, pick, pool, bed, loop, prep, by_title, bursts
fx, amb, mus = S.init(HERE)
E = json.load(open('events.json'))['events']
PAN = {'MOTIVATION': -0.35, 'EGO': -0.12, 'DISCIPLINE': 0.12, 'OBSESSION': 0.35, '': 0.0}
punches = []
for s in S.byk['punch']:
    if 'trainer' in (s['title'] or ''): continue
    b = bursts(s['file'], 0.35, minlen=0.02); punches += b; S.USED.add(s['file'])
chains, pages, grunts, steps = pool('chain', 0.5, 0.05), pool('page', 0.4, 0.03), pool('grunt', 0.6), pool('step', 0.3, 0.02)
print('pools', len(punches), len(chains), len(pages), len(grunts), len(steps))
GAIN = {'MOTIVATION': -15, 'EGO': -16, 'DISCIPLINE': -14, 'OBSESSION': -17}
n = {}
for i, (t, typ, who) in enumerate(E):
    k = h(f'{typ}{i}'); pan = PAN.get(who, 0); solo = who == 'DISCIPLINE' and t > 20.8
    if t > 20.8 and who not in ('DISCIPLINE', ''): continue
    if typ == 'punch' and punches:
        n[who] = n.get(who, 0) + 1
        g = GAIN[who] + (4 if solo else 0) + (2 if who == 'MOTIVATION' and t < 8 else 0)
        place(fx, pitch(punches[k % len(punches)], 0.95 + (k >> 8) % 14 / 100), t, db(g), 0 if solo else pan)
        if chains and n[who] % 4 == 0: place(fx, pitch(chains[(k >> 4) % len(chains)], 1.3), t + 0.05, db(-30 if not solo else -24), 0 if solo else pan)
        if grunts and who in ('OBSESSION', 'MOTIVATION') and n[who] % 5 == 0:
            place(fx, pitch(grunts[(k >> 6) % len(grunts)], 1.05 if who == 'MOTIVATION' else 1.0), t - 0.03, db(-27), pan)
    elif typ == 'step' and steps:
        place(fx, steps[k % len(steps)], t, db(-24), pan - 0.2 * (t - 12))
    elif typ == 'glove_drop':
        place(fx, pick('thud', 3, 0.4), t, db(-19), pan)
    elif typ == 'haymaker' and punches:
        place(fx, pick('whoosh', 2, 0.5), t - 0.25, db(-17), pan)
        place(fx, pitch(punches[1 % len(punches)], 0.8), t, db(-9), pan)
        if chains: place(fx, chains[0], t + 0.05, db(-18), pan)
    elif typ == 'ko' and punches:
        place(fx, pitch(punches[2 % len(punches)], 0.7), t, db(-8), pan)
        place(fx, pick('boom', 7, 1.5), t, db(-16), pan)
    elif typ == 'days_fast' and pages:
        tt, j = t, 0
        while tt < 24.55: place(fx, pitch(pages[j % len(pages)], 1.1 + 0.3 * (tt - t) / 2.2), tt, db(-20), 0.3 * np.sin(j)); tt += 0.16; j += 1
SFX = {'bell': ('bell', -9, 2.5, 0), 'shutter': ('click', -16, 0.6, 0), 'tripod': ('click', -20, 0.3, 0), 'rec': ('beep', -20, 0.4, 0),
       'body_fall': ('body_fall', -10, 1.2, 0), 'crack': ('snap', -12, 0.6, 0), 'whoosh': ('whoosh', -12, 1.4, 0.3), 'boom': ('boom', -6, 3.5, 0),
       'hit': ('boom', -10, 2.5, 0), 'hit2': ('boom', -8, 3.0, 0), 'arena': ('boom', -7, 3.0, 0)}
for i, (t, typ, who) in enumerate(E):
    if typ in SFX:
        key, g, L, pre = SFX[typ]
        x = prep(by_title('bell', 'Boxing Bell'), L) if key == 'bell' else pick(key, i, L)
        place(fx, x, t - pre, db(g), PAN.get(who, 0) * 0.7)
        if typ == 'bell':
            place(fx, x, t + 0.45, db(g - 4), 0.0)
# атмосфера: зал (далёкие удары, гул), улица за окном, ночь, таймлапс, арена
bed(amb, 'amb_garage', 0.0, 21.0, db(-34), 1.0)
bed(amb, 'rain', 14.0, 20.8, db(-36), 2.0)
bed(amb, 'tick', 22.2, 24.6, db(-17), 0.3, 0)
bed(amb, 'crowd', 24.9, 30.0, db(-17), 0.5, 0, file=by_title('crowd', 'Arena Crowd'))
place(amb, prep(by_title('crowd', 'cheer arena'), 4.5), 26.1, db(-15))
# музыка: перкуссия зала → подъём → удар → оркестр арены → финальный аккорд
loop(mus, 'mus_pad', 'Dark Soul', 0, 21.5, db(-19), 0.8, 2)
loop(mus, 'mus_beat', 'Percussion', 2.0, 20.6, db(-15), 0.02, 0.4)
place(mus, prep(by_title('riser', ''), 1.8), 20.5, db(-14))
loop(mus, 'mus_beat', 'Percussion', 22.3, 24.9, db(-13), 0.02, 0.2)
loop(mus, 'mus_beat', 'Epic Orchestra', 24.95, 29.7, db(-12), 0.02, 1.5)
place(mus, prep(by_title('mus_beat', 'Epic_End')), 27.3, db(-11))
S.finish(fx + amb + mus)
