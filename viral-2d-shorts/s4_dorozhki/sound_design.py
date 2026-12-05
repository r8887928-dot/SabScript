# Звук «Дорожек» по журналу событий: всплеск на каждый вход кисти (у каждого своя громкость и тембр), гул крытого бассейна,
# свисток старта, трибуны ликуют и расходятся, MOTIVATION стучит зубами и вылезает (капли, полотенце), EGO плюхается на спину,
# OBSESSION — судорога, свисток спасателя; раскрытие → торец бассейна раскрывается → открытое море: волны, чайки. −14 LUFS.
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..', 'lib'))
import numpy as np
import sound as S
from sound import db, pitch, place, h, pick, pool, bed, loop, prep, by_title, bursts
fx, amb, mus = S.init(HERE)
J = json.load(open('events.json')); E = J['events']
PAN = {'MOTIVATION': -0.35, 'EGO': -0.12, 'DISCIPLINE': 0.12, 'OBSESSION': 0.35, '': 0.0}
spl = pool('splash', 0.45, 0.04)
print('splashes', len(spl))
GAIN = {'MOTIVATION': -22, 'EGO': -25, 'DISCIPLINE': -21, 'OBSESSION': -19}
for i, (t, typ, who) in enumerate(E):
    k = h(f'{typ}{i}'); pan = PAN.get(who, 0)
    if typ == 'stroke' and spl:
        solo = who == 'DISCIPLINE' and t > 20.8
        if t > 20.8 and not solo: continue
        g = GAIN[who] + (5 if solo else 0) - (4 if who == 'DISCIPLINE' and 22.4 < t < 24.6 else 0)
        place(fx, pitch(spl[k % len(spl)], 0.9 + (k >> 8) % 25 / 100 + (0.15 if who == 'OBSESSION' else 0)), t, db(g), 0 if solo else pan)
SFX = {'start': ('whistle', -15, 0.8, 0, ''), 'cheer': ('cheer', -18, 1.6, 0.1, ''), 'crowd_leave': ('crowd_leave', -24, 1.8, 0, ''),
       'wall_touch': ('splash', -20, 0.4, 0, ''), 'shiver': ('chatter', -17, 1.6, 0, 'Teeth chattering'), 'climb': ('drip', -18, 1.5, 0, 'Dripping on Water'),
       'towel': ('cloth', -16, 0.7, 0.05, 'Towel Flapping'), 'flop': ('bigsplash', -16, 1.2, 0.05, 'Big Splash'),
       'cramp': ('grunt', -12, 0.8, 0, 'Injured'), 'whistle': ('whistle', -17, 1.0, 0, ''), 'rope': ('splash', -19, 0.5, 0, ''),
       'whoosh': ('whoosh', -12, 1.4, 0.3, ''), 'boom': ('boom', -7, 3.5, 0, ''), 'sea': ('bigsplash', -10, 2.2, 0.1, 'big wave'),
       'hit': ('boom', -10, 2.5, 0, ''), 'hit2': ('boom', -8, 3.0, 0, '')}
for i, (t, typ, who) in enumerate(E):
    if typ in SFX:
        key, g, L, pre, title = SFX[typ]
        x = prep(by_title(key, title), L) if title else pick(key, i, L)
        place(fx, x, t - pre, db(g), PAN.get(who, 0) * 0.7)
place(fx, pick('whoosh', 9, 1.2), 22.75, db(-13))                       # торец раскрывается
place(fx, pitch(prep(by_title('chatter', 'Teeth chattering'), 1.4), 1.1), 12.9, db(-21), PAN['MOTIVATION'])
bed(fx, 'tick', 22.4, 24.7, db(-19), 0.3)
# атмосфера: гул крытого бассейна (эхо, далёкие всплески) → море: волны, чайки, ночью тише
bed(amb, 'pool_amb', 0.0, 23.0, db(-29), 1.0, file=by_title('pool_amb', 'wellness'))
bed(amb, 'cheer', 2.0, 9.4, db(-36), 1.5, file=by_title('crowd_leave', 'Murmuring'))
bed(amb, 'seawaves', 22.7, 30.0, db(-22), 0.8, file=by_title('seawaves', 'Gentle ocean'))
bed(amb, 'seawaves', 22.7, 30.0, db(-30), 1.0, file=by_title('seawaves', 'Ocean Waves 1'))
for k, t in enumerate([25.9, 27.1, 28.6]): place(amb, pick('gulls', k, 1.5), t, db(-26), 0.4 - 0.3 * k)
# музыка: светлый пэд + перкуссия → подъём к раскрытию → оркестр на таймлапсе и в море → финальный аккорд
loop(mus, 'mus_pad', 'LightWaves', 0, 21.0, db(-20), 0.8, 1.5)
loop(mus, 'mus_beat', 'Percussion', 2.0, 20.6, db(-17), 0.3, 0.4)
place(mus, prep(by_title('riser', ''), 1.8), 20.5, db(-14))
loop(mus, 'mus_beat', 'Epic Orchestra', 22.3, 29.7, db(-12), 0.02, 1.5)
place(mus, prep(by_title('mus_beat', 'Epic_End')), 27.8, db(-11))
S.finish(fx + amb + mus)
