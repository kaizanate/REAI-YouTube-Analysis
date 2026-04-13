# YouTube Research Report — Main Workflow

## Objective
Generate a comprehensive YouTube research report for specified niches, delivered as a slide deck (PDF + .pptx) attached to a ClickUp task.

## Required Inputs
- **Config file** (for scheduled runs): `configs/kaizanate_default.json` or client-specific config
- **Topic string** (for on-demand runs): The ClickUp task title becomes the research topic
- **Task ID** (for on-demand runs): The ClickUp task to fill with results

## Execution Steps

### Step 1: Collect YouTube Data
```
python3 tools/youtube_collect.py --config configs/kaizanate_default.json
# OR for on-demand single topic:
python3 tools/youtube_collect.py --topic "AI Video Editing Tools"
```
- **Input**: Config JSON or topic string
- **Output**: `.tmp/youtube_raw.json`
- **Verify**: Check that output has videos and channels for each niche
- **Quota check**: Tool prints quota usage. If over 5000 units, flag for review.

### Step 2: Analyze Data
```
python3 tools/youtube_analyze.py
```
- **Input**: `.tmp/youtube_raw.json`
- **Output**: `.tmp/youtube_analysis.json`
- **Verify**: Each niche has at least 5 videos and 2 channels

### Step 3: Generate Charts
```
python3 tools/youtube_charts.py
```
- **Input**: `.tmp/youtube_analysis.json`
- **Output**: `.tmp/charts/*.png`
- **Verify**: All expected chart files exist (7 per niche)

### Step 4: Build Slide Deck
```
python3 tools/build_slide_deck.py
```
- **Input**: `.tmp/youtube_analysis.json` + `.tmp/charts/`
- **Output**: `.tmp/youtube_research.pptx`
- **Verify**: File size > 500KB (confirms images embedded)

### Step 5: Export to PDF
```
python3 tools/export_pdf.py
```
- **Output**: `.tmp/youtube_research.pdf`
- **Fallback**: If PDF export fails, proceed with .pptx only

### Step 6: Deliver to ClickUp

**For scheduled reports (create new task):**
```
python3 tools/clickup_deliver.py --create \
  --task-name "YouTube Research Report — $(date +%Y-%m-%d)" \
  --attachments .tmp/youtube_research.pdf,.tmp/youtube_research.pptx
```

**For on-demand runs (update existing task):**
```
python3 tools/clickup_deliver.py --update --task-id <TASK_ID> \
  --attachments .tmp/youtube_research.pdf,.tmp/youtube_research.pptx
```

## Edge Cases

- **Quota exceeded**: If youtube_collect.py reports >8000 units, reduce search queries and re-run with fewer. Never exceed 9000 units.
- **No results for a niche**: Skip that niche's analysis/charts. Note in the report description.
- **API rate limits**: All tools implement exponential backoff. If a tool fails after 3 retries, stop and report.
- **LibreOffice not installed**: Skip PDF conversion. Deliver .pptx only.
- **ClickUp delivery fails**: Save deliverables locally and provide file paths for manual upload.
- **Few results (<5 videos)**: Widen search queries — try broader terms or increase lookback days.

## Parameterization for Clients
To run for a different client/niche:
1. Create a new config JSON in `configs/` with custom niches, queries, and branding
2. Update the `--config` flag to point to the new config
3. Set the client's ClickUp list ID in the config or via `--list-id`
