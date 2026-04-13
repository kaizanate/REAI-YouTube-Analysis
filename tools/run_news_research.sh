#!/bin/bash
# AI News Research Pipeline
# Researches latest AI & Real Estate news, generates PDF report, delivers to ClickUp.
#
# Usage:
#   ./tools/run_news_research.sh
#   ./tools/run_news_research.sh --config configs/kaizanate_ai_news_research.json

set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
PYTHON="python3"
LOG_FILE="$PROJECT_DIR/.tmp/news_research_$(date +%Y-%m-%d).log"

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
    CONFIG="$PROJECT_DIR/configs/kaizanate_ai_news_research.json"
fi

# Verify config exists
if [ ! -f "$CONFIG" ]; then
    echo "ERROR: Config file not found: $CONFIG"
    exit 1
fi

cd "$PROJECT_DIR"
mkdir -p .tmp

echo "=== AI News Research Pipeline ===" | tee "$LOG_FILE"
echo "Config: $CONFIG" | tee -a "$LOG_FILE"
echo "Started: $(date)" | tee -a "$LOG_FILE"

# Phase 1: Clean temp files
echo "[1/4] Cleaning temp files..." | tee -a "$LOG_FILE"
$PYTHON tools/clean_tmp.py 2>&1 | tee -a "$LOG_FILE"

# Phase 2: Research news articles
echo "[2/4] Researching news articles..." | tee -a "$LOG_FILE"
$PYTHON tools/research_news.py --config "$CONFIG" 2>&1 | tee -a "$LOG_FILE"

# Phase 3: Generate PDF report
echo "[3/4] Generating PDF report..." | tee -a "$LOG_FILE"
$PYTHON tools/generate_news_report_pdf.py --config "$CONFIG" 2>&1 | tee -a "$LOG_FILE"

# Phase 4: Deliver to ClickUp
echo "[4/4] Delivering to ClickUp..." | tee -a "$LOG_FILE"
$PYTHON tools/deliver_news_report.py --config "$CONFIG" 2>&1 | tee -a "$LOG_FILE"

echo "" | tee -a "$LOG_FILE"
echo "=== Pipeline Complete ===" | tee -a "$LOG_FILE"
echo "Finished: $(date)" | tee -a "$LOG_FILE"
