#!/usr/bin/env python3
"""Fetch Google reviews for a single competitor.

Uses Serper.dev Google Maps search (free, no extra API needed).
Optionally uses Google Places API if GOOGLE_PLACES_API_KEY is set.

Usage:
    python tools/fetch_reviews.py "Company Name" --domain example.com
    python tools/fetch_reviews.py "Company Name" --domain example.com --config configs/client.json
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

POSITIVE_WORDS = {
    "great", "excellent", "amazing", "wonderful", "fantastic", "professional",
    "love", "loved", "best", "highly recommend", "outstanding", "perfect",
    "beautiful", "impressed", "quality", "talented", "reliable", "responsive",
    "quick", "fast", "easy", "friendly", "creative", "stunning",
}
NEGATIVE_WORDS = {
    "bad", "terrible", "awful", "worst", "poor", "disappointed", "horrible",
    "unprofessional", "slow", "late", "rude", "overpriced", "expensive",
    "never again", "waste", "avoid", "mediocre", "lacking",
}


def analyze_sentiment(text):
    text_lower = text.lower()
    pos = sum(1 for w in POSITIVE_WORDS if w in text_lower)
    neg = sum(1 for w in NEGATIVE_WORDS if w in text_lower)
    if pos > neg * 2:
        return "positive"
    elif neg > pos:
        return "negative"
    elif pos > 0 or neg > 0:
        return "mixed"
    return "neutral"


def fetch_via_serper(business_name, location, api_key):
    try:
        resp = requests.post(
            "https://google.serper.dev/maps",
            headers={"X-API-KEY": api_key, "Content-Type": "application/json"},
            json={"q": f"{business_name} {location}", "num": 1},
            timeout=15,
        )
        resp.raise_for_status()
        data = resp.json()
    except requests.exceptions.RequestException as e:
        print(f"  WARNING: Serper maps search failed: {e}")
        return None

    places = data.get("places", [])
    if not places:
        return None

    place = places[0]
    return {
        "source": "serper_maps",
        "place_name": place.get("title", business_name),
        "address": place.get("address", ""),
        "google_rating": place.get("rating"),
        "review_count": place.get("ratingCount", 0),
        "website": place.get("website", ""),
        "reviews": [],
    }


def fetch_via_places_api(business_name, location, api_key):
    try:
        resp = requests.post(
            "https://places.googleapis.com/v1/places:searchText",
            headers={
                "Content-Type": "application/json",
                "X-Goog-Api-Key": api_key,
                "X-Goog-FieldMask": "places.id,places.displayName,places.formattedAddress,places.rating,places.userRatingCount,places.reviews,places.websiteUri",
            },
            json={"textQuery": f"{business_name} {location}", "maxResultCount": 1},
            timeout=15,
        )
        resp.raise_for_status()
        data = resp.json()
    except requests.exceptions.RequestException as e:
        print(f"  WARNING: Places API search failed: {e}")
        return None

    places = data.get("places", [])
    if not places:
        return None
    place = places[0]
    reviews = []
    for review in place.get("reviews", [])[:5]:
        review_text = review.get("text", {}).get("text", "")
        reviews.append({
            "author": review.get("authorAttribution", {}).get("displayName", "Anonymous"),
            "rating": review.get("rating", 0),
            "text": review_text[:300],
            "date": review.get("relativePublishTimeDescription", ""),
        })
    return {
        "source": "google_places_api",
        "place_name": place.get("displayName", {}).get("text", business_name),
        "address": place.get("formattedAddress", ""),
        "google_rating": place.get("rating"),
        "review_count": place.get("userRatingCount", 0),
        "website": place.get("websiteUri", ""),
        "reviews": reviews,
    }


def fetch_reviews(business_name, domain="", location="Vancouver, BC"):
    print(f"Fetching reviews for {business_name}...")

    places_key = os.getenv("GOOGLE_PLACES_API_KEY")
    serper_key = os.getenv("SERPER_API_KEY")

    if not places_key and not serper_key:
        print("WARNING: No API keys configured for reviews")
        output = {
            "_meta": {"tool": "fetch_reviews", "timestamp": datetime.now(timezone.utc).isoformat(), "status": "error", "errors": ["No API keys configured"]},
            "domain": domain, "business_name": business_name, "google_rating": None, "review_count": 0, "reviews": [], "sentiment": None,
        }
        save_output(output, domain)
        return output

    result = None
    errors = []

    if places_key:
        print("  Trying Google Places API...")
        result = fetch_via_places_api(business_name, location, places_key)
        if result:
            print(f"  Found: {result['place_name']} — {result['google_rating']}/5 ({result['review_count']} reviews)")

    if not result and serper_key:
        print("  Trying Serper Maps fallback...")
        result = fetch_via_serper(business_name, location, serper_key)
        if result:
            print(f"  Found: {result['place_name']} — {result['google_rating']}/5 ({result['review_count']} reviews)")

    if not result:
        errors.append(f"Could not find Google listing for {business_name}")
        print(f"  WARNING: No Google listing found")
        result = {"source": "none", "place_name": business_name, "google_rating": None, "review_count": 0, "reviews": []}

    all_review_text = " ".join(r.get("text", "") for r in result.get("reviews", []))
    sentiment = analyze_sentiment(all_review_text) if all_review_text else None

    output = {
        "_meta": {"tool": "fetch_reviews", "timestamp": datetime.now(timezone.utc).isoformat(), "status": "success" if not errors else "partial", "errors": errors, "source": result.get("source", "none")},
        "domain": domain,
        "business_name": result.get("place_name", business_name),
        "address": result.get("address", ""),
        "google_rating": result.get("google_rating"),
        "review_count": result.get("review_count", 0),
        "reviews": result.get("reviews", []),
        "sentiment": sentiment,
    }

    save_output(output, domain)
    return output


def save_output(output, domain):
    os.makedirs(TMP_DIR, exist_ok=True)
    safe_domain = domain.replace(".", "_") if domain else "unknown"
    output_path = os.path.join(TMP_DIR, f"reviews_{safe_domain}.json")
    with open(output_path, "w") as f:
        json.dump(output, f, indent=2)
    print(f"  Saved to {output_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Fetch Google reviews for a competitor")
    add_config_arg(parser)
    parser.add_argument("business_name", help="Business name to search for")
    parser.add_argument("--domain", default="", help="Domain name for file naming")
    parser.add_argument("--location", default=None, help="Location context (overrides config)")
    args = parser.parse_args()
    config = load_config(args.config)
    location = args.location or config.get("reviews", {}).get("location", "")
    fetch_reviews(args.business_name, domain=args.domain, location=location)
