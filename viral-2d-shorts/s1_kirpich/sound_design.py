# Звук «По кирпичу» по журналу событий (events.json): стук кирпичей и мастерка, хлопки, гром и дождь, фасад и ветер,
# обрушение стены, таймлапс стройки, чай. Музыка с развитием. Громкость −14 LUFS.
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..', 'lib'))
import numpy as np
import sound as S
from sound import db, pitch, place, h, pick, pool, bed, loop, prep, by_title
fx, amb, mus = S.init(HERE)
E = json.load(open('events.json'))['events']
PAN = {'MOTIVATION': -0.35, 'EGO': -0.12, 'DISCIPLINE': 0.12, 'OBSESSION': 0.35, '': 0.0}
bricks, trowel, claps, breaths = pool('brick', 0.5, 0.03), pool('trowel', 0.5, 0.03), pool('clap', 0.4, 0.01), pool('breath', 0.8)
cups, creaks = pool('cup', 0.5, 0.02), pool('creak', 0.9, 0.05)
print('pools', len(bricks), len(trowel), len(claps), len(breaths), len(cups), len(creaks))
n = {}
for i, (t, typ, who) in enumerate(E):
    k = h(f'{typ}{i}'); pan = PAN.get(who, 0); solo = who == 'DISCIPLINE' and 20.8 < t < 26.7
    if t > 20.8 and who not in ('DISCIPLINE', ''): continue
    if typ == 'pick' and bricks:
        place(fx, pitch(bricks[k % len(bricks)], 1.15 + (k >> 8) % 10 / 100), t, db(-27 if not solo else -21), 0 if solo else pan)
    elif typ == 'place' and bricks:
        n[who] = n.get(who, 0) + 1
        g = {'MOTIVATION': -18, 'EGO': -18, 'DISCIPLINE': -17, 'OBSESSION': -19}[who] + (5 if solo else 0)
        place(fx, pitch(bricks[(k >> 3) % len(bricks)], 0.95 + (k >> 9) % 12 / 100), t, db(g), 0 if solo else pan)
        if trowel and (who == 'DISCIPLINE' or n[who] % 3 == 0):      # мастерок подравнивает раствор
            place(fx, trowel[(k >> 5) % len(trowel)], t + 0.12, db(-26 if not solo else -20), 0 if solo else pan)
        if who == 'DISCIPLINE' and breaths:
            place(fx, pitch(breaths[k % len(breaths)], 0.92), t + 0.05, db(-27 if not solo else -21), 0 if solo else pan)
    elif typ == 'clap' and claps:
        place(fx, pitch(claps[k % len(claps)], 1 + ((k >> 8) % 10) / 100), t, db(-15), pan)
    elif typ == 'board_up':
        if creaks: place(fx, creaks[k % len(creaks)], t + 0.1, db(-15), pan)
        place(fx, pick('hammer', 1, 0.6), t + 0.75, db(-18), pan)
    elif typ == 'wobble':
        if creaks:
            for j, dt in enumerate((0.0, 0.18, 0.33)): place(fx, pitch(creaks[(k + j) % len(creaks)], 1.1 + 0.1 * j), t + dt, db(-14), pan)
    elif typ == 'collapse':
        place(fx, pick('rubble', 2, 2.6), t, db(-6), pan)
        for j in range(6):
            if bricks: place(fx, pitch(bricks[(k + j) % len(bricks)], 0.8 + 0.05 * j), t + 0.12 + j * 0.07, db(-14), pan)
    elif typ == 'build_fast' and bricks:        # таймлапс: стук всё чаще и выше
        tt, j = t, 0
        while tt < 24.6:
            place(fx, pitch(bricks[j % len(bricks)], 1.25 + 0.4 * (tt - t) / 2.2), tt, db(-22 + 3 * (tt - t) / 2.2), 0.25 * np.sin(j))
            tt += 0.11 - 0.05 * (tt - t) / 2.2; j += 1
SFX = {'start': ('whistle', -10, 1.2, 0), 'thunder': ('thunder', -11, 4, 0), 'shutter': ('shutter', -15, 0.6, 0),
       'wind': ('wind', -11, 1.8, 0.2), 'thud': ('wood_fall', -8, 1.2, 0), 'hit': ('body_fall', -11, 1.0, 0),
       'whoosh': ('whoosh', -12, 1.4, 0.3), 'boom': ('boom', -6, 3.5, 0), 'hit2': ('boom', -7, 3.0, 0)}
for i, (t, typ, who) in enumerate(E):
    if typ in SFX:
        if typ == 'hit' and who == '': key, g, L, pre = 'boom', -9, 2.5, 0
        else: key, g, L, pre = SFX[typ]
        place(fx, pick(key, i, L), t - pre, db(g), PAN.get(who, 0) * 0.7)
qs = json.load(open('events.json'))
# чай: кружка звякает, когда садится и на глотках
for t, g in ((25.0, -18), (27.45, -17), (29.05, -17)):
    if cups: place(fx, cups[int(t * 10) % len(cups)], t, db(g), 0.1)
# атмосфера: двор и далёкая стройка, дождь у MOTIVATION, ветер у EGO, ночь, сезоны, утро
bed(amb, 'birds', 0.0, 8.8, db(-29), 1.0, 0)
for j, t in enumerate(np.arange(3.0, 20.0, 2.9)): place(amb, pick('hammer', j, 0.8), t, db(-33), -0.6 + 0.4 * (j % 4))
bed(amb, 'rain', 9.2, 21.6, db(-27), 1.5)
bed(amb, 'wind', 13.4, 16.0, db(-30), 0.8)
bed(amb, 'amb_night', 16.5, 21.8, db(-33), 1.5)
bed(amb, 'tick', 22.2, 25.95, db(-17), 0.3, 0)
bed(amb, 'leaves', 22.8, 24.2, db(-22), 0.4, 0)
bed(amb, 'snow', 23.95, 25.4, db(-21), 0.4, 2)
bed(amb, 'birds', 25.4, 30.0, db(-21), 0.8, 1)
# музыка: пад → перкуссия → подъём → удар → оркестр → финальный аккорд
loop(mus, 'mus_pad', 'Dark Soul', 0, 21.5, db(-18), 0.8, 2)
loop(mus, 'mus_beat', 'Percussion', 2.0, 20.6, db(-16), 0.02, 0.4)
place(mus, prep(by_title('riser', ''), 1.8), 20.5, db(-14))
loop(mus, 'mus_beat', 'Epic Orchestra', 22.3, 29.7, db(-13), 0.02, 1.5)
place(mus, prep(by_title('mus_beat', 'Epic_End')), 27.2, db(-11))
S.finish(fx + amb + mus)
