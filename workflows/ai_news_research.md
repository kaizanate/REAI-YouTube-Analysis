# AI & Real Estate News Research

## Objective
Automatically research 5-10 recent news articles across AI and Real Estate industries, generate a branded PDF report, and deliver it to ClickUp for team review.

## When to Run
- **Scheduled:** Every Monday at 10:00 AM PST (automated via cron)
- **On-demand:** Run manually when needed

## Prerequisites
- `SERPER_API_KEY` in `.env` (free tier: 2,500 queries/month)
- `CLICKUP_API_KEY` in `.env`
- `CLICKUP_TEAM_ID` in `.env`
- Config file: `configs/kaizanate_ai_news_research.json`
- Python dependencies installed (`pip install -r requirements.txt`)

## Execution Steps

### Phase 1: Clean
- Tool: `tools/clean_tmp.py`
- Removes previous temp files to start fresh

### Phase 2: Research News
- Tool: `tools/research_news.py`
- Searches 5 queries via Serper.dev `/news` endpoint
- Deduplicates articles by URL
- Attempts to enrich each article with full text via web scraping
- Categorizes articles as AI, Real Estate, or AI & Real Estate
- Output: `.tmp/news_articles.json`

### Phase 3: Generate PDF Report
- Tool: `tools/generate_news_report_pdf.py`
- Reads `.tmp/news_articles.json`
- Generates branded PDF with Kaizanate logo and dark theme
- Includes cover page, overview table, detailed article summaries with source URLs
- Output: `.tmp/ai_news_report_YYYY-MM-DD.pdf`

### Phase 4: Deliver to ClickUp
- Tool: `tools/deliver_news_report.py`
- Creates task in: Kaizanate > AI Research & Posts > Research (list ID: 901712303877)
- Rich markdown description with all article summaries and source URLs
- Attaches PDF report
- Assigns to Keric Wu, dates for today
- Moves status: Research -> Review
- @mentions Keric with notification comment

## Full Pipeline Command
```bash
bash tools/run_news_research.sh
bash tools/run_news_research.sh --config configs/kaizanate_ai_news_research.json
```

## Cost Per Run
- ~5 Serper news queries (~$0.005, negligible)
- Well within the 2,500 queries/month free tier

## Edge Cases & Lessons Learned
- **Few articles found:** Pipeline warns if below minimum (5) but continues
- **Article scraping blocked:** Falls back to Serper snippet as summary
- **Rate limiting:** 1-second delay between Serper queries, exponential backoff on 429
- **ClickUp delivery fails:** Check API key, list ID, and rate limits
