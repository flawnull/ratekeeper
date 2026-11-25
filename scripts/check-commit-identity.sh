#!/usr/bin/env bash
# Fails if any commit in the given range has an author or committer email
# that is not a no-reply address. Keeps personal addresses out of history.
#
# Usage: scripts/check-commit-identity.sh [<rev-range>]   (default: HEAD)
set -euo pipefail

range="${1:-HEAD}"
allowed='(@users\.noreply\.github\.com|^noreply@github\.com|^noreply@anthropic\.com)$'

bad="$(git log --format='%h %ae %ce' "$range" | while read -r sha author committer; do
  for email in "$author" "$committer"; do
    if ! [[ "$email" =~ $allowed ]]; then echo "$sha $email"; fi
  done
done)"

if [ -n "$bad" ]; then
  echo "Commits with a non-noreply author or committer email:"
  echo "$bad"
  echo "Set a noreply identity for this repo:"
  echo "  git config user.email <id>+<login>@users.noreply.github.com"
  exit 1
fi
echo "commit identity: ok ($(git rev-list --count "$range") commits checked)"
