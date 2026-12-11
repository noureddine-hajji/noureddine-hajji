#!/usr/bin/env bash
# Vercel's "Ignored Build Step" (vercel.json `ignoreCommand`), owner 2026-12-07: consume less of the free plan.
#
# Vercel builds a deployment only when this script exits 1; exit 0 skips it. It skips a push ONLY when no file the site's
# function carries changed since the last successful deployment of the same branch (VERCEL_GIT_PREVIOUS_SHA): every
# changed path is outside suptracker/ (the project's root directory) or dropped by .vercelignore, read as Vercel reads it
# (from the repository root, with git's own ignore matcher). The harvest commits (reports, open days, salaries...) touch
# only ignored folders: they no longer rebuild the site. A preview (work branch) also skips a push that changed only data/.
# Any doubt (no previous deployment, a commit missing from the clone, git failing) BUILDS: a skipped build that was
# needed would leave the site behind its code. Red team: scripts/redteam_vercel_ignore.py (VI1-VI6).
set -u

build() { echo "vercel_ignore: build ($1)"; exit 1; }
skip() { echo "vercel_ignore: skip ($1)"; exit 0; }

[ "${SUPTRACKER_FORCE_BUILD:-}" = "1" ] && build "SUPTRACKER_FORCE_BUILD"
prev="${VERCEL_GIT_PREVIOUS_SHA:-}"
head="${VERCEL_IGNORE_HEAD:-HEAD}"   # the red team replays past pushes; Vercel never sets it
[ -n "$prev" ] || build "no previous deployment of this branch"
top=$(git rev-parse --show-toplevel 2>/dev/null) || build "not a git clone"
cd "$top" || build "cannot enter the clone"
git cat-file -e "${prev}^{commit}" 2>/dev/null || build "previous deployment's commit not in the clone"
[ -f suptracker/.vercelignore ] || build "no .vercelignore"

changed=$(mktemp) && kept=$(mktemp) && repo=$(mktemp -d) || build "no temporary file"
git diff --no-renames --name-only -z "$prev" "$head" -- suptracker > "$changed" || build "git diff failed"
[ -s "$changed" ] || skip "nothing under suptracker/ changed since ${prev:0:7}"

# git's matcher on a scratch repository whose .gitignore is .vercelignore: paths are read from the repository root, as Vercel does
# the rules of the commit being deployed (= the working tree on Vercel and in the workflow; the red team replays past heads)
git init -q "$repo" || build "cannot prepare the matcher"
git show "$head:suptracker/.vercelignore" > "$repo/.gitignore" 2>/dev/null || cp suptracker/.vercelignore "$repo/.gitignore" \
    || build "cannot prepare the matcher"
# -v -n: one record of four NUL-separated fields per path; an empty first field = no pattern matched = the file is deployed
git -C "$repo" check-ignore --no-index -z -v -n --stdin < "$changed" > "$kept"
[ $? -le 1 ] || build "git check-ignore failed"
n=0; code=0
while IFS= read -r -d '' src && IFS= read -r -d '' _line && IFS= read -r -d '' _pat && IFS= read -r -d '' path; do
  if [ -z "$src" ]; then
    n=$((n + 1))
    case "$path" in suptracker/data/*) ;; *) code=$((code + 1)) ;; esac
    [ "$n" -le 5 ] || [ "${VERCEL_IGNORE_ALL:-}" = "1" ] && echo "vercel_ignore: deployed file changed: $path"
  fi
done < "$kept"
[ "$n" -eq 0 ] && skip "only files outside the deployed function changed since ${prev:0:7}"
# A preview (a work branch) is rebuilt for code, never for data alone: the data workflow checks the warehouse and the
# function's size itself (scripts/data_gate.py, scripts/bundle.py), and the production branch always gets its data.
[ "${VERCEL_ENV:-}" = "preview" ] && [ "$code" -eq 0 ] && skip "preview: only data changed since ${prev:0:7}"
build "$n deployed file(s) changed since ${prev:0:7}"
