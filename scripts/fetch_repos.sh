#!/usr/bin/env bash
# Shallow-clone every public, non-fork repository of $1 into $2, and save the profile README (its
# tracker block lists the statements accepted upstream) as $2/../tracker.md. Needs git and gh (GH_TOKEN).
set -euo pipefail
OWNER="$1"; DEST="$2"; mkdir -p "$DEST"
: > "$DEST/../repos.txt"
for p in 1 2 3 4 5; do
  page=$(gh api "users/$OWNER/repos?type=owner&per_page=100&page=$p" --jq '.[]|select(.fork|not)|select(.private|not)|.name')
  [ -z "$page" ] && break
  printf '%s\n' "$page" >> "$DEST/../repos.txt"
done
[ -s "$DEST/../repos.txt" ] || { echo "no repositories listed"; exit 1; }
while read -r r; do
  git clone -q --depth 1 "https://github.com/$OWNER/$r" "$DEST/$r"
done < "$DEST/../repos.txt"
gh api "repos/$OWNER/$OWNER/contents/README.md" -H "Accept: application/vnd.github.raw" > "$DEST/../tracker.md"
grep -q "UPSTREAM-TRACKER:BEGIN" "$DEST/../tracker.md"    # refuse a profile page without its tracker block
echo "cloned $(wc -l < "$DEST/../repos.txt") repositories"
