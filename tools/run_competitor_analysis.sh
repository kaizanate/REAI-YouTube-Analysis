#!/bin/bash
# Competitor Analysis Pipeline - Kaizanate monthly run
# Scheduled to run on the 15th of every month at 10am PST
#
# This is a wrapper that calls the client-configurable pipeline
# with Kaizanate's config. Kept for backward compatibility with
# the existing launchd plist.
#
# Usage:
#   ./tools/run_competitor_analysis.sh

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

exec "$SCRIPT_DIR/run_client_analysis.sh" --config "$PROJECT_DIR/configs/kaizanate_competitor_analysis.json"
