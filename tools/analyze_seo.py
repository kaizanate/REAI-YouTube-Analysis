#!/usr/bin/env python3
"""Analyze basic SEO signals for a single competitor domain.

Uses Serper.dev (free) to check Google index size, brand search position,
and keyword rankings.

Usage:
    python tools/analyze_seo.py example.com
    python tools/analyze_seo.py example.com --name "Company Name"
    python tools/analyze_seo.py example.com --config configs/client.json

Requires:
    SERPER_API_KEY in .env
"""

import argparse
import json
import os
import sys
from datetime import datetime, timezone

import requests
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"))

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from load_config import add_config_arg, load_config

TMP_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".tmp")


def check_google_index(domain, api_key):
    try:
        resp = requests.post(
            "https://google.serper.dev/search",
            headers={"X-API-KEY": api_key, "Content-Type": "application/json"},
            json={"q": f"site:{domain}", "num": 10},
            timeout=15,
        )
        resp.raise_for_status()
        data = resp.json()
        search_info = data.get("searchInformation", {})
        total_results = search_info.get("totalResults", "0")
        indexed_pages = []
        for item in data.get("organic", [])[:5]:
            indexed_pages.append({"title": item.get("title", ""), "url": item.get("link", "")})
        return {
            "indexed_pages_estimate": int(total_results) if total_results.isdigit() else 0,
            "sample_pages": indexed_pages,
        }
    except Exception as e:
        return {"indexed_pages_estimate": 0, "sample_pages": [], "error": str(e)}


def check_brand_search(domain, business_name, api_key, location=""):
    query = business_name if business_name else domain.split(".")[0]
    try:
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
        position = None
        for i, item in enumerate(data.get("organic", []), 1):
            if domain in item.get("link", ""):
                position = i
                break
        knowledge_graph = data.get("knowledgeGraph", {})
        return {
            "brand_search_position": position,
            "has_knowledge_panel": bool(knowledge_graph),
            "knowledge_panel_title": knowledge_graph.get("title", ""),
        }
    except Exception as e:
        return {"brand_search_position": None, "has_knowledge_panel": False, "error": str(e)}


def check_keyword_presence(domain, api_key, keywords=None, location=""):
    if not keywords:
        keywords = [
            "Vancouver real estate photography",
            "Vancouver real estate video tours",
            "Vancouver Matterport 3D tours",
            "Vancouver real estate marketing",
            "Vancouver real estate drone photography",
        ]
    rankings = {}
    for keyword in keywords:
        try:
            payload = {"q": keyword, "num": 10}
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
            position = None
            for i, item in enumerate(data.get("organic", []), 1):
                if domain in item.get("link", ""):
                    position = i
                    break
            rankings[keyword] = position
        except Exception:
            rankings[keyword] = None
    return rankings


def analyze_seo(domain, business_name="", config=None):
    api_key = os.getenv("SERPER_API_KEY")
    if not api_key:
        print("ERROR: SERPER_API_KEY not set in .env")
        sys.exit(1)

    seo_config = (config or {}).get("seo", {})
    keywords = seo_config.get("target_keywords", None)
    location = seo_config.get("search_location", "")

    print(f"Analyzing SEO for {domain}...")
    errors = []

    print("  Checking Google index size...")
    index_data = check_google_index(domain, api_key)
    if "error" in index_data:
        errors.append(f"Index check failed: {index_data['error']}")

    print("  Checking brand search presence...")
    brand_data = check_brand_search(domain, business_name, api_key, location=location)
    if "error" in brand_data:
        errors.append(f"Brand search failed: {brand_data['error']}")

    num_kw = len(keywords) if keywords else 5
    print(f"  Checking keyword rankings ({num_kw} queries)...")
    keyword_data = check_keyword_presence(domain, api_key, keywords=keywords, location=location)
    ranked_keywords = sum(1 for v in keyword_data.values() if v is not None)

    signals = []
    if index_data["indexed_pages_estimate"] > 50:
        signals.append("Strong content volume")
    elif index_data["indexed_pages_estimate"] > 10:
        signals.append("Moderate content volume")
    else:
        signals.append("Low content volume")

    if brand_data.get("brand_search_position") == 1:
        signals.append("Owns branded search")
    elif brand_data.get("brand_search_position"):
        signals.append(f"Brand search position #{brand_data['brand_search_position']}")

    if brand_data.get("has_knowledge_panel"):
        signals.append("Has Google Knowledge Panel")

    if ranked_keywords >= 3:
        signals.append("Strong keyword presence")
    elif ranked_keywords >= 1:
        signals.append("Some keyword presence")
    else:
        signals.append("Minimal keyword visibility")

    output = {
        "_meta": {
            "tool": "analyze_seo",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "status": "success" if not errors else "partial",
            "errors": errors,
            "serper_queries_used": 7,
        },
        "domain": domain,
        "name": business_name,
        "indexed_pages": index_data["indexed_pages_estimate"],
        "sample_indexed_pages": index_data.get("sample_pages", []),
        "brand_search_position": brand_data.get("brand_search_position"),
        "has_knowledge_panel": brand_data.get("has_knowledge_panel", False),
        "keyword_rankings": keyword_data,
        "keywords_in_top_10": ranked_keywords,
        "seo_signals": ", ".join(signals),
    }

    os.makedirs(TMP_DIR, exist_ok=True)
    safe_domain = domain.replace(".", "_")
    output_path = os.path.join(TMP_DIR, f"seo_{safe_domain}.json")
    with open(output_path, "w") as f:
        json.dump(output, f, indent=2)

    print(f"\n  Indexed pages: ~{index_data['indexed_pages_estimate']}")
    print(f"  Brand search position: {brand_data.get('brand_search_position', 'Not in top 10')}")
    print(f"  Knowledge panel: {'Yes' if brand_data.get('has_knowledge_panel') else 'No'}")
    print(f"  Keywords in top 10: {ranked_keywords}/5")
    print(f"  Signals: {', '.join(signals)}")
    print(f"  Saved to {output_path}")

    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Analyze SEO for a competitor domain")
    add_config_arg(parser)
    parser.add_argument("domain", help="Domain to analyze (e.g., example.com)")
    parser.add_argument("--name", default="", help="Business name (optional)")
    args = parser.parse_args()
    config = load_config(args.config)
    analyze_seo(args.domain, business_name=args.name, config=config)
