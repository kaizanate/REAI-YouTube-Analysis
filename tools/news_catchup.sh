#!/bin/bash
# AI News catch-up runner — triggered by a Claude Code SessionStart hook.
#
# Runs the weekly AI News pipeline, but only if the most recent scheduled slot
# (Monday 10:00 local time) hasn't been delivered yet. So the report goes out the
# first time Claude is opened on/after Monday 10am, and never twice in a week.
#
# Works anywhere Claude Code runs in this repo: terminal/VS Code, Claude Desktop,
# and claude.ai / iOS cloud sessions. ClickUp is the shared "already delivered?"
# record (tools/check_news_delivered.py), so devices don't double-post.
# Cloud sessions need SERPER_API_KEY + CLICKUP_API_KEY set as environment variables
# in the cloud environment, and network access to google.serper.dev + api.clickup.com.
#
# Deliberately does NOT call tools/clean_tmp.py — that wipes every file in .tmp/
# (invoices, contracts, etc.). Pipeline outputs simply overwrite their own files.
#
# Usage:
#   bash tools/news_catchup.sh            # check schedule, run in background if due
#   bash tools/news_catchup.sh --force    # run now regardless of schedule
#   bash tools/news_catchup.sh --status   # show last success / next due, don't run
#   NEWS_CATCHUP_DRY_RUN=1 bash tools/news_catchup.sh   # report what it would do

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
STATE_DIR="$PROJECT_DIR/.state"
MARKER="$STATE_DIR/news_last_success"
LOCK_DIR="$STATE_DIR/news.lock"
CONFIG="configs/kaizanate_ai_news_research.json"
LIST_ID="901712303877"
PYTHON="python3"

mkdir -p "$STATE_DIR" "$PROJECT_DIR/.tmp"
cd "$PROJECT_DIR" || exit 0

# Epoch of the most recent Monday 10:00 local time that is <= now
due_epoch() {
    $PYTHON - <<'EOF'
from datetime import datetime, timedelta
now = datetime.now()
slot = (now - timedelta(days=now.weekday())).replace(hour=10, minute=0, second=0, microsecond=0)
if slot > now:
    slot -= timedelta(days=7)
print(int(slot.timestamp()))
EOF
}

last_success() { [ -f "$MARKER" ] && cat "$MARKER" || echo 0; }

hook_msg() { printf '{"systemMessage": "%s"}\n' "$1"; }

notify() {
    osascript -e "display notification \"$1\" with title \"AI News Research\"" >/dev/null 2>&1 || true
}

run_pipeline() {
    local log="$PROJECT_DIR/.tmp/news_research_$(date +%Y-%m-%d).log"
    {
        echo "=== AI News catch-up run: $(date) ==="

        # Step 1: on-demand research tasks (non-fatal if it fails)
        echo "[1/4] Checking ClickUp for on-demand research tasks..."
        if $PYTHON tools/clickup_monitor.py --list-id "$LIST_ID" --statuses research \
                --mark-in-progress --output .tmp/news_pending_tasks.json; then
            $PYTHON -c "import json;[print(t['task_id']+'\t'+t['title']) for t in json.load(open('.tmp/news_pending_tasks.json'))]" 2>/dev/null |
            while IFS=$'\t' read -r task_id title; do
                [ -z "$task_id" ] && continue
                echo "  -> On-demand task [$task_id] $title"
                $PYTHON tools/research_news.py --config "$CONFIG" --topic "$title" &&
                $PYTHON tools/generate_news_report_pdf.py --config "$CONFIG" &&
                $PYTHON tools/deliver_news_report.py --config "$CONFIG" --update --task-id "$task_id" ||
                echo "  !! On-demand task $task_id failed"
            done
        else
            echo "  !! ClickUp monitor failed — skipping on-demand tasks"
        fi

        # Steps 2-4: the weekly report
        echo "[2/4] Researching news articles..."
        $PYTHON tools/research_news.py --config "$CONFIG" || exit 1
        echo "[3/4] Generating PDF report..."
        $PYTHON tools/generate_news_report_pdf.py --config "$CONFIG" || exit 1
        echo "[4/4] Delivering to ClickUp..."
        $PYTHON tools/deliver_news_report.py --config "$CONFIG" || exit 1
        echo "=== Done: $(date) ==="
    } >>"$log" 2>&1
    local rc=$?

    if [ $rc -eq 0 ]; then
        date +%s >"$MARKER"
        notify "Weekly report delivered to ClickUp."
    else
        notify "Run failed — see .tmp/news_research_$(date +%Y-%m-%d).log"
    fi
    rmdir "$LOCK_DIR" 2>/dev/null
    return $rc
}

