# YouTube Research Setup — One-Time Workflow

## Objective
Set up all prerequisites for the YouTube research automation.

## Prerequisites Checklist

### 1. YouTube Data API Key
- Go to [Google Cloud Console](https://console.cloud.google.com/)
- Create a project (or use existing)
- Enable "YouTube Data API v3"
- Create an API key (restrict to YouTube Data API)
- Add to `.env`: `YOUTUBE_API_KEY=your_key_here`

### 2. ClickUp API Key
- Go to ClickUp → Settings → Apps → API Token
- Generate personal API token
- Add to `.env`: `CLICKUP_API_KEY=your_token_here`

### 3. Find ClickUp List ID
Run this to find your team, spaces, and list IDs:
```bash
# Get team ID
curl -s -H "Authorization: YOUR_API_KEY" \
  "https://api.clickup.com/api/v2/team" | python3 -m json.tool

# Get spaces in team
curl -s -H "Authorization: YOUR_API_KEY" \
  "https://api.clickup.com/api/v2/team/TEAM_ID/space" | python3 -m json.tool

# Get folders in space
curl -s -H "Authorization: YOUR_API_KEY" \
  "https://api.clickup.com/api/v2/space/SPACE_ID/folder" | python3 -m json.tool

# Get lists in folder
curl -s -H "Authorization: YOUR_API_KEY" \
  "https://api.clickup.com/api/v2/folder/FOLDER_ID/list" | python3 -m json.tool
```
Add to `.env`:
- `CLICKUP_LIST_ID=your_list_id`
- `CLICKUP_TEAM_ID=your_team_id`

### 4. Install Python Dependencies
```bash
pip3 install -r requirements.txt
```

### 5. Install LibreOffice (for PDF export)
```bash
brew install --cask libreoffice
```
If you skip this, the automation still works — it just delivers .pptx without PDF.

### 6. Configure ClickUp List Statuses
In your YouTube Research List, create these statuses:
- `to research` — Tasks waiting for automation
- `in progress` — Currently being processed
- `complete` — Research done, deliverables attached
- `review` — Weekly reports ready for review

### 7. Set Up Scheduled Tasks
Use Claude Code's `/schedule` command:
- **Weekly report**: Wednesday 10am PST, runs full pipeline with default config
- **Task monitor**: Polls for "to research" tasks (optional, can also be manual)

### 8. Test Run
Run a single-topic test to verify everything works:
```bash
python3 tools/youtube_collect.py --topic "test AI tools" --lookback-days 7 --max-results 5
python3 tools/youtube_analyze.py
python3 tools/youtube_charts.py
python3 tools/build_slide_deck.py
python3 tools/export_pdf.py
```
Open `.tmp/youtube_research.pptx` to verify slides look correct with Kaizanate logo.

Then test ClickUp delivery:
```bash
python3 tools/clickup_deliver.py --create --task-name "Test Report" \
  --attachments .tmp/youtube_research.pptx
```
Verify the task appears in ClickUp with the attachment.

## Seed Channels (Optional)
To always include specific channels in research, add their channel IDs to `configs/kaizanate_default.json` under the appropriate niche's `seed_channels` array.

To find a channel ID:
1. Go to the YouTube channel page
2. View page source or use the URL — channel ID is the `UC...` string
3. Or use: `https://www.youtube.com/channel/CHANNEL_ID`

## Notes
- YouTube API quota resets at midnight Pacific Time
- Budget is ~878 units per full run (2 niches, 4 queries each) out of 10,000/day
- All temporary data is in `.tmp/` and can be safely deleted
- Deliverables go to ClickUp — local files are just for processing
