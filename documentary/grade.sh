#!/bin/bash
# grade.sh IN START DUR OUT [Y 0..1] - archive film to 1080p in the channel's ink-on-paper palette:
# crop to 16:9, clean, enlarge, map greys to ink green -> paper, a fine line screen like print, light grain.
set -e; IN=$1; S=$2; D=$3; OUT=$4; Y=${5:-0.45}; T=/tmp/mm_screen.png
[ -f $T ] || python3 -c "
import numpy as np, cv2
y=np.arange(1080)[:,None]; x=np.arange(1920)[None]; a=128+26*np.sin((y+x*0.0)*2*np.pi/5.0)
cv2.imwrite('$T', np.repeat(np.broadcast_to(a,(1080,1920))[...,None],3,2).astype('uint8'))"
ffmpeg -v error -y -ss $S -i "$IN" -loop 1 -i $T -t $D -filter_complex "[0]fps=24,crop=iw*0.95:iw*0.95*9/16:(iw-ow)/2:(ih-oh)*$Y,hqdn3d=3:2:4:4,format=gray,normalize=blackpt=black:whitept=white:smoothing=24:strength=0.75,scale=1920:1080:flags=lanczos,unsharp=7:7:0.9,format=gbrp,curves=r='0/0.02 0.35/0.17 0.7/0.62 1/0.95':g='0/0.06 0.35/0.30 0.7/0.72 1/0.965':b='0/0.045 0.35/0.23 0.7/0.60 1/0.88'[f];[1]format=gbrp[s];[f][s]blend=all_mode=softlight:all_opacity=0.85:shortest=1,noise=alls=10:allf=t,format=yuv420p" -t $D -r 24 -an -c:v libx264 -preset medium -crf 15 -g 12 "$OUT"