DUE=$(due_epoch)
LAST=$(last_success)

if [ "$1" = "--status" ]; then
    echo "Last success: $([ "$LAST" -gt 0 ] && date -r "$LAST" || echo never)"
    echo "Current slot: $(date -r "$DUE")"
    [ "$LAST" -ge "$DUE" ] && echo "Status: up to date" || echo "Status: DUE — will run on next Claude start"
    exit 0
fi

if [ "$1" != "--force" ] && [ "$LAST" -ge "$DUE" ]; then
    exit 0   # this device already delivered this week's report — stay silent
fi

# --- Cloud sessions (claude.ai web / iOS app): fresh sandbox every time -------
if [ -n "$CLAUDE_CODE_REMOTE" ] || [ -d /root/.ccr ]; then
    # Keys come from the cloud environment's environment variables, never the repo
    if [ ! -f .env ]; then
        if [ -z "$SERPER_API_KEY" ] || [ -z "$CLICKUP_API_KEY" ]; then
            hook_msg "AI News: skipped in this cloud session — SERPER_API_KEY / CLICKUP_API_KEY aren't set in the cloud environment's variables."
            exit 0
        fi
        printf 'SERPER_API_KEY=%s\nCLICKUP_API_KEY=%s\nCLICKUP_TEAM_ID=%s\n' \
            "$SERPER_API_KEY" "$CLICKUP_API_KEY" "$CLICKUP_TEAM_ID" > .env
    fi
    # Sandbox pip3 targets a different Python than python3 — always use python3 -m pip
    if ! $PYTHON -c "import requests, dotenv, fpdf, bs4" 2>/dev/null; then
        $PYTHON -m pip install -q -r requirements.txt >/dev/null 2>&1
    fi
fi

# --- Shared check: is this week's report already in ClickUp (from any device)? --
if [ "$1" != "--force" ]; then
    $PYTHON tools/check_news_delivered.py --since "$DUE" >/dev/null 2>&1
    case $? in
        0) date +%s >"$MARKER"; exit 0 ;;   # another device already delivered it
        1) ;;                               # not delivered — continue
        *) hook_msg "AI News: couldn't reach ClickUp to check this week's report (offline, or blocked by the cloud network settings). Skipped."
           exit 0 ;;
    esac
fi

# Avoid overlapping runs (e.g. two Claude windows opened together); clear stale locks >2h
if [ -d "$LOCK_DIR" ]; then
    if [ -n "$(find "$LOCK_DIR" -maxdepth 0 -mmin +120 2>/dev/null)" ]; then
        rmdir "$LOCK_DIR" 2>/dev/null
    else
        exit 0
    fi
fi

if [ -n "$NEWS_CATCHUP_DRY_RUN" ]; then
    hook_msg "AI News catch-up: DRY RUN — report is due (slot $(date -r "$DUE" '+%a %b %d %H:%M')), would run now."
    exit 0
fi

mkdir "$LOCK_DIR" 2>/dev/null || exit 0

# Detach so Claude startup isn't blocked by the ~1-2 minute pipeline
( run_pipeline ) </dev/null >/dev/null 2>&1 &
disown 2>/dev/null

hook_msg "AI News: this week's report is due — running it in the background. You'll get a macOS notification when it's delivered to ClickUp."
exit 0
