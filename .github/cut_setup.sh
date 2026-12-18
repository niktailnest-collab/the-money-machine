#!/usr/bin/env bash
# Shared setup for the film cut jobs: system packages, Python packages, tools (LivePortrait only when $1 = "lp"),
# and the Kaggle outputs ($TAGS, later ones win; partial voice redos merge their timing file).
set -e
sudo apt-get update -qq && sudo apt-get install -y -qq ffmpeg libegl1 libgles2 libgl1 > /dev/null
pip install -q --index-url https://download.pytorch.org/whl/cpu torch
sudo apt-get install -y -qq libcairo2 fontconfig > /dev/null
pip install -q numpy scipy "opencv-python-headless<5" pyyaml rich onnxruntime mediapipe pillow soundfile huggingface_hub cairocffi
mkdir -p ~/.local/share/fonts && cp assets/fonts/*.ttf ~/.local/share/fonts/ && fc-cache -f > /dev/null  # (Poppins for drawn films)
mkdir -p tools
for i in 1 2 3 4; do  # the download sometimes comes back broken: retry, then insist
  rm -rf /tmp/r /tmp/r.zip
  curl -sSL --retry 3 -o /tmp/r.zip "$RHUBARB_URL" && unzip -q /tmp/r.zip -d /tmp/r && break
  sleep 15
done
mv /tmp/r/Rhubarb-Lip-Sync-1.14.0-Linux tools/rhubarb && test -x tools/rhubarb/rhubarb
curl -sSL -o tools/face_landmarker.task https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task
STYLE=$(python3 -c "import json,sys;print(json.load(open('episodes/$EP/storyboard.json')).get('style',''))" 2>/dev/null || true)
if [ "$1" = "lp" ] && [ "$STYLE" != "cartoon" ]; then  # (drawn films don't need the face animator)
  git clone -q --depth 1 https://github.com/KwaiVGI/LivePortrait tools/LivePortrait
  python -c "from huggingface_hub import snapshot_download; snapshot_download('KwaiVGI/LivePortrait', local_dir='tools/LivePortrait/pretrained_weights', allow_patterns=['liveportrait/*'])"
fi
mkdir -p out/k/out
for T in $TAGS; do
  rm -rf /tmp/k /tmp/kk
  gh release download "$T" --repo "$GITHUB_REPOSITORY" -p outputs.zip -D /tmp/k
  mkdir -p /tmp/kk && unzip -q /tmp/k/outputs.zip -d /tmp/kk
  python3 -c "
import json, os
old, new = 'out/k/out/voice/qc.json', '/tmp/kk/out/voice/qc.json'
if os.path.exists(old) and os.path.exists(new):
    m = json.load(open(old)); m.update(json.load(open(new))); json.dump(m, open(new, 'w'))
"
  cp -r /tmp/kk/out/. out/k/out/
done
echo "shots: $(ls out/k/out/shots | wc -l), voices: $(ls out/k/out/voice | wc -l)"
