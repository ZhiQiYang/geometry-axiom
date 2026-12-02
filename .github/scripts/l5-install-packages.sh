#!/bin/sh
# The only indexes are the checked-in fixed Ubuntu snapshot. APT verifies the
# archive signature and package hashes; do not add live or unsigned fallbacks.
set -eu
test "$#" -eq 3
test "$(dpkg --print-architecture)" = amd64
lock_dir=$1
release_lock=$2
index_dir=$3
mkdir -p -- "$lock_dir"
apt-get update
# A valid signature alone is insufficient: it could be another date's release.
# Bind the exact reviewed InRelease bytes before any version resolution.
(cd "$index_dir" && sha256sum --check --strict "$release_lock")
: > "$lock_dir/direct.lock"
set --
for package in python3 git build-essential nodejs ca-certificates; do
    version=$(apt-cache policy "$package" | sed -n 's/^  Candidate: //p')
    if [ -z "$version" ] || [ "$version" = '(none)' ]; then
        exit 2
    fi
    case "$version" in
        *[!0-9A-Za-z.+:~_-]*) exit 2 ;;
    esac
    set -- "$@" "$package=$version"
    printf '%s\n' "$package=$version" >> "$lock_dir/direct.lock"
done
DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends "$@"
dpkg-query -W -f='${Package}=${Version}\n' > "$lock_dir/installed.lock"
