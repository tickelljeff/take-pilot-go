#!/usr/bin/env bash
# Back up Take-Pilot-Go (Quick-Takes-Go) to GitHub.
set -euo pipefail

cd "$(dirname "$0")/.."
PROJECT_ROOT="$PWD"

if ! command -v git >/dev/null; then
  echo "Install git first: sudo apt install git gh"
  exit 1
fi

if ! command -v gh >/dev/null; then
  echo "Install GitHub CLI first: sudo apt install gh"
  exit 1
fi

if ! gh auth status >/dev/null 2>&1; then
  echo "Log in to GitHub: gh auth login"
  exit 1
fi

REPO_NAME="${1:-take-pilot-go}"
VISIBILITY="${GITHUB_VISIBILITY:-private}"

if [[ ! -d .git ]]; then
  git init -b main
fi

git add -A
git status

if git diff --cached --quiet; then
  echo "Nothing new to commit."
else
  git commit -m "$(cat <<'EOF'
Back up Take-Pilot-Go recorder (broadcast meter, sessions, settings).

EOF
)"
fi

if ! git remote get-url origin >/dev/null 2>&1; then
  if [[ "$VISIBILITY" == "public" ]]; then
    gh repo create "$REPO_NAME" --public --source=. --remote=origin --push
  else
    gh repo create "$REPO_NAME" --private --source=. --remote=origin --push
  fi
  echo "Created and pushed: https://github.com/$(gh api user -q .login)/$REPO_NAME"
else
  git push -u origin main
  echo "Pushed to origin ($(git remote get-url origin))"
fi
