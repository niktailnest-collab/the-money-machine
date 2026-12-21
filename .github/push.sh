#!/usr/bin/env bash
# Commit what is staged and push it, retrying when another workflow pushed first (the conductor pushes often).
# Usage: bash .github/push.sh "commit message"
git config user.name "money-machines-bot"; git config user.email "bot@users.noreply.github.com"
# JSON files both sides changed are merged key by key (studio/jsonmerge.py, see .gitattributes), so another
# workflow's update to the same file (e.g. data/videos.json) is never silently lost
git config merge.mmjson.name "JSON merge by key"
git config merge.mmjson.driver "python3 \"$(pwd)/studio/jsonmerge.py\" %O %A %B"
git diff --cached --quiet && exit 0
git commit -qm "$1"
for i in 1 2 3 4 5 6; do
  if git pull --rebase --autostash -q -X theirs && git push -q; then exit 0; fi
  git rebase --abort 2>/dev/null || true
  sleep $((i * 7))
done
echo "push failed after 6 tries"; exit 1
