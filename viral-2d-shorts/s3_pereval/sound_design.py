# Звук «Перевала» по журналу событий: шорох цепи у каждого, переключение передач на старте, жужжание дрона,
# писк батареи, отключение и падение дрона, тормоза, свободный ход колеса, обрыв цепи и авария, падение велосипеда,
# таймлапс ночи (часы, ветер), вершина: ветер, флаг, удар. −14 LUFS.
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..', 'lib'))
import numpy as np
import sound as S
from sound import db, pitch, place, h, pick, pool, bed, loop, prep, by_title, bursts
fx, amb, mus = S.init(HERE)
R2 = os.path.join(HERE, '..', 's2_ring') + '/'                      # обрыв цепи — звуки цепи и щелчка из «Ринга»
for x in json.load(open(R2 + 'snd/sources.json')):
    if x['key'] in ('snap', 'chain'):
        y = dict(x, file=R2 + x['file']); S.src.append(y); S.byk.setdefault(x['key'], []).append(y)
J = json.load(open('events.json')); E = J['events']; QUIT = J['quit']
PAN = {'MOTIVATION': -0.35, 'EGO': -0.12, 'DISCIPLINE': 0.12, 'OBSESSION': 0.35, '': 0.0}
END = {'MOTIVATION': 10.4, 'EGO': 10.3, 'OBSESSION': 14.2, 'DISCIPLINE': 25.0}
# шорох цепи: у каждого своя петля, пока крутит педали
spin = by_title('gear', 'Chain Spinning')
for k, (who, g) in enumerate([('MOTIVATION', -33), ('EGO', -35), ('OBSESSION', -31), ('DISCIPLINE', -31)]):
    bed(fx, 'gear', 1.95, END[who], db(g), 0.4, file=spin)
for k, who in enumerate(['DISCIPLINE', 'OBSESSION', 'MOTIVATION', 'EGO']):         # щелчки переключателя на старте
    place(fx, pick('gear', k, 0.35), 2.1 + 0.18 * k, db(-24), PAN[who])
breaths = pool('breath', 0.7)
for j, t in enumerate(np.arange(4.0, 14.0, 1.25)):                                  # одержимый дышит тяжело
    if breaths: place(fx, breaths[j % len(breaths)], t, db(-30), PAN['OBSESSION'])
for j, t in enumerate(np.arange(6.0, 20.0, 2.6)):                                    # дисциплина — ровно
    if breaths: place(fx, pitch(breaths[(j + 3) % len(breaths)], 1.05), t, db(-34), PAN['DISCIPLINE'])
# дрон над EGO: жужжит до отключения
dr = prep(by_title('drone', 'drone flying'))
if dr is not None:
    L = int(9.9 * S.SR); y = np.concatenate([dr] * (L // dr.shape[1] + 2), 1)[:, :L]; y[:, :S.SR] *= np.linspace(0, 1, S.SR)
    y[:, -int(0.35 * S.SR):] *= np.linspace(1, 0, int(0.35 * S.SR)) ** 2; place(fx, y, 0.0, db(-29), PAN['EGO'])
for i, (t, typ, who) in enumerate(E):
    pan = PAN.get(who, 0)
    if typ == 'beep':
        for k in range(3): place(fx, pick('beep', 1, 0.25), t + 0.32 * k, db(-24), pan)
    elif typ == 'power_off': place(fx, pick('power_off', 2, 1.0), t, db(-17), pan)
    elif typ == 'drone_crash':
        place(fx, pick('whoosh', 4, 0.6), t - 0.45, db(-22), pan)
        place(fx, prep(by_title('plastic_crash', 'Plastic Crash'), 1.2), t, db(-13), pan)
    elif typ == 'brake': place(fx, pick('bikebrake', i, 1.1), t, db(-18 if who != 'DISCIPLINE' else -15), pan)
    elif typ == 'freewheel': place(fx, prep(by_title('freewheel', 'Freewheel clicks'), 2.6), t, db(-22), pan - 0.2)
    elif typ == 'chain_snap':
        place(fx, pick('snap', 0, 0.5), t, db(-11), pan); place(fx, pick('chain', 1, 0.8), t + 0.04, db(-17), pan)
        place(fx, pitch(prep(by_title('freewheel', 'Freewheel clicks'), 0.8), 1.4), t + 0.1, db(-21), pan)
    elif typ == 'crash':
        place(fx, prep(by_title('bikecrash', 'crash 4'), 1.4), t, db(-10), pan); place(fx, pick('body_fall', 1, 1.0), t + 0.12, db(-13), pan)
        place(fx, pick('grunt', 3, 0.6), t - 0.05, db(-22), pan)
    elif typ == 'bike_fall': place(fx, prep(by_title('bikecrash', 'crash 1' if who == 'EGO' else 'crash 3'), 1.2), t, db(-16), pan)
SFX = {'start': ('whistle', -16, 0.8, 0), 'whoosh': ('whoosh', -12, 1.4, 0.3), 'boom': ('boom', -7, 3.5, 0),
       'summit': ('boom', -9, 3.0, 0), 'hit': ('boom', -10, 2.5, 0), 'hit2': ('boom', -8, 3.0, 0)}
for i, (t, typ, who) in enumerate(E):
    if typ in SFX:
        key, g, L, pre = SFX[typ]; place(fx, pick(key, i, L), t - pre, db(g), 0)
# таймлапс: часы и ускоренный шорох цепи, ветер растёт
bed(fx, 'tick', 22.4, 24.7, db(-18), 0.3)
place(fx, pitch(prep(spin, 2.6), 1.6), 22.4, db(-22))
# атмосфера: горный ветер (растёт с высотой), птицы внизу, ночь на таймлапсе, флаг на вершине
bed(amb, 'birds', 0.0, 12.0, db(-34), 1.5)
bed(amb, 'wind_mtn', 0.0, 20.8, db(-36), 2.0, file=by_title('wind_mtn', 'Strong Wind Sound Scape'))
bed(amb, 'amb_night', 22.3, 24.8, db(-30), 0.6)
bed(amb, 'wind_mtn', 22.3, 30.0, db(-27), 1.0, file=by_title('wind_mtn', 'Strong Wind Sound Scape'))
bed(amb, 'flag', 24.8, 30.0, db(-28), 0.8, file=by_title('flag', 'flag.wav'))
# музыка: светлый пэд и арпеджио в подъёме → подъём к раскрытию → оркестр на таймлапсе и вершине → финальный аккорд
loop(mus, 'mus_pad', 'LightWaves', 0, 21.0, db(-20), 0.8, 1.5)
loop(mus, 'mus_lead', 'Arpeggio Loop 19', 2.0, 20.6, db(-21), 0.3, 0.5)
loop(mus, 'mus_beat', 'Percussion', 6.0, 20.6, db(-18), 1.0, 0.4)
place(mus, prep(by_title('riser', ''), 1.8), 20.5, db(-14))
loop(mus, 'mus_beat', 'Epic Orchestra', 22.3, 29.7, db(-12), 0.02, 1.5)
place(mus, prep(by_title('mus_beat', 'Epic_End')), 27.8, db(-11))
S.finish(fx + amb + mus)
