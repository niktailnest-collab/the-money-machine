#!/usr/bin/env bash
# Poll a Kaggle notebook until it finishes or MINUTES pass. Writes done=true|false to GITHUB_OUTPUT.
SLUG="$1"; MINUTES="${2:-340}"
for i in $(seq 1 "$MINUTES"); do
  S=$(kaggle kernels status "${KAGGLE_USERNAME}/${SLUG}" 2>&1 || true)
  echo "$(date +%H:%M) $S"
  if echo "$S" | grep -qiE "complete|error|cancel"; then
    echo "done=true" >> "$GITHUB_OUTPUT"; exit 0
  fi
  sleep 60
done
echo "done=false" >> "$GITHUB_OUTPUT"
