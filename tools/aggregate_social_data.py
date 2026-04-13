#!/usr/bin/env python3
"""Aggregate all social media data into a comparative dataset.

Usage:
    python tools/aggregate_social_data.py

Output:
    .tmp/competitors_social.json
"""

import glob
import json
import os
from datetime import datetime, timezone

TMP_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".tmp")


def aggregate():
    pattern = os.path.join(TMP_DIR, "social_*.json")
    files = sorted(glob.glob(pattern))

    if not files:
        print("No social media data found in .tmp/")
        return None

    competitors = []
    errors = []

    for filepath in files:
        try:
            with open(filepath) as f:
                data = json.load(f)
            competitors.append({
                "domain": data.get("domain", ""),
                "platforms": data.get("platforms", {}),
                "urls": data.get("urls", {}),
            })
        except (json.JSONDecodeError, KeyError) as e:
            errors.append(f"Failed to read {filepath}: {e}")

    if not competitors:
        print("ERROR: No valid social data to aggregate")
        return None

    platform_comparison = {}
    for platform in ["instagram", "facebook", "tiktok"]:
        entries = []
        for comp in competitors:
            pdata = comp.get("platforms", {}).get(platform, {})
            followers = pdata.get("followers")
            if followers is not None:
                entries.append({"domain": comp["domain"], "followers": followers, "posts_count": pdata.get("posts_count"), "engagement_rate": pdata.get("engagement_rate")})
        entries.sort(key=lambda x: -(x["followers"] or 0))
        platform_comparison[platform] = {"competitors_present": len(entries), "rankings": entries}

    total_followers = {}
    for comp in competitors:
        total = 0
        for platform in ["instagram", "facebook", "tiktok"]:
            pdata = comp.get("platforms", {}).get(platform, {})
            followers = pdata.get("followers")
            if followers:
                total += followers
        total_followers[comp["domain"]] = total

    engagement_rankings = sorted(total_followers.items(), key=lambda x: -x[1])

    output = {
        "_meta": {"tool": "aggregate_social_data", "timestamp": datetime.now(timezone.utc).isoformat(), "status": "success" if not errors else "partial", "errors": errors, "competitors_analyzed": len(competitors)},
        "competitors": competitors,
        "platform_comparison": platform_comparison,
        "total_followers_ranking": [{"domain": d, "total_followers": c} for d, c in engagement_rankings],
        "summary": {
            "platform_adoption": {p: data["competitors_present"] for p, data in platform_comparison.items()},
            "leader_by_platform": {p: data["rankings"][0]["domain"] if data["rankings"] else None for p, data in platform_comparison.items()},
        },
    }

    output_path = os.path.join(TMP_DIR, "competitors_social.json")
    with open(output_path, "w") as f:
        json.dump(output, f, indent=2)

    print(f"Aggregated social data for {len(competitors)} competitors")
    for platform, data in platform_comparison.items():
        print(f"\n  {platform.capitalize()} ({data['competitors_present']} present):")
        for entry in data["rankings"][:5]:
            print(f"    {entry['domain']:<30} {entry['followers'] or 'N/A':>10} followers")

    print(f"\nSaved to {output_path}")
    return output


if __name__ == "__main__":
    aggregate()
