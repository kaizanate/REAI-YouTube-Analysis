#!/bin/bash
# Client Competitor Analysis Pipeline
# Runs the full pipeline using a client config file.
#
# Usage:
#   ./tools/run_client_analysis.sh --config configs/kaizanate_competitor_analysis.json
#   ./tools/run_client_analysis.sh  # defaults to Kaizanate config

set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
PYTHON="python3"
LOG_FILE="$PROJECT_DIR/.tmp/pipeline_$(date +%Y-%m-%d).log"

# Parse --config argument
CONFIG=""
while [[ $# -gt 0 ]]; do
    case $1 in
        --config)
            CONFIG="$2"
            shift 2
            ;;
        *)
            echo "Unknown argument: $1"
            echo "Usage: $0 [--config path/to/config.json]"
            exit 1
            ;;
    esac
done

# Default to Kaizanate config
if [ -z "$CONFIG" ]; then
    CONFIG="$PROJECT_DIR/configs/kaizanate_competitor_analysis.json"
fi

# Verify config exists
if [ ! -f "$CONFIG" ]; then
    echo "ERROR: Config file not found: $CONFIG"
    exit 1
fi

# Extract client info from config using Python
CLIENT_NAME=$($PYTHON -c "import json; print(json.load(open('$CONFIG'))['client']['name'])")
CLIENT_DOMAIN=$($PYTHON -c "import json; print(json.load(open('$CONFIG'))['client']['domain'])")
CLIENT_WEBSITE=$($PYTHON -c "import json; print(json.load(open('$CONFIG'))['client']['website'])")

CONFIG_FLAG="--config $CONFIG"

cd "$PROJECT_DIR"
mkdir -p .tmp

echo "=== Competitor Analysis Pipeline ===" | tee "$LOG_FILE"
echo "Client: $CLIENT_NAME ($CLIENT_DOMAIN)" | tee -a "$LOG_FILE"
echo "Config: $CONFIG" | tee -a "$LOG_FILE"
echo "Started: $(date)" | tee -a "$LOG_FILE"

# Phase 1: Clean
echo "[1/9] Cleaning temp files..." | tee -a "$LOG_FILE"
$PYTHON tools/clean_tmp.py 2>&1 | tee -a "$LOG_FILE"

# Phase 2: Discover competitors
echo "[2/9] Discovering competitors..." | tee -a "$LOG_FILE"
$PYTHON tools/discover_competitors.py $CONFIG_FLAG 2>&1 | tee -a "$LOG_FILE"

# Phase 3: Scrape websites
echo "[3/9] Scraping websites..." | tee -a "$LOG_FILE"

# Always scrape client as baseline
$PYTHON tools/scrape_competitor_website.py "$CLIENT_WEBSITE" --name "$CLIENT_NAME" $CONFIG_FLAG 2>&1 | tee -a "$LOG_FILE"

# Scrape discovered competitors
$PYTHON -c "
import json
with open('.tmp/competitors_discovered.json') as f:
    data = json.load(f)
for comp in data['competitors']:
    print(comp['url'] + '|' + comp['name'])
" 2>&1 | while IFS='|' read -r url name; do
    echo "  Scraping: $name" | tee -a "$LOG_FILE"
    $PYTHON tools/scrape_competitor_website.py "$url" --name "$name" $CONFIG_FLAG 2>&1 | tee -a "$LOG_FILE"
    sleep 2
done

# Phase 4: SEO Analysis
echo "[4/9] Analyzing SEO..." | tee -a "$LOG_FILE"
$PYTHON tools/analyze_seo.py "$CLIENT_DOMAIN" --name "$CLIENT_NAME" $CONFIG_FLAG 2>&1 | tee -a "$LOG_FILE"
$PYTHON -c "
import json
with open('.tmp/competitors_discovered.json') as f:
    data = json.load(f)
for comp in data['competitors']:
    domain = comp['domain']
    name = comp['name']
    print(domain + '|' + name)
" 2>&1 | while IFS='|' read -r domain name; do
    echo "  SEO: $domain" | tee -a "$LOG_FILE"
    $PYTHON tools/analyze_seo.py "$domain" --name "$name" $CONFIG_FLAG 2>&1 | tee -a "$LOG_FILE"
done

