#!/usr/bin/env python3
"""Aggregate all review data into a comparative dataset.

Usage:
    python tools/aggregate_reviews_data.py

Output:
    .tmp/competitors_reviews.json
"""

import glob
import json
import os
from datetime import datetime, timezone

TMP_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".tmp")


def aggregate():
    pattern = os.path.join(TMP_DIR, "reviews_*.json")
    files = sorted(glob.glob(pattern))

    if not files:
        print("No review data found in .tmp/")
        return None

    competitors = []
    errors = []

    for filepath in files:
        try:
            with open(filepath) as f:
                data = json.load(f)
            competitors.append({
                "domain": data.get("domain", ""),
                "business_name": data.get("business_name", ""),
                "google_rating": data.get("google_rating"),
                "review_count": data.get("review_count", 0),
                "sentiment": data.get("sentiment"),
                "reviews": data.get("reviews", []),
                "source": data.get("_meta", {}).get("source", "unknown"),
            })
        except (json.JSONDecodeError, KeyError) as e:
            errors.append(f"Failed to read {filepath}: {e}")

    if not competitors:
        print("ERROR: No valid review data to aggregate")
        return None

    rated = [c for c in competitors if c["google_rating"] is not None]
    unrated = [c for c in competitors if c["google_rating"] is None]
    rated.sort(key=lambda x: (-x["google_rating"], -x["review_count"]))
    sorted_competitors = rated + unrated

    ratings = [c["google_rating"] for c in rated]
    avg_rating = sum(ratings) / len(ratings) if ratings else None
    review_counts = [c["review_count"] for c in competitors if c["review_count"]]
    avg_reviews = sum(review_counts) / len(review_counts) if review_counts else 0

    output = {
        "_meta": {
            "tool": "aggregate_reviews_data",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "status": "success" if not errors else "partial",
            "errors": errors,
            "competitors_analyzed": len(competitors),
        },
        "competitors": sorted_competitors,
        "summary": {
            "average_rating": round(avg_rating, 2) if avg_rating else None,
            "average_review_count": round(avg_reviews, 1),
            "highest_rated": rated[0]["domain"] if rated else None,
            "most_reviewed": max(competitors, key=lambda x: x["review_count"])["domain"] if competitors else None,
        },
    }

    output_path = os.path.join(TMP_DIR, "competitors_reviews.json")
    with open(output_path, "w") as f:
        json.dump(output, f, indent=2)

    print(f"Aggregated reviews for {len(competitors)} competitors")
    for i, comp in enumerate(sorted_competitors, 1):
        rating = f"{comp['google_rating']}/5" if comp['google_rating'] else "N/A"
        print(f"  {i}. {comp['domain']:<30} {rating:<8} ({comp['review_count']} reviews)")

    print(f"\nSaved to {output_path}")
    return output


if __name__ == "__main__":
    aggregate()
