#!/usr/bin/env python3
"""Analyze public social media presence for a single competitor.

Usage:
    python tools/analyze_social_media.py --domain example.com \
        --instagram "https://instagram.com/example" \
        --facebook "https://facebook.com/example" \
        --tiktok "https://tiktok.com/@example"

Optional .env keys:
    ENSEMBLEDATA_API_KEY — for Instagram/TikTok data
"""

import argparse
import json
import os
import re
from datetime import datetime, timezone

import requests
from bs4 import BeautifulSoup
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"))

TMP_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".tmp")

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
}


def extract_instagram_username(url):
    match = re.search(r'instagram\.com/([^/?#]+)', url)
    return match.group(1) if match else ""


def extract_tiktok_username(url):
    match = re.search(r'tiktok\.com/@?([^/?#]+)', url)
    return match.group(1) if match else ""


def fetch_instagram_ensembledata(username, api_key):
    try:
        resp = requests.get(
            "https://ensembledata.com/apis/instagram/user/info",
            params={"username": username, "token": api_key},
            timeout=15,
        )
        resp.raise_for_status()
        data = resp.json().get("data", {})
        return {
            "followers": data.get("follower_count", 0),
            "following": data.get("following_count", 0),
            "posts_count": data.get("media_count", 0),
            "bio": data.get("biography", ""),
            "engagement_rate": None,
            "source": "ensembledata",
        }
    except Exception as e:
        print(f"    EnsembleData Instagram failed: {e}")
        return None


def fetch_tiktok_ensembledata(username, api_key):
    try:
        resp = requests.get(
            "https://ensembledata.com/apis/tt/user/info",
            params={"username": username, "token": api_key},
            timeout=15,
        )
        resp.raise_for_status()
        data = resp.json().get("data", {})
        stats = data.get("stats", {})
        return {
            "followers": stats.get("followerCount", 0),
            "following": stats.get("followingCount", 0),
            "posts_count": stats.get("videoCount", 0),
            "likes": stats.get("heartCount", 0),
            "bio": data.get("user", {}).get("signature", ""),
            "engagement_rate": None,
            "source": "ensembledata",
        }
    except Exception as e:
        print(f"    EnsembleData TikTok failed: {e}")
        return None


def fetch_basic_meta(url):
    try:
        resp = requests.get(url, headers=HEADERS, timeout=10)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "lxml")
        data = {}
        for meta in soup.find_all("meta"):
            content = meta.get("content", "")
            if "follower" in content.lower():
                numbers = re.findall(r'([\d,.]+[KMkm]?)\s*[Ff]ollower', content)
                if numbers:
                    data["followers_text"] = numbers[0]
        return data if data else None
    except Exception:
        return None


def parse_follower_count(text):
    if not text:
        return None
    text = text.strip().upper().replace(",", "")
    try:
        if "K" in text:
            return int(float(text.replace("K", "")) * 1000)
        elif "M" in text:
            return int(float(text.replace("M", "")) * 1000000)
        else:
            return int(float(text))
    except ValueError:
        return None


def analyze_social_media(domain, instagram_url="", facebook_url="", tiktok_url=""):
    print(f"Analyzing social media for {domain}...")

    ensemble_key = os.getenv("ENSEMBLEDATA_API_KEY")
    platforms = {}
    errors = []

    # Instagram
    if instagram_url:
        username = extract_instagram_username(instagram_url)
        print(f"  Instagram: @{username}")
        ig_data = None
        if ensemble_key and username:
            ig_data = fetch_instagram_ensembledata(username, ensemble_key)
        if not ig_data:
            meta = fetch_basic_meta(instagram_url)
            if meta and "followers_text" in meta:
                ig_data = {"followers": parse_follower_count(meta["followers_text"]), "posts_count": None, "bio": "", "engagement_rate": None, "source": "meta_scrape"}
        if ig_data:
            platforms["instagram"] = ig_data
            print(f"    Followers: {ig_data.get('followers', 'N/A')}")
        else:
            errors.append("Could not fetch Instagram data")
            platforms["instagram"] = {"followers": None, "source": "unavailable"}
            print(f"    Data unavailable")
    else:
        print("  Instagram: No URL provided")

    # Facebook
    if facebook_url:
        print(f"  Facebook: {facebook_url}")
        meta = fetch_basic_meta(facebook_url)
        if meta and "followers_text" in meta:
            platforms["facebook"] = {"followers": parse_follower_count(meta["followers_text"]), "source": "meta_scrape"}
        else:
            platforms["facebook"] = {"followers": None, "source": "unavailable"}
            errors.append("Could not fetch Facebook data")
            print(f"    Data unavailable (platform restrictions)")
    else:
        print("  Facebook: No URL provided")

    # TikTok
    if tiktok_url:
        username = extract_tiktok_username(tiktok_url)
        print(f"  TikTok: @{username}")
        tt_data = None
        if ensemble_key and username:
            tt_data = fetch_tiktok_ensembledata(username, ensemble_key)
        if not tt_data:
            meta = fetch_basic_meta(tiktok_url)
            if meta and "followers_text" in meta:
                tt_data = {"followers": parse_follower_count(meta["followers_text"]), "posts_count": None, "bio": "", "engagement_rate": None, "source": "meta_scrape"}
        if tt_data:
            platforms["tiktok"] = tt_data
            print(f"    Followers: {tt_data.get('followers', 'N/A')}")
        else:
            errors.append("Could not fetch TikTok data")
            platforms["tiktok"] = {"followers": None, "source": "unavailable"}
            print(f"    Data unavailable")
    else:
        print("  TikTok: No URL provided")

    has_any_data = any(p.get("followers") is not None for p in platforms.values())

    output = {
        "_meta": {"tool": "analyze_social_media", "timestamp": datetime.now(timezone.utc).isoformat(), "status": "success" if has_any_data and not errors else ("partial" if has_any_data else "error"), "errors": errors},
        "domain": domain,
        "platforms": platforms,
        "urls": {"instagram": instagram_url, "facebook": facebook_url, "tiktok": tiktok_url},
    }

    os.makedirs(TMP_DIR, exist_ok=True)
    safe_domain = domain.replace(".", "_")
    output_path = os.path.join(TMP_DIR, f"social_{safe_domain}.json")
    with open(output_path, "w") as f:
        json.dump(output, f, indent=2)

    print(f"  Saved to {output_path}")
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Analyze social media for a competitor")
    parser.add_argument("--domain", required=True, help="Competitor domain")
    parser.add_argument("--instagram", default="", help="Instagram profile URL")
    parser.add_argument("--facebook", default="", help="Facebook page URL")
    parser.add_argument("--tiktok", default="", help="TikTok profile URL")
    args = parser.parse_args()
    analyze_social_media(args.domain, args.instagram, args.facebook, args.tiktok)
