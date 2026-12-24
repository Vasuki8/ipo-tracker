#!/usr/bin/env bash
# Daily update of the private preview, from a clean checkout:
#   bash pipeline/update_preview.sh FILINGS_JSON
# FILINGS_JSON is data/filings.json from the preview as it stands: every prospectus read so far. Without it the
# older open IPOs would be lost, so there is no default. SEBI is asked for its list and for new prospectuses only.
# Writes the new preview to site/preview/ and ends with the list of its files. Any failure stops it before that.
set -euo pipefail
filings=$(realpath "${1:?Give the filings.json from the current preview}")
cd "$(dirname "$0")/.."
python3 - "$filings" <<'PY'
import json, sys
n = sum("found" in f for f in json.load(open(sys.argv[1]))["filings"])
sys.exit(None if n >= 10 else f"Only {n} prospectuses in {sys.argv[1]}: not the preview's file. Stopping.")
PY
mkdir -p data/raw/sebi_offers
[ "$filings" -ef data/raw/sebi_offers/filings.json ] || cp "$filings" data/raw/sebi_offers/filings.json
python3 -c "import pypdf, openpyxl, pandas" 2>/dev/null || python3 -m pip install -q -r requirements.txt
echo "== New prospectuses on SEBI's list"
python3 -m pipeline.sebi_offers fetch
echo "== Reading them"
python3 -m pipeline.sebi_offers build
cd site
[ -d node_modules ] || npm ci --silent --no-audit --no-fund
PROSPECTUSES=yes npm run build > build.log 2>&1 || { tail -30 build.log; exit 1; }
rm build.log
node scripts/preview.mjs dist preview
echo "== Files to publish, each served at its path under $PWD/preview/"
cd preview && find . -type f | sed 's|^\./||' | sort
