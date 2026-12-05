# Звук «Вершины» по журналу событий: шлепок ладони по зацепу на каждый перехват (у каждого своя громкость), карабины
# и шорох верёвки у DISCIPLINE, MOTIVATION смотрит вниз — сердце и дыхание, EGO — телефон, затвор, тон «нет сети»,
# OBSESSION — рывок, крик, осыпь, рывок верёвки, «головокружение»; раскрытие → ветер высоты, облака, орёл на вершине. −14 LUFS.
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..', 'lib'))
import numpy as np
import sound as S
from sound import db, pitch, place, h, pick, pool, bed, loop, prep, by_title, bursts
fx, amb, mus = S.init(HERE)
R3 = os.path.join(HERE, '..', 's3_pereval') + '/'                    # горный ветер — из «Перевала»
for x in json.load(open(R3 + 'snd/sources.json')):
    if x['key'] == 'wind_mtn':
        y = dict(x, file=R3 + x['file']); S.src.append(y); S.byk.setdefault(x['key'], []).append(y)
J = json.load(open('events.json')); E = J['events']
PAN = {'MOTIVATION': -0.35, 'EGO': -0.12, 'DISCIPLINE': 0.12, 'OBSESSION': 0.35, '': 0.0}
T_EXP0, TL0, TL1 = 20.8, 22.4, 24.6

# перехваты: шлепок ладони по камню (+ изредка хлопок магнезии)
pat = bursts(by_title('grab', 'patting rock'), 0.3, 0.45, 0.02)
clap = pool('clap', 0.3, 0.02)
print('pats', len(pat), 'claps', len(clap))
GAIN = {'MOTIVATION': -23, 'EGO': -27, 'DISCIPLINE': -22, 'OBSESSION': -20}
for i, (t, typ, who) in enumerate(E):
    k = h(f'{typ}{i}')
    if typ != 'grab' or not pat: continue
    solo = who == 'DISCIPLINE' and t > T_EXP0
    if t > T_EXP0 and not solo: continue
    g = GAIN[who] + (4 if solo else 0) - (5 if TL0 < t < TL1 else 0)
    place(fx, pitch(pat[k % len(pat)], 0.85 + (k >> 8) % 30 / 100), t, db(g), 0 if solo else PAN[who])
    if clap and k % 7 == 0 and not TL0 < t < TL1: place(fx, pitch(clap[(k >> 4) % len(clap)], 1.3), t + 0.12, db(g - 9), PAN[who])

# DISCIPLINE: щёлкает карабины оттяжек, протягивает верёвку
for k, t in enumerate([4.2, 8.6, 12.9, 17.3, 20.1]):
    place(fx, pick('carabiner', k, 0.8), t, db(-22), PAN['DISCIPLINE'])
    place(fx, prep(by_title('rope', 'Through Hand'), 1.1), t - 0.5, db(-27), PAN['DISCIPLINE'])

SFX = {'start': ('whistle', -16, 0.8, 0, ''), 'phone': ('notif', -21, 0.8, 0, ''), 'shutter': ('shutter', -15, 0.6, 0, ''),
       'error': ('error', -20, 1.7, 0, 'SITs 1'), 'jump': ('grunt', -14, 0.6, 0.05, ''), 'slip': ('scream', -11, 1.3, 0, 'male scream 1'),
       'catch': ('ropecatch', -13, 0.9, 0, 'Whip.mp3'), 'whoosh': ('whoosh', -12, 1.4, 0.3, ''), 'boom': ('boom', -7, 3.5, 0, ''),
       'summit': ('body_fall', -18, 0.5, 0, ''), 'win': ('eagle', -17, 2.4, 0, 'Bald Eagle'), 'hit': ('boom', -10, 2.5, 0, ''), 'hit2': ('boom', -8, 3.0, 0, '')}
for i, (t, typ, who) in enumerate(E):
    if typ in SFX:
        key, g, L, pre, title = SFX[typ]
        x = prep(by_title(key, title), L) if title else pick(key, i, L)
        place(fx, x, t - pre, db(g), PAN.get(who, 0) * 0.7)
    if typ == 'lower':                                                  # спуск: верёвка бежит через спусковое
        place(fx, prep(by_title('rope', 'Through Hand'), 1.6), t, db(-19), PAN[who])
        place(fx, pick('carabiner', 7 + i, 0.7), t - 0.15, db(-20), PAN[who])
# MOTIVATION смотрит вниз: сердце, частое дыхание
place(fx, prep(by_title('heartbeat', 'Four Heartbeats'), 1.6), 8.35, db(-14), PAN['MOTIVATION'] * 0.5)
for k, t in enumerate([8.5, 8.95, 9.4]): place(fx, pick('breath', k, 0.5), t, db(-19), PAN['MOTIVATION'])
# EGO: телефон гаснет на спуске
place(fx, pick('power_off', 1, 1.0), 9.55, db(-22), PAN['EGO'])
# OBSESSION: осыпь из-под ног, свист падения, рывок верёвки, головокружение
place(fx, prep(by_title('rockfall', 'avl05'), 1.4), 13.95, db(-21), PAN['OBSESSION'])
place(fx, pick('whoosh', 4, 0.6), 14.0, db(-16), PAN['OBSESSION'])
place(fx, prep(by_title('rope', 'Ropeswoosh'), 0.6), 14.4, db(-17), PAN['OBSESSION'])
place(fx, prep(by_title('dizzy', 'Dizzy 01'), 2.0), 14.85, db(-19), PAN['OBSESSION'])
# таймлапс: тиканье и шорох облаков
bed(fx, 'tick', 22.4, 24.7, db(-19), 0.3)
place(fx, pick('whoosh', 2, 1.2), 22.9, db(-17)); place(fx, pick('whoosh', 3, 1.2), 23.8, db(-18))
# атмосфера: птицы внизу, горный ветер (сильнее на высоте)
bed(amb, 'birds', 0.0, 20.8, db(-31), 1.5)
bed(amb, 'wind_mtn', 0.0, 21.0, db(-31), 1.5, file=by_title('wind_mtn', 'Strong wind in trees'))
bed(amb, 'wind_mtn', 20.6, 30.0, db(-23), 1.2, file=by_title('wind_mtn', 'Strong Wind Sound Scape'))
# музыка: светлый пэд + перкуссия → подъём к раскрытию → оркестр на таймлапсе и вершине → финальный аккорд
loop(mus, 'mus_pad', 'LightWaves', 0, 21.0, db(-20), 0.8, 1.5)
loop(mus, 'mus_beat', 'Percussion', 2.0, 20.6, db(-15.5), 0.3, 0.4)
place(mus, prep(by_title('riser', ''), 1.8), 20.5, db(-14))
loop(mus, 'mus_beat', 'Epic Orchestra', 22.3, 29.7, db(-12), 0.02, 1.5)
place(mus, prep(by_title('mus_beat', 'Epic_End')), 27.8, db(-11))
S.finish(fx + amb + mus)
