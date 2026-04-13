# Competitor Analysis Workflow

## Objective
Generate a comprehensive competitor analysis report for Kaizanate, covering the Vancouver real estate media & marketing landscape. Delivers a branded PDF report with comparisons across services, SEO, social media, and reviews.

## When to Run
- **On-demand** — triggered by asking the agent to run a competitor analysis
- Recommended cadence: monthly or quarterly

## Prerequisites
- `SERPER_API_KEY` in `.env` (required — free at https://serper.dev)
- `GOOGLE_PLACES_API_KEY` in `.env` (optional — for detailed review data)
- `ENSEMBLEDATA_API_KEY` in `.env` (optional — for social media data)
- Python deps: `pip install -r requirements.txt`
- WeasyPrint system deps: `brew install pango cairo gdk-pixbuf libffi`

---

## Execution Steps

### Phase 1: Preparation
```bash
python tools/clean_tmp.py
```

### Phase 2: Discovery
```bash
python tools/discover_competitors.py --max 8
```
**Agent action:** Review list with user before proceeding.

### Phase 3: Data Collection (per competitor + kaizanate.com baseline)

#### 3a. Website Scraping (no API cost)
```bash
python tools/scrape_competitor_website.py https://example.com --name "Company Name"
```

#### 3b. SEO Analysis (~7 Serper queries each)
```bash
python tools/analyze_seo.py example.com --name "Company Name"
```

#### 3c. Social Media (uses social_links from website scrape)
```bash
python tools/analyze_social_media.py --domain example.com \
    --instagram "url" --facebook "url" --tiktok "url"
```

#### 3d. Reviews (1 Serper query each)
```bash
python tools/fetch_reviews.py "Company Name" --domain example.com
```

### Phase 4: Aggregation
```bash
python tools/aggregate_website_data.py
python tools/aggregate_seo_data.py
python tools/aggregate_social_data.py
python tools/aggregate_reviews_data.py
```

### Phase 5: Report
```bash
python tools/generate_report_pdf.py
```
Use `--html-only` for browser preview first.

---

## Cost Per Run (~8 competitors)
- Serper: ~75 queries (~$0.02, free tier: 2,500)
- Google Places: ~$0.16 if key configured (within $200/mo free)
- Everything else: Free
- **Total: ~$0.02-$0.20**

## Lessons Learned
_(Update as issues are discovered)_
