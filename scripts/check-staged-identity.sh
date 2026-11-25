#!/usr/bin/env bash
# pre-commit hook: refuse to commit unless this repo's configured email is a
# no-reply address, so a personal address never reaches the history.
set -euo pipefail

email="$(git config user.email || true)"
if ! [[ "$email" =~ @users\.noreply\.github\.com$ ]]; then
  echo "git user.email is '${email:-unset}', which is not a GitHub no-reply address."
  echo "Run: git config user.email <id>+<login>@users.noreply.github.com"
  exit 1
fi
