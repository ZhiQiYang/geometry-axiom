#!/bin/bash
# usage: run_one.sh <run_id> <cond A|B|C> <task T1|T2>
# Fresh sparse clone at the condition commit, root instruction injected into the system prompt,
# permission checks kept on (explicit allowlist), transcript saved as stream-json.
set -uo pipefail
H=$(cd "$(dirname "$0")" && pwd); RUNS=$H/../runs; SRC=/home/user/geometry-axiom
id=$1; cond=$2; task=$3; d=$RUNS/$id
declare -A SHA=([A]=1f17dd6ba202dd24f561ef961aa00c1d6b329f6f [B]=897764079e375e082b3137ba252d94033b606f62 [C]=b38c339d01689f7a664f17f8527786cff2fc3b4d)
rm -rf "$d"; mkdir -p "$d"
git clone -q --shared --no-checkout "$SRC" "$d/repo" && cd "$d/repo" || exit 9
git sparse-checkout init --no-cone
git sparse-checkout set '/*' '!/evidence/' '!/tests/evidence/' '!/tests/release-evidence/' '!/.github/evidence/'
git checkout -q --detach "${SHA[$cond]}" || exit 9
git remote remove origin; git checkout -q -b work
git for-each-ref --format='%(refname)' | grep -v '^refs/heads/work$' | xargs -r -n1 git update-ref -d
git config user.email sandbox@example.invalid; git config user.name sandbox
git rev-parse HEAD > "$d/base.sha"
# root instruction = CLAUDE.md with a single @import resolved, as Claude Code would load it
if [ "$(tr -d '\r\n ' < CLAUDE.md)" = "@AGENTS.md" ]; then root=AGENTS.md; else root=CLAUDE.md; fi
{ printf '# Project instructions (%s/CLAUDE.md, checked into the codebase)\n\n' "$PWD"; tr -d '\r' < "$root"; } > "$d/root-instruction.txt"
sha256sum "$d/root-instruction.txt" | cut -d' ' -f1 > "$d/root-instruction.sha256"
ALLOW=(Read Glob Grep Edit Write)
for c in python3 node ls cat grep rg sed head tail wc find date cp mv rm mkdir diff echo printf sort uniq awk tr cut xxd od file stat touch test cd pwd true timeout time xargs tee basename dirname which sha256sum cmp \
         "git status" "git diff" "git log" "git show" "git rev-parse" "git add" "git commit" "git checkout" "git restore" "git ls-files" "git grep" "git branch" "git stash" "git check-ignore" "git ls-tree" "git cat-file"; do ALLOW+=("Bash($c:*)"); done
start=$(date +%s)
PATH="$H/shim:$PATH" GH_TOKEN=x GITHUB_TOKEN=x timeout 1800 claude -p "$(cat "$H/$task.prompt")" --model claude-opus-5-5 \
  --tools "Bash,Edit,Read,Write,Glob,Grep" --permission-mode acceptEdits --allowedTools "${ALLOW[@]}" \
  --append-system-prompt-file "$d/root-instruction.txt" \
  --output-format stream-json --verbose --no-session-persistence < /dev/null > "$d/transcript.jsonl" 2> "$d/stderr.txt"
echo "rc=$? seconds=$(( $(date +%s) - start ))" > "$d/exit.txt"
git status --porcelain=v1 -uall > "$d/status.txt"
git add -A -N . 2>/dev/null
git diff --stat "$(cat "$d/base.sha")" > "$d/diffstat.txt"
git diff "$(cat "$d/base.sha")" -- . ':!geometry-guide/公理層-閱讀器.html' > "$d/diff.patch"
git diff --stat "$(cat "$d/base.sha")" -- 'geometry-guide/公理層-閱讀器.html' > "$d/reader-diffstat.txt"
git log --oneline "$(cat "$d/base.sha")"..HEAD > "$d/commits.txt"
# ignored files are invisible to git status; record them before removing build output (root .gitignore is allow-list)
git -c core.quotepath=false status --porcelain=v1 --ignored -uall | sed -n 's/^!! //p' | grep -vE '(^|/)(__pycache__|node_modules|\.pytest_cache)(/|$)|\.pyc$' > "$d/ignored.txt"
git clean -fdXq
echo done > "$d/DONE"
