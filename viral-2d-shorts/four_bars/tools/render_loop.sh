#!/bin/bash
# Рендер диапазона кадров с автоперезапуском: Blender 4.0 (Embree) изредка падает при сборке BVH.
A=$1; B=$2; LOG=$3
cd "$(dirname "$0")/.."
for try in $(seq 1 30); do
  LIST=$(python3 -c "
import os
m=[str(i) for i in range($A,$B+1) if not (os.path.exists(f'frames/f{i:04d}.png') and os.path.getsize(f'frames/f{i:04d}.png')>1000)]
print(','.join(m))")
  [ -z "$LIST" ] && { echo "done $A-$B" >> $LOG; exit 0; }
  blender -b -noaudio -P main.py -- --frames "$LIST" --pct 100 --samples 8 --out frames >> $LOG 2>&1
done
