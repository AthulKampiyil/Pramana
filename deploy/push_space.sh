#!/usr/bin/env bash
# Publish the current commit to the Hugging Face Space (the public app link).
#   bash deploy/push_space.sh <hf-user-or-org>/<space-name>
# Needs: `huggingface-cli login` (or git credentials for huggingface.co) on this machine. The token stays local.
# The Space gets the same files as GitHub plus a README header that tells Hugging Face how to run the app.
set -euo pipefail
SPACE=${1:?usage: bash deploy/push_space.sh <owner>/<space>}
cd "$(dirname "$0")/.."
TMP=$(mktemp -d)
git archive HEAD | tar -x -C "$TMP"
rm -f "$TMP/Submission.pdf"                      # large, not needed by the app
{ cat deploy/space_header.yml; echo; cat README.md; } > "$TMP/README.md"
cd "$TMP"
git init -q -b main
git add -A
git commit -q -m "Deploy $(git -C "$OLDPWD" rev-parse --short HEAD) from GitHub"
git push -f "https://huggingface.co/spaces/$SPACE" main
echo "pushed to https://huggingface.co/spaces/$SPACE"
