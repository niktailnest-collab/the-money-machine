#!/usr/bin/env bash
# Poll a Kaggle notebook until it finishes or MINUTES pass (a clock deadline, not a count of polls, so the GitHub
# job can't hit its own time limit first). Writes done=true|false to GITHUB_OUTPUT.
SLUG="$1"; MINUTES="${2:-320}"
END=$((SECONDS + MINUTES * 60))
while [ "$SECONDS" -lt "$END" ]; do
  S=$(timeout 60 kaggle kernels status "${KAGGLE_USERNAME}/${SLUG}" 2>&1 || true)
  echo "$(date +%H:%M) $S"
  # only the notebook's own final states count (an HTTP error from the status call is not "finished")
  if echo "$S" | grep -qE 'has status "?(KernelWorkerStatus\.)?(COMPLETE|ERROR|CANCEL[A-Z_]*)'; then
    echo "done=true" >> "$GITHUB_OUTPUT"; exit 0
  fi
  sleep 60
done
echo "done=false" >> "$GITHUB_OUTPUT"
