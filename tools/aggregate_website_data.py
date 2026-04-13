#!/usr/bin/env python3
"""Aggregate all scraped website data into a comparative dataset.

Reads all .tmp/website_*.json files and produces a unified comparison
with a normalized services grid.

Usage:
    python tools/aggregate_website_data.py
    python tools/aggregate_website_data.py --config configs/client.json

Output:
    .tmp/competitors_websites.json
"""

import argparse
import glob
import json
import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from load_config import add_config_arg, load_config

TMP_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".tmp")

DEFAULT_CANONICAL_SERVICES = [
    "HDR Photography", "Video Tours", "Drone / Aerial", "3D Virtual Tours",
    "Floor Plans", "Virtual Staging", "Social Media Marketing", "Paid Advertising",
    "Listing Websites", "Email Marketing", "AI / Automation", "SEO",
    "Graphic Design", "Copywriting",
]


def aggregate(canonical_services=None):
    if not canonical_services:
        canonical_services = DEFAULT_CANONICAL_SERVICES

    pattern = os.path.join(TMP_DIR, "website_*.json")
    files = sorted(glob.glob(pattern))

    if not files:
        print("ERROR: No website data found in .tmp/")
        print("Run scrape_competitor_website.py first.")
        return None

    competitors = []
    errors = []

    for filepath in files:
        try:
            with open(filepath) as f:
                data = json.load(f)
            if data.get("_meta", {}).get("status") == "error":
                errors.append(f"Skipped {data.get('domain', 'unknown')} — scrape failed")
                continue
            competitors.append(data)
        except (json.JSONDecodeError, KeyError) as e:
            errors.append(f"Failed to read {filepath}: {e}")

    if not competitors:
        print("ERROR: No valid competitor data to aggregate")
        return None

    services_grid = {}
    for comp in competitors:
        domain = comp["domain"]
        comp_services = comp.get("services", [])
        services_grid[domain] = {}
        for service in canonical_services:
            services_grid[domain][service] = service in comp_services

    service_counts = {}
    for service in canonical_services:
        count = sum(1 for domain in services_grid if services_grid[domain].get(service, False))
        service_counts[service] = count

    output = {
        "_meta": {
            "tool": "aggregate_website_data",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "status": "success" if not errors else "partial",
            "errors": errors,
            "competitors_analyzed": len(competitors),
            "files_processed": len(files),
        },
        "competitors": [
            {
                "domain": c["domain"],
                "name": c.get("name", c["domain"]),
                "url": c.get("url", ""),
                "services": c.get("services", []),
                "services_count": len(c.get("services", [])),
                "pricing": c.get("pricing", {}),
                "social_links": c.get("social_links", {}),
                "contact_info": c.get("contact_info", {}),
                "testimonials_count": len(c.get("testimonials", [])),
                "positioning_keywords": c.get("positioning_keywords", []),
            }
            for c in competitors
        ],
        "services_grid": services_grid,
        "service_popularity": service_counts,
        "summary": {
            "total_competitors": len(competitors),
            "most_common_services": sorted(service_counts.items(), key=lambda x: -x[1])[:5],
            "least_common_services": sorted(service_counts.items(), key=lambda x: x[1])[:5],
            "competitors_with_pricing": sum(
                1 for c in competitors if c.get("pricing", {}).get("pricing_found", False)
            ),
        },
    }

    output_path = os.path.join(TMP_DIR, "competitors_websites.json")
    with open(output_path, "w") as f:
        json.dump(output, f, indent=2)

    print(f"Aggregated data for {len(competitors)} competitors")
    print(f"\nServices grid:")
    print(f"  {'Service':<25} {'Offered by'}")
    print(f"  {'-'*25} {'-'*10}")
    for service in canonical_services:
        count = service_counts[service]
        bar = "#" * count
        print(f"  {service:<25} {count}/{len(competitors)} {bar}")

    print(f"\nSaved to {output_path}")
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Aggregate website data")
    add_config_arg(parser)
    args = parser.parse_args()
    config = load_config(args.config)
    services = list(config.get("services", {}).keys()) if config.get("services") else None
    aggregate(canonical_services=services)
