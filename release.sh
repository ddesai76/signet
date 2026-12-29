#!/usr/bin/env bash

# release.sh:     BUMP, CHECK, COMMIT, TAG AND PUSH A SIGNET RELEASE
# AUTHOR:         DANIEL DESAI
# UPDATED:        2026-12-29
# VERSION:        26.b.0.1.9.12
#
# ./release.sh <version> ["commit message"], from main with the release's work in place (Linux: GNU sed). <version> is a beta,
# 26.b.0.1.N[.M] (PyPI 26.0b(N*10+M)), or a stable release, A.B.C.D: 26.0.1.9 (PyPI 26.0.1.9) or 27.1.0.0 (PyPI 27.1).
# Bumps VERSION, signet.py, pyproject.toml (and its Development Status), the docs' current version and tools/vscode-signet; runs the
# regression from source and on the build.sh binary; commits, pushes and tags v<VERSION>, which release.yml checks again and
# publishes to PyPI.

set -euo pipefail
cd "$(dirname "$0")"

V=${1:?usage: ./release.sh 26.b.0.1.N[.M] or A.B.C.D [message]}
if [[ $V =~ ^26\.b\.0\.1\.([0-9]+)(\.([1-9][0-9]*))?$ ]]; then
    PYPI="26.0b$(( BASH_REMATCH[1] * 10 + ${BASH_REMATCH[3]:-0} ))"  # as pyproject.toml says: 26.b.0.1.9.4 is 26.0b94
    STATUS="4 - Beta"
elif [[ $V =~ ^[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
    PYPI=$(echo "$V" | sed -E 's/(\.0)+$//; s/^([0-9]+)$/\1.0/')      # stable: trailing zeros go, 27.1.0.0 is 27.1
    STATUS="5 - Production/Stable"
else
    echo "release.sh: $V isn't 26.b.0.1.N, 26.b.0.1.N.M or a stable A.B.C.D" >&2; exit 1
fi
MSG=${2:-$V}
OLD=$(head -n1 VERSION | tr -d '[:space:]')
O=${OLD//./\\.}
TODAY=$(date +%F)
[ "$(git rev-parse --abbrev-ref HEAD)" = main ] || { echo "release.sh: not on main" >&2; exit 1; }
! git rev-parse -q --verify "refs/tags/v$V" >/dev/null || { echo "release.sh: v$V is already tagged" >&2; exit 1; }
[ "$V" != "$OLD" ] || { echo "release.sh: VERSION is already $V" >&2; exit 1; }

# The version, where the code and package keep it
echo "$V" > VERSION
sed -i -e "s/^VERSION = \".*\"/VERSION = \"$V\"/" -e "s/^UPDATED = \".*\"/UPDATED = \"$TODAY\"/" \
       -e "1,8s/^# VERSION: .*/# VERSION:        $V/" -e "1,8s/^# UPDATED: .*/# UPDATED:        $TODAY/" signet.py
sed -i -e "s/^version = \".*\"/version = \"$PYPI\"/" -e "s|\"Development Status :: [^\"]*\"|\"Development Status :: $STATUS\"|" \
       -e "1,8s/^# VERSION: .*/# VERSION:        $V/" -e "1,8s/^# UPDATED: .*/# UPDATED:        $TODAY/" pyproject.toml

# The docs' current version; history ("What's new in ...", the old --version row) stays as it was
sed -i -e "/release date too/!s/$O ([0-9-]*)/$V ($TODAY)/g" -e "s/class=\"ver\">$O</class=\"ver\">$V</" \
       -e "s/Documentation \(·\||\) $O</Documentation \1 $V</" -e "s/($O) is a lightweight/($V) is a lightweight/" \
       README.md documentation/index.html
sed -i "s/Signet $O |/Signet $V |/" documentation/home.html
python3 tools/vscode.py tools/vscode-signet >/dev/null        # the VS Code extension carries the version
git --no-pager diff --stat

# The regression, from source and on the binary: a failure stops here, before anything is committed
python3 signet-tests/regress.py .
./build.sh
python3 signet-tests/regress.py . "dist/signet-$V-linux-$(uname -m)/signet/signet"

git add VERSION signet.py pyproject.toml README.md documentation signet-tests tools release.sh build.sh build.ps1 .github
git commit -m "$MSG"
git --no-pager log --oneline -1
git push origin main
git tag "v$V"
git push origin "v$V"
echo "release.sh: v$V pushed; release.yml runs the regression on Linux, Windows and macOS, then publishes $PYPI"
