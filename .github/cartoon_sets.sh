#!/usr/bin/env bash
# Drawn (cartoon) films' Shorts are drawn again upright (studio/trailer.py cartoon_director): that needs cairo, the
# fonts and the film's painted sets from its Kaggle releases (data/state.json kaggle_tags). Sets KDIR for the next
# steps. Other films: nothing to do. If the sets are gone, trailer.py crops the film's own picture instead.
STYLE=$(python3 -c "import json;print(json.load(open('episodes/$EP/storyboard.json')).get('style',''))" 2>/dev/null || true)
[ "$STYLE" = "cartoon" ] || exit 0
sudo apt-get install -y -qq libcairo2 fontconfig > /dev/null
pip install -q cairocffi
mkdir -p ~/.local/share/fonts && cp assets/fonts/*.ttf ~/.local/share/fonts/ && fc-cache -f > /dev/null
mkdir -p k/out
TAGS=$(python3 -c "import json;print(' '.join(json.load(open('data/state.json'))['videos'].get('$EP', {}).get('kaggle_tags', [])))" 2>/dev/null || true)
for T in $TAGS; do  # (later ones win, as in the cut)
  rm -rf /tmp/kz
  gh release download "$T" --repo "$GITHUB_REPOSITORY" -p outputs.zip -D /tmp/kz && (cd /tmp/kz && unzip -q -o outputs.zip) \
    && cp -r /tmp/kz/out/. k/out/ || echo "Kaggle release $T is gone"
done
echo "KDIR=$PWD/k/out" >> "$GITHUB_ENV"
echo "sets: $(ls k/out/shots 2>/dev/null | wc -l)"