# Phase 5: Reviews
echo "[5/9] Fetching reviews..." | tee -a "$LOG_FILE"
$PYTHON tools/fetch_reviews.py "$CLIENT_NAME" --domain "$CLIENT_DOMAIN" $CONFIG_FLAG 2>&1 | tee -a "$LOG_FILE"
$PYTHON -c "
import json
with open('.tmp/competitors_discovered.json') as f:
    data = json.load(f)
for comp in data['competitors']:
    print(comp['domain'] + '|' + comp['name'])
" 2>&1 | while IFS='|' read -r domain name; do
    echo "  Reviews: $name" | tee -a "$LOG_FILE"
    $PYTHON tools/fetch_reviews.py "$name" --domain "$domain" $CONFIG_FLAG 2>&1 | tee -a "$LOG_FILE"
done

# Phase 6: Social Media
echo "[6/9] Analyzing social media..." | tee -a "$LOG_FILE"

# Read social overrides from config
SOCIAL_OVERRIDES=$($PYTHON -c "
import json
cfg = json.load(open('$CONFIG'))
overrides = cfg.get('client', {}).get('social_overrides', {})
domain = cfg['client']['domain']
print(f'{domain}|{overrides.get(\"instagram\", \"\")}|{overrides.get(\"facebook\", \"\")}|{overrides.get(\"tiktok\", \"\")}')
" 2>&1)

$PYTHON -c "
import json, glob
overrides_raw = '''$SOCIAL_OVERRIDES'''
override_parts = overrides_raw.strip().split('|')
override_domain = override_parts[0] if len(override_parts) > 0 else ''
override_ig = override_parts[1] if len(override_parts) > 1 else ''
override_fb = override_parts[2] if len(override_parts) > 2 else ''
override_tt = override_parts[3] if len(override_parts) > 3 else ''

for f in sorted(glob.glob('.tmp/website_*.json')):
    with open(f) as fh:
        data = json.load(fh)
    if data.get('_meta',{}).get('status') == 'error':
        continue
    domain = data['domain']
    social = data.get('social_links', {})
    ig = social.get('instagram', '')
    fb = social.get('facebook', '')
    tt = social.get('tiktok', '')
    # Apply overrides for client domain
    if domain == override_domain:
        if override_ig: ig = override_ig
        if override_fb: fb = override_fb
        if override_tt: tt = override_tt
    print(f'{domain}|{ig}|{fb}|{tt}')
" 2>&1 | while IFS='|' read -r domain ig fb tt; do
    CMD="$PYTHON tools/analyze_social_media.py --domain $domain"
    [ -n "$ig" ] && CMD="$CMD --instagram \"$ig\""
    [ -n "$fb" ] && CMD="$CMD --facebook \"$fb\""
    [ -n "$tt" ] && CMD="$CMD --tiktok \"$tt\""
    echo "  Social: $domain" | tee -a "$LOG_FILE"
    eval $CMD 2>&1 | tee -a "$LOG_FILE"
done

# Phase 7: Aggregate
echo "[7/9] Aggregating data..." | tee -a "$LOG_FILE"
$PYTHON tools/aggregate_website_data.py 2>&1 | tee -a "$LOG_FILE"
$PYTHON tools/aggregate_seo_data.py 2>&1 | tee -a "$LOG_FILE"
$PYTHON tools/aggregate_reviews_data.py 2>&1 | tee -a "$LOG_FILE"
$PYTHON tools/aggregate_social_data.py 2>&1 | tee -a "$LOG_FILE"

# Phase 8: Generate PDF
echo "[8/9] Generating PDF report..." | tee -a "$LOG_FILE"
$PYTHON tools/generate_report_pdf.py $CONFIG_FLAG 2>&1 | tee -a "$LOG_FILE"

# Phase 9: Deliver to ClickUp
echo "[9/9] Delivering to ClickUp..." | tee -a "$LOG_FILE"
$PYTHON tools/deliver_competitor_report.py $CONFIG_FLAG 2>&1 | tee -a "$LOG_FILE"

echo "" | tee -a "$LOG_FILE"
echo "=== Pipeline Complete ===" | tee -a "$LOG_FILE"
echo "Client: $CLIENT_NAME" | tee -a "$LOG_FILE"
echo "Finished: $(date)" | tee -a "$LOG_FILE"
