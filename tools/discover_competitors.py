#!/usr/bin/env python3
"""Discover competitors for a client's industry and location.

Uses the Serper.dev API to search Google for relevant businesses.
Deduplicates results across multiple search queries.

Usage:
    python tools/discover_competitors.py
    python tools/discover_competitors.py --config configs/kaizanate_competitor_analysis.json
    python tools/discover_competitors.py --max 10
    python tools/discover_competitors.py --queries "custom search query 1" "custom search query 2"

Requires:
    SERPER_API_KEY in .env
"""

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from urllib.parse import urlparse

import requests
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"))

# Allow importing from the tools directory
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from load_config import add_config_arg, load_config

TMP_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".tmp")

# Generic platforms to always exclude
GENERIC_EXCLUDE_DOMAINS = {
    "facebook.com",
    "instagram.com",
    "tiktok.com",
    "youtube.com",
    "linkedin.com",
    "twitter.com",
    "x.com",
    "yelp.com",
    "google.com",
    "maps.google.com",
    "reddit.com",
    "pinterest.com",
    "wikipedia.org",
    "craigslist.org",
    "kijiji.ca",
    "amazon.com",
    "realtor.ca",
    "zillow.com",
    "redfin.com",
    "indeed.com",
    "glassdoor.com",
}


def normalize_domain(url: str) -> str:
    """Extract and normalize the domain from a URL."""
    try:
        parsed = urlparse(url if url.startswith("http") else f"https://{url}")
        domain = parsed.netloc.lower()
        if domain.startswith("www."):
            domain = domain[4:]
        return domain
    except Exception:
        return url.lower()


def search_serper(query: str, api_key: str, location: str = "") -> list:
    """Run a single Google search via Serper.dev and return organic results."""
    payload = {"q": query, "num": 10}
    if location:
        payload["location"] = location
    resp = requests.post(
        "https://google.serper.dev/search",
        headers={"X-API-KEY": api_key, "Content-Type": "application/json"},
        json=payload,
        timeout=15,
    )
    resp.raise_for_status()
    data = resp.json()

    results = []
    for item in data.get("organic", []):
        results.append({
            "title": item.get("title", ""),
            "url": item.get("link", ""),
            "description": item.get("snippet", ""),
            "source_query": query,
        })
    return results


def discover_competitors(max_competitors: int = 8, custom_queries: list = None, config: dict = None):
    """Run discovery pipeline and save results."""
    api_key = os.getenv("SERPER_API_KEY")
    if not api_key:
        print("ERROR: SERPER_API_KEY not set in .env")
        print("Get a free key at https://serper.dev")
        sys.exit(1)

    # Load settings from config or use defaults
    if config:
        discovery = config.get("discovery", {})
        default_queries = discovery.get("search_queries", [])
        client_excludes = set(discovery.get("exclude_domains", []))
        location = config.get("client", {}).get("location", "")
    else:
        default_queries = []
        client_excludes = set()
        location = ""

    exclude_domains = GENERIC_EXCLUDE_DOMAINS | client_excludes
    queries = custom_queries if custom_queries else default_queries
    if not queries:
        print("ERROR: No search queries provided. Use --queries or --config.")
        sys.exit(1)

    all_results = []
    errors = []

    print(f"Running {len(queries)} search queries...")
    for i, query in enumerate(queries, 1):
        print(f"  [{i}/{len(queries)}] {query}")
        try:
            results = search_serper(query, api_key, location=location)
            all_results.extend(results)
        except requests.exceptions.RequestException as e:
            error_msg = f"Search failed for '{query}': {e}"
            print(f"  WARNING: {error_msg}")
            errors.append(error_msg)

    # Deduplicate by domain
    seen_domains = set()
    competitors = []

    for result in all_results:
        domain = normalize_domain(result["url"])
        if domain in seen_domains or domain in exclude_domains or not domain:
            continue
        seen_domains.add(domain)
        competitors.append({
            "name": result["title"],
            "domain": domain,
            "url": result["url"],
            "description": result["description"],
            "source_query": result["source_query"],
        })

    # Trim to max
    competitors = competitors[:max_competitors]

    output = {
        "_meta": {
            "tool": "discover_competitors",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "status": "success" if not errors else "partial",
            "errors": errors,
            "queries_run": len(queries),
            "total_results_raw": len(all_results),
            "unique_competitors": len(competitors),
        },
        "competitors": competitors,
    }

    os.makedirs(TMP_DIR, exist_ok=True)
    output_path = os.path.join(TMP_DIR, "competitors_discovered.json")
    with open(output_path, "w") as f:
        json.dump(output, f, indent=2)

    print(f"\nFound {len(competitors)} unique competitors:")
    for i, comp in enumerate(competitors, 1):
        print(f"  {i}. {comp['name']} — {comp['domain']}")
    print(f"\nSaved to {output_path}")

    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Discover competitors")
    add_config_arg(parser)
    parser.add_argument("--max", type=int, default=None, help="Maximum competitors to return")
    parser.add_argument("--queries", nargs="+", help="Custom search queries (overrides config)")
    args = parser.parse_args()
    config = load_config(args.config)
    max_comp = args.max or config.get("discovery", {}).get("max_competitors", 8)
    discover_competitors(max_competitors=max_comp, custom_queries=args.queries, config=config)
