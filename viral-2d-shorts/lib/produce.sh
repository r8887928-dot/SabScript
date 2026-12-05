#!/bin/bash
# Финальный рендер в 4 потока + проверка битых PNG + сборка MP4 со звуком + лист кадров.
# produce.sh <папка_проекта> <имя_mp4>
P=$(cd "$1" && pwd); NAME=$2; L=$(dirname "$0"); cd "$P"; mkdir -p frames final check
for pass in 1 2 3; do
  for r in "0 224" "225 449" "450 674" "675 899"; do set -- $r; setsid nohup bash $L/render_loop.sh "$P" $1 $2 loop_$1.log >/dev/null 2>&1 & done
  wait
  BAD=$(python3 -c "
from PIL import Image
import os
b=[]
for i in range(900):
    p=f'frames/f{i:04d}.png'
    try: Image.open(p).load()
    except Exception: b.append(i); os.path.exists(p) and os.remove(p)
print(len(b))")
  [ "$BAD" = "0" ] && break
done
ffmpeg -v error -y -framerate 30 -i frames/f%04d.png -i snd/mix.wav -map 0:v -map 1:a -c:a aac -b:a 192k -ar 48000 -shortest -c:v libx264 -crf 18 -preset medium -pix_fmt yuv420p -movflags +faststart final/$NAME
ffmpeg -v error -y -i final/$NAME -vf "select='not(mod(n\,75))',scale=270:-1,tile=6x2" -frames:v 1 check/sheet.jpg
echo PRODUCED
