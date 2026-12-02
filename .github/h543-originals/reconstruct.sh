set -euo pipefail
export LC_ALL=C.UTF-8
main=16f64b652bf9100c8db1d563dbba5b1c7f42a459
pr=b749e9ad8b1f7773008f772ed2319c3a2db1a1ed
out="$RUNNER_TEMP/provenance"; mkdir -p "$out"
exec > >(tee "$out/reconstruction.log") 2>&1
orig="$GITHUB_WORKSPACE/driver/.github/h543-originals"
(cd "$orig"; sha256sum -c SHA256SUMS)
test "$(git rev-parse HEAD)" = "$pr"
git cat-file -e "$main^{commit}"
test "$(git merge-base "$main" "$pr")" = 43d7e01f98515d894cbd3a539391efcb0cc51e7c
git config user.name 'Codex'
git config user.email 'codex@users.noreply.github.com'
git config core.autocrlf false
export GIT_AUTHOR_DATE='2026-12-02T14:36:00Z' GIT_COMMITTER_DATE='2026-12-02T14:36:00Z'
aux="$RUNNER_TEMP/main-tools"; git worktree add --detach --no-checkout "$aux" "$main"
git -C "$aux" checkout "$main" -- .github/scripts
python3 -B "$aux/.github/scripts/evidence_records.py" migrate --root . | tee "$out/migrate.json"
test -z "$(git ls-files --others --exclude-standard | grep -v '^.github/evidence/mutations/' || true)"
git add .github/evidence/mutations
git diff --cached --exit-code -- . ':(exclude).github/evidence/mutations/**'
git diff --cached --name-status > "$out/migration.paths"
git commit --allow-empty -m 'chore: verify the immutable store before the H1 main merge'
record() { git branch "$1" HEAD; printf '%s %s\n' "$1" "$(git rev-parse HEAD)" >> "$out/refs"; }
record h543-migration
rc=0; git merge --no-ff --no-commit "$main" || rc=$?
test "$rc" = 1
git diff --name-only --diff-filter=U > "$out/unmerged.txt"
diff -u <(printf '%s\n' geometry-web/framing_template_bridge.inc tests/test_unittest_runner.py) "$out/unmerged.txt"
cp "$orig/framing_template_bridge.inc" geometry-web/framing_template_bridge.inc
cp "$orig/test_unittest_runner.py" tests/test_unittest_runner.py
git add geometry-web/framing_template_bridge.inc tests/test_unittest_runner.py
echo "M tree $(git write-tree)"; test "$(git write-tree)" = 9a78c3f4e91075c4cf4e1d275e7ad2c17ccbe594
git commit -m 'Merge main into H1 and preserve framing and registry paths'
record h543-merge
apply_stage() {
  local patch="$1" expect="$2" branch="$3" message="$4"
  git apply --index --check "$orig/$patch"
  git apply --index "$orig/$patch"
  git diff --cached --check
  echo "$branch tree $(git write-tree)"; test "$(git write-tree)" = "$expect"
  git commit -m "$message"
  record "$branch"
}
apply_stage H1-main-reconnect-T.patch ffb689fc8c1881eff64dc8d7c9442db2b6b8df00 h543-t 'test: cover existing-panel and source-face refusals on merged H1'
apply_stage H1-main-reconnect-P.patch d6ea8853a69f9a110234ed768fa4b5dc09ae74c8 h543-p 'fix: report the native source face in capacity refusals'
apply_stage G2-6-T.patch 2c68e927348afeefe9c82f3d1e7b49483289535a h543-g2 'test: distinguish capacity from other native failures after the H1 merge'
test -z "$(git status --porcelain)"
git bundle create "$out/543-candidate.bundle" h543-migration h543-merge h543-t h543-p h543-g2 "^$main" "^$pr"
git bundle verify "$out/543-candidate.bundle"
sha256sum "$out/543-candidate.bundle" | tee "$out/bundle.sha256"
cat "$out/refs"
