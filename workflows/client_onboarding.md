# Client Onboarding — YouTube Research Automation

## Objective
Set up a new client on the automated YouTube research pipeline in under 5 minutes.

## What You Need From the Client
1. **Industry/niches** they want to track (1-2 niches)
2. **4 search keywords** per niche (what their audience searches for)
3. **Competitor YouTube channels** (optional, for benchmarking)
4. **Logo** (transparent PNG, any size — will be resized)
5. **Brand colors** (primary + accent hex codes, or use defaults)
6. **Delivery preference** — which ClickUp space/list, or create a new one
7. **Schedule** — weekly? biweekly? which day/time?

## Steps

### 1. Create Config File
```bash
cp configs/CLIENT_TEMPLATE.json configs/clientname.json
```
Fill in all REPLACE fields. Delete the `_instructions` field.

### 2. Add Logo
Drop their logo PNG into `tools/templates/`:
```
tools/templates/clientname_logo.png
```
Update the `branding.logo` path in their config.

### 3. Create ClickUp List
Either via ClickUp UI or API:
```bash
curl -s -X POST \
  -H "Authorization: $CLICKUP_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"name": "YouTube Research"}' \
  "https://api.clickup.com/api/v2/folder/FOLDER_ID/list"
```
Copy the list ID into the config's `clickup_list_id` field.

### 4. Test Run
```bash
python3 tools/youtube_collect.py --config configs/clientname.json --max-results 5
python3 tools/youtube_analyze.py
python3 tools/youtube_charts.py --max-items 5
python3 tools/build_slide_deck.py --config configs/clientname.json
python3 tools/export_pdf.py
python3 tools/clickup_deliver.py --create --list-id CLIENT_LIST_ID \
  --attachments .tmp/youtube_research.pptx
```
Verify the report looks correct and lands in ClickUp.

### 5. Set Up Scheduled Task
Use Claude Code: `/schedule create`
- Point to the client's config file
- Set their preferred schedule (e.g., every Monday 9am PST)
- Include their ClickUp list ID and API keys in the prompt

### 6. Commit & Push
```bash
git add configs/clientname.json tools/templates/clientname_logo.png
git commit -m "Add client: ClientName"
git push
```

## Quota Planning

| Clients | Units/Day (if all run same day) | Status |
|---------|--------------------------------|--------|
| 1-5 | ~4,000 | Comfortable |
| 6-10 | ~8,000 | Stagger across different days |
| 11+ | 8,800+ | Request quota increase from Google or use multiple API keys |

Each client uses ~800 units per run. YouTube API gives 10,000 free units/day.

## Checklist
- [ ] Config file created in `configs/`
- [ ] Logo added to `tools/templates/`
- [ ] ClickUp list created with correct statuses
- [ ] Test run completed successfully
- [ ] Scheduled task created
- [ ] Config + logo committed and pushed to GitHub
