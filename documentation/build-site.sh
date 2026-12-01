#!/usr/bin/env bash

# build-site.sh:  ASSEMBLE signet-lang.org INTO public/ FOR CLOUDFLARE
# AUTHOR:         DANIEL DESAI
# UPDATED:        2026-12-01
# VERSION:        26.b.0.1.8.4
#
# Run from the repo root. Cloudflare's deploy command then serves public/.

set -euo pipefail
cd "$(dirname "$0")/.."

rm -rf public
mkdir -p public/documentation

# Docs → /documentation/
cp -r documentation/. public/documentation/
rm -rf public/documentation/home.html public/documentation/starfire.html public/documentation/static public/documentation/build-site.sh

# Landing page → /, shared assets → /static/
cp documentation/home.html public/index.html
cp -r documentation/static public/static

# Starfire page → /starfire
cp documentation/starfire.html public/starfire.html

cat > public/_redirects <<'R'
/docs        /documentation/                          301
/book        https://www.amazon.com/dp/B0HS668W3L     302
/book/       https://www.amazon.com/dp/B0HS668W3L     302
R

echo "public/ ready: $(find public -type f | wc -l) files"
