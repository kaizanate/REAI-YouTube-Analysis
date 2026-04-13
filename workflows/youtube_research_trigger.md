# YouTube Research Triggers — Workflow

## Objective
Define how the YouTube research automation is triggered and monitored.

## Trigger 1: Weekly Scheduled Report (Wednesday 10am PST)

### How It Works
- Claude Code Cloud Scheduled Task runs every Wednesday at 10am PST
- Cron expression: `0 18 * * 3` (18:00 UTC = 10:00 PST, day 3 = Wednesday)
- Runs on Anthropic's infrastructure — no local machine needed
- Executes the full pipeline with default config (AI + Real Estate Media niches)
- Creates a NEW task in the YouTube Research List with the report

### Setup Command
```
/schedule create
```
- **Schedule**: Every Wednesday at 10am PST
- **Prompt**: "Run the YouTube research workflow. Execute these steps in order:
  1. Run `python3 tools/youtube_collect.py --config configs/kaizanate_default.json`
  2. Run `python3 tools/youtube_analyze.py`
  3. Run `python3 tools/youtube_charts.py`
  4. Run `python3 tools/build_slide_deck.py`
  5. Run `python3 tools/export_pdf.py`
  6. Run `python3 tools/clickup_deliver.py --create --attachments .tmp/youtube_research.pdf,.tmp/youtube_research.pptx`
  Report any errors encountered."

## Trigger 2: On-Demand via ClickUp Task Creation

### How It Works
1. User creates a task in the YouTube Research List with a descriptive title
   - Example: "AI Video Editing Tools 2026"
   - Set status to "to research"
2. The monitoring schedule (or manual run) detects the new task
3. Automation reads the task title as the research topic
4. Pipeline runs with that topic
5. Results fill the SAME task (description + attachments + status → "complete")

### Monitoring
A second scheduled task polls for new "to research" tasks:
```
python3 tools/clickup_monitor.py --mark-in-progress
```
If pending tasks are found, for each task:
```
python3 tools/youtube_collect.py --topic "<task title>"
python3 tools/youtube_analyze.py
python3 tools/youtube_charts.py
python3 tools/build_slide_deck.py
python3 tools/export_pdf.py
python3 tools/clickup_deliver.py --update --task-id <task_id> \
  --attachments .tmp/youtube_research.pdf,.tmp/youtube_research.pptx
```

### ClickUp Status Conventions

| Status | Meaning |
|--------|---------|
| `to research` | New task — automation should pick this up |
| `in progress` | Automation is currently processing |
| `complete` | Research done, deliverables attached |
| `review` | Weekly automated report — ready for review |

### ClickUp MCP Setup (Optional)
For direct Claude-to-ClickUp interaction without Python scripts:
- Server URL: `mcp.clickup.com/mcp`
- Configure in Claude Code settings for scheduled tasks to use

## Manual Trigger
To run the automation manually at any time:
```
# Full report with default config:
python3 tools/youtube_collect.py --config configs/kaizanate_default.json
python3 tools/youtube_analyze.py
python3 tools/youtube_charts.py
python3 tools/build_slide_deck.py
python3 tools/export_pdf.py
python3 tools/clickup_deliver.py --create --attachments .tmp/youtube_research.pdf,.tmp/youtube_research.pptx

# Single topic:
python3 tools/youtube_collect.py --topic "Your Topic Here"
python3 tools/youtube_analyze.py
python3 tools/youtube_charts.py
python3 tools/build_slide_deck.py
python3 tools/export_pdf.py
```
