#!/usr/bin/env bash
# Daily update of the private preview, from a clean checkout:
#   bash pipeline/update_preview.sh FILINGS_JSON HISTORY_JSON
# FILINGS_JSON is data/filings.json from the preview as it stands: every prospectus read so far. Without it the
# older open IPOs would be lost, so there is no default. HISTORY_JSON is data/history.json from the same place:
# yearly totals that never change, kept out of git. SEBI is asked for its list and for new prospectuses only.
# Writes the new preview to site/preview/ and ends with the list of its files. Any failure stops it before that.
set -euo pipefail
filings=$(realpath "${1:?Give the filings.json from the current preview}")
history=$(realpath "${2:?Give the history.json from the current preview}")
cd "$(dirname "$0")/.."
python3 - "$filings" "$history" <<'PY'
import json, sys
n = sum("found" in f for f in json.load(open(sys.argv[1]))["filings"])
if n < 10:
    sys.exit(f"Only {n} prospectuses in {sys.argv[1]}: not the preview's file. Stopping.")
years = [y["fy"] for y in json.load(open(sys.argv[2]))["years"]]
if years != list(range(1993, 1993 + len(years))) or len(years) < 33:
    sys.exit(f"{len(years)} years in {sys.argv[2]}: not the preview's file. Stopping.")
PY
mkdir -p data/raw/sebi_offers
[ "$filings" -ef data/raw/sebi_offers/filings.json ] || cp "$filings" data/raw/sebi_offers/filings.json
[ "$history" -ef site/sebi/history.json ] || cp "$history" site/sebi/history.json
python3 -c "import pypdf, openpyxl, pandas" 2>/dev/null || python3 -m pip install -q -r requirements.txt
echo "== New prospectuses on SEBI's list"
python3 -m pipeline.sebi_offers fetch
echo "== Reading them"
python3 -m pipeline.sebi_offers build
cd site
[ -d node_modules ] || npm ci --silent --no-audit --no-fund
PROSPECTUSES=yes HANDBOOK=yes npm run build > build.log 2>&1 || { tail -30 build.log; exit 1; }
rm build.log
node scripts/preview.mjs dist preview
echo "== Files to publish, each served at its path under $PWD/preview/"
cd preview && find . -type f | sed 's|^\./||' | sort
