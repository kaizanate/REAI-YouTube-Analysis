#!/usr/bin/env python3
"""Research latest news articles in AI and Real Estate industries.

Uses the Serper.dev News API to find recent articles, deduplicates results,
and optionally enriches them with full article text via web scraping.

Usage:
    python tools/research_news.py
    python tools/research_news.py --config configs/kaizanate_ai_news_research.json

Requires:
    SERPER_API_KEY in .env
"""

import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"))

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from load_config import add_config_arg, load_config

TMP_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".tmp")

REAL_ESTATE_KEYWORDS = {
    "real estate", "proptech", "property", "housing", "mortgage", "realty",
    "mls", "listing", "home sales", "commercial real estate", "residential",
    "rental", "landlord", "tenant", "brokerage", "realtor",
}


def normalize_url(url):
    """Normalize a URL for deduplication."""
    try:
        parsed = urlparse(url)
        # Strip query params and trailing slashes for dedup
        return f"{parsed.scheme}://{parsed.netloc}{parsed.path.rstrip('/')}"
    except Exception:
        return url


def search_news(query, api_key, num=10):
    """Search for news articles via Serper.dev news endpoint."""
    payload = {"q": query, "num": num}
    resp = requests.post(
        "https://google.serper.dev/news",
        headers={"X-API-KEY": api_key, "Content-Type": "application/json"},
        json=payload,
        timeout=15,
    )
    resp.raise_for_status()
    data = resp.json()

    results = []
    for item in data.get("news", []):
        results.append({
            "title": item.get("title", ""),
            "url": item.get("link", ""),
            "snippet": item.get("snippet", ""),
            "date": item.get("date", ""),
            "source": item.get("source", ""),
            "image_url": item.get("imageUrl", ""),
            "source_query": query,
        })
    return results


def fetch_article_content(url, timeout=10):
    """Best-effort: fetch article page and extract main text content."""
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                          "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        }
        resp = requests.get(url, headers=headers, timeout=timeout)
        resp.raise_for_status()

        soup = BeautifulSoup(resp.text, "lxml")

        # Remove script, style, nav elements
        for tag in soup(["script", "style", "nav", "footer", "header", "aside"]):
            tag.decompose()

        # Try <article> tag first, then fall back to all <p> tags
        article = soup.find("article")
        if article:
            paragraphs = article.find_all("p")
        else:
            paragraphs = soup.find_all("p")

        text = " ".join(p.get_text(strip=True) for p in paragraphs if len(p.get_text(strip=True)) > 30)

        # Limit to first ~500 words
        words = text.split()
        if len(words) > 500:
            text = " ".join(words[:500]) + "..."

        return text if len(text) > 100 else None
    except Exception:
        return None


def categorize_article(title, snippet, source_query):
    """Categorize article as 'AI', 'Real Estate', or 'AI & Real Estate'."""
    text = f"{title} {snippet} {source_query}".lower()
    has_re = any(kw in text for kw in REAL_ESTATE_KEYWORDS)
    has_ai = any(kw in text for kw in {"ai", "artificial intelligence", "machine learning",
                                        "generative ai", "llm", "chatgpt", "openai",
                                        "deep learning", "neural network"})
    if has_re and has_ai:
        return "AI & Real Estate"
    elif has_re:
        return "Real Estate"
    return "AI"


def research(config, topic=None):
    """Main research pipeline: search, deduplicate, enrich, save.

    Args:
        config: Config dict with research settings.
        topic: Optional custom topic string. If provided, overrides config
               search queries with topic-based queries instead.
    """
    api_key = os.getenv("SERPER_API_KEY")
    if not api_key:
        print("ERROR: SERPER_API_KEY not set in .env")
        sys.exit(1)

    research_cfg = config.get("research", {})
    max_articles = research_cfg.get("max_articles", 10)
    min_articles = research_cfg.get("min_articles", 5)

    if topic:
        # Generate queries from the custom topic
        queries = [
            f"{topic} latest news",
            f"{topic} industry updates",
            f"{topic} trends developments",
        ]
        print(f"On-demand research for topic: {topic}")
    else:
        queries = research_cfg.get("search_queries", [])

    if not queries:
        print("ERROR: No search queries in config.")
        sys.exit(1)

    all_results = []
    errors = []

    print(f"Searching {len(queries)} news queries...")
    for i, query in enumerate(queries, 1):
        print(f"  [{i}/{len(queries)}] {query}")
        try:
            results = search_news(query, api_key)
            all_results.extend(results)
        except requests.exceptions.RequestException as e:
            error_msg = f"Search failed for '{query}': {e}"
            print(f"  WARNING: {error_msg}")
            errors.append(error_msg)
        if i < len(queries):
            time.sleep(1)  # Rate limiting between queries

    # Deduplicate by normalized URL
    seen_urls = set()
    unique_articles = []
    for article in all_results:
        norm_url = normalize_url(article["url"])
        if norm_url not in seen_urls and article["url"]:
            seen_urls.add(norm_url)
            unique_articles.append(article)

    # Trim to max
    unique_articles = unique_articles[:max_articles]

    if len(unique_articles) < min_articles:
        print(f"WARNING: Only found {len(unique_articles)} articles (minimum: {min_articles})")

    # Enrich with full text and categorize
    print(f"\nEnriching {len(unique_articles)} articles...")
    articles_out = []
    for i, article in enumerate(unique_articles, 1):
        print(f"  [{i}/{len(unique_articles)}] {article['title'][:60]}...")
        full_text = fetch_article_content(article["url"])
        summary = full_text if full_text else article["snippet"]
        category = categorize_article(article["title"], article["snippet"], article["source_query"])

        articles_out.append({
            "title": article["title"],
            "url": article["url"],
            "source": article["source"],
            "date": article["date"],
            "snippet": article["snippet"],
            "summary": summary,
            "category": category,
            "image_url": article.get("image_url", ""),
        })
        if i < len(unique_articles):
            time.sleep(0.5)  # Be polite to news sites

    output = {
        "_meta": {
            "tool": "research_news",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "status": "success" if not errors else "partial",
            "errors": errors,
            "queries_run": len(queries),
            "articles_found": len(articles_out),
        },
        "articles": articles_out,
    }

    os.makedirs(TMP_DIR, exist_ok=True)
    output_path = os.path.join(TMP_DIR, "news_articles.json")
    with open(output_path, "w") as f:
        json.dump(output, f, indent=2)

    print(f"\nFound {len(articles_out)} articles:")
    for i, art in enumerate(articles_out, 1):
        print(f"  {i}. [{art['category']}] {art['title'][:60]} — {art['source']}")
    print(f"\nSaved to {output_path}")

    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Research latest AI & Real Estate news")
    add_config_arg(parser)
    parser.add_argument("--topic", help="Custom topic to research (overrides config queries)")
    args = parser.parse_args()
    config = load_config(args.config)
    research(config, topic=args.topic)
