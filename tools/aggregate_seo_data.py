#!/usr/bin/env python3
"""Aggregate all SEO data into a comparative dataset.

Usage:
    python tools/aggregate_seo_data.py

Output:
    .tmp/competitors_seo.json
"""

import glob
import json
import os
from datetime import datetime, timezone

TMP_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".tmp")


def aggregate():
    pattern = os.path.join(TMP_DIR, "seo_*.json")
    files = sorted(glob.glob(pattern))

    if not files:
        print("No SEO data found in .tmp/")
        return None

    competitors = []
    errors = []

    for filepath in files:
        try:
            with open(filepath) as f:
                data = json.load(f)
            competitors.append({
                "domain": data.get("domain", ""),
                "name": data.get("name", ""),
                "indexed_pages": data.get("indexed_pages", 0),
                "brand_search_position": data.get("brand_search_position"),
                "has_knowledge_panel": data.get("has_knowledge_panel", False),
                "keyword_rankings": data.get("keyword_rankings", {}),
                "keywords_in_top_10": data.get("keywords_in_top_10", 0),
                "seo_signals": data.get("seo_signals", ""),
            })
        except (json.JSONDecodeError, KeyError) as e:
            errors.append(f"Failed to read {filepath}: {e}")

    if not competitors:
        print("ERROR: No valid SEO data to aggregate")
        return None

    competitors.sort(key=lambda x: (-x["indexed_pages"], -x["keywords_in_top_10"]))

    all_keywords = set()
    for c in competitors:
        all_keywords.update(c.get("keyword_rankings", {}).keys())

    keyword_table = {}
    for kw in sorted(all_keywords):
        keyword_table[kw] = {}
        for c in competitors:
            keyword_table[kw][c["domain"]] = c.get("keyword_rankings", {}).get(kw)

    output = {
        "_meta": {
            "tool": "aggregate_seo_data",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "status": "success" if not errors else "partial",
            "errors": errors,
            "competitors_analyzed": len(competitors),
        },
        "competitors": competitors,
        "keyword_rankings_table": keyword_table,
        "summary": {
            "most_indexed_pages": competitors[0]["domain"] if competitors else None,
            "most_keyword_presence": max(competitors, key=lambda x: x["keywords_in_top_10"])["domain"] if competitors else None,
            "with_knowledge_panel": [c["domain"] for c in competitors if c["has_knowledge_panel"]],
        },
    }

    output_path = os.path.join(TMP_DIR, "competitors_seo.json")
    with open(output_path, "w") as f:
        json.dump(output, f, indent=2)

    print(f"Aggregated SEO data for {len(competitors)} competitors")
    for i, comp in enumerate(competitors, 1):
        panel = " [KP]" if comp["has_knowledge_panel"] else ""
        print(f"  {i}. {comp['domain']:<30} {comp['indexed_pages']:>5} pages  {comp['keywords_in_top_10']}/5 keywords{panel}")

    print(f"\nSaved to {output_path}")
    return output


if __name__ == "__main__":
    aggregate()
