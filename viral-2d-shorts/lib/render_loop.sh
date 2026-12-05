#!/bin/bash
# Рендер диапазона кадров проекта с автоперезапуском (Blender 4.0/Embree изредка падает при сборке BVH).
# render_loop.sh <папка_проекта> <A> <B> <лог>
P=$1; A=$2; B=$3; LOG=$4; cd "$P"
for try in $(seq 1 40); do
  LIST=$(python3 -c "
import os
m=[str(i) for i in range($A,$B+1) if not (os.path.exists(f'frames/f{i:04d}.png') and os.path.getsize(f'frames/f{i:04d}.png')>1000)]
print(','.join(m))")
  [ -z "$LIST" ] && { echo "done $A-$B" >> $LOG; exit 0; }
  blender -b -noaudio -P main.py -- --frames "$LIST" --pct 100 --samples 8 --out frames >> $LOG 2>&1
done
