#!/usr/bin/env python3
"""
YouTube Data Collection Tool
Collects video and channel data from YouTube Data API v3 for niche research.
Supports both config-file and single-topic modes.
"""

import argparse
import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone

from dotenv import load_dotenv
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

load_dotenv()

DEFAULT_OUTPUT = ".tmp/youtube_raw.json"
DEFAULT_QUOTA_LIMIT = 5000
DEFAULT_LOOKBACK_DAYS = 30
DEFAULT_MAX_RESULTS = 25


class QuotaTracker:
    def __init__(self, limit):
        self.used = 0
        self.limit = limit

    def can_afford(self, cost):
        return self.used + cost <= self.limit

    def spend(self, cost):
        self.used += cost

    def remaining(self):
        return self.limit - self.used


def api_call_with_retry(func, max_retries=3, base_delay=2):
    for attempt in range(max_retries + 1):
        try:
            return func()
        except HttpError as e:
            if e.resp.status == 429:
                delay = base_delay * (2 ** attempt)
                print(f"  Rate limited, retrying in {delay}s...")
                time.sleep(delay)
                if attempt == max_retries:
                    raise
            elif e.resp.status in (500, 503):
                delay = base_delay * (2 ** attempt)
                print(f"  Server error ({e.resp.status}), retrying in {delay}s...")
                time.sleep(delay)
                if attempt == max_retries:
                    raise
            else:
                raise


def search_videos(youtube, query, published_after, max_results, quota):
    """Search for videos matching a query. Costs 100 quota units."""
    if not quota.can_afford(100):
        print(f"  Skipping search '{query}' — insufficient quota ({quota.remaining()} remaining)")
        return []

    print(f"  Searching: '{query}' (cost: 100 units)")
    response = api_call_with_retry(
        lambda: youtube.search().list(
            part="snippet",
            q=query,
            type="video",
            order="viewCount",
            publishedAfter=published_after,
            maxResults=max_results,
            relevanceLanguage="en"
        ).execute()
    )
    quota.spend(100)

    video_ids = []
    for item in response.get("items", []):
        video_ids.append(item["id"]["videoId"])

    print(f"    Found {len(video_ids)} videos")
    return video_ids


def get_video_details(youtube, video_ids, quota):
    """Get detailed stats for videos in batches of 50. Costs 1 unit per batch."""
    videos = []
    for i in range(0, len(video_ids), 50):
        batch = video_ids[i:i + 50]
        if not quota.can_afford(1):
            print(f"  Skipping video batch — insufficient quota")
            break

        response = api_call_with_retry(
            lambda batch=batch: youtube.videos().list(
                part="snippet,statistics,contentDetails",
                id=",".join(batch)
            ).execute()
        )
        quota.spend(1)

        for item in response.get("items", []):
            snippet = item["snippet"]
            stats = item.get("statistics", {})
            videos.append({
                "id": item["id"],
                "title": snippet.get("title", ""),
                "description": snippet.get("description", "")[:500],
                "channel_id": snippet.get("channelId", ""),
                "channel_title": snippet.get("channelTitle", ""),
                "published_at": snippet.get("publishedAt", ""),
                "view_count": int(stats.get("viewCount", 0)),
                "like_count": int(stats.get("likeCount", 0)),
                "comment_count": int(stats.get("commentCount", 0)),
                "duration": item.get("contentDetails", {}).get("duration", ""),
                "tags": snippet.get("tags", []),
                "thumbnail_url": snippet.get("thumbnails", {}).get("high", {}).get("url", ""),
                "category_id": snippet.get("categoryId", ""),
            })

    print(f"    Retrieved details for {len(videos)} videos")
    return videos


def get_channel_details(youtube, channel_ids, quota):
    """Get detailed stats for channels. Costs 1 unit per batch of 50."""
    channels = []
    unique_ids = list(set(channel_ids))

    for i in range(0, len(unique_ids), 50):
        batch = unique_ids[i:i + 50]
        if not quota.can_afford(1):
            print(f"  Skipping channel batch — insufficient quota")
            break

        response = api_call_with_retry(
            lambda batch=batch: youtube.channels().list(
                part="snippet,statistics,brandingSettings,contentDetails",
                id=",".join(batch)
            ).execute()
        )
        quota.spend(1)

        for item in response.get("items", []):
            snippet = item["snippet"]
            stats = item.get("statistics", {})
            channels.append({
                "id": item["id"],
                "title": snippet.get("title", ""),
                "description": snippet.get("description", "")[:500],
                "subscriber_count": int(stats.get("subscriberCount", 0)),
                "video_count": int(stats.get("videoCount", 0)),
                "view_count": int(stats.get("viewCount", 0)),
                "published_at": snippet.get("publishedAt", ""),
                "country": snippet.get("country", ""),
                "custom_url": snippet.get("customUrl", ""),
                "uploads_playlist": item.get("contentDetails", {}).get("relatedPlaylists", {}).get("uploads", ""),
            })

    print(f"    Retrieved details for {len(channels)} channels")
    return channels


def get_seed_channel_videos(youtube, channel, lookback_date, quota):
    """Get recent videos from a seed channel's uploads playlist. Costs 1 unit per page."""
    uploads_playlist = channel.get("uploads_playlist", "")
    if not uploads_playlist:
        return []

    if not quota.can_afford(1):
        return []

    video_ids = []
    response = api_call_with_retry(
        lambda: youtube.playlistItems().list(
            part="snippet",
            playlistId=uploads_playlist,
            maxResults=50
        ).execute()
    )
    quota.spend(1)

    for item in response.get("items", []):
        published = item["snippet"].get("publishedAt", "")
        if published >= lookback_date:
            video_ids.append(item["snippet"]["resourceId"]["videoId"])

    return video_ids


def generate_queries_from_topic(topic):
    """Auto-generate search queries from a single topic string."""
    base = topic.strip()
    return [
        base,
        f"{base} 2026",
        f"{base} tutorial",
        f"best {base}",
    ]


def collect_niche(youtube, niche, published_after, max_results, quota):
    """Collect all data for a single niche."""
    name = niche["name"]
    queries = niche.get("search_queries", [])
    seed_channel_ids = niche.get("seed_channels", [])

    print(f"\n{'='*60}")
    print(f"Collecting data for niche: {name}")
    print(f"{'='*60}")

    # Step 1: Search for videos
    all_video_ids = set()
    for query in queries:
        ids = search_videos(youtube, query, published_after, max_results, quota)
        all_video_ids.update(ids)

    # Step 2: Get seed channel details (if any)
    seed_channels = []
    if seed_channel_ids:
        print(f"\n  Fetching {len(seed_channel_ids)} seed channels...")
        seed_channels = get_channel_details(youtube, seed_channel_ids, quota)

        # Get recent videos from seed channels
        for channel in seed_channels:
            seed_vids = get_seed_channel_videos(youtube, channel, published_after, quota)
            all_video_ids.update(seed_vids)
            print(f"    {channel['title']}: {len(seed_vids)} recent videos")

    # Step 3: Get video details
    print(f"\n  Fetching details for {len(all_video_ids)} unique videos...")
    videos = get_video_details(youtube, list(all_video_ids), quota)

    # Step 4: Discover and fetch channel details
    discovered_channel_ids = set(v["channel_id"] for v in videos)
    seed_ids_set = set(seed_channel_ids)
    new_channel_ids = discovered_channel_ids - seed_ids_set

    print(f"\n  Fetching {len(new_channel_ids)} discovered channels...")
    discovered_channels = get_channel_details(youtube, list(new_channel_ids), quota)

    all_channels = seed_channels + discovered_channels

    print(f"\n  Niche '{name}' complete: {len(videos)} videos, {len(all_channels)} channels")
    return {"videos": videos, "channels": all_channels}


def main():
    parser = argparse.ArgumentParser(description="Collect YouTube data for niche research")
    parser.add_argument("--config", help="Path to JSON config file")
    parser.add_argument("--topic", help="Single topic string (auto-generates queries)")
    parser.add_argument("--lookback-days", type=int, default=DEFAULT_LOOKBACK_DAYS)
    parser.add_argument("--max-results", type=int, default=DEFAULT_MAX_RESULTS)
    parser.add_argument("--output", default=DEFAULT_OUTPUT)
    parser.add_argument("--quota-limit", type=int, default=DEFAULT_QUOTA_LIMIT)
    args = parser.parse_args()

    api_key = os.getenv("YOUTUBE_API_KEY")
    if not api_key:
        print("ERROR: YOUTUBE_API_KEY not set in .env")
        sys.exit(1)

    youtube = build("youtube", "v3", developerKey=api_key)
    quota = QuotaTracker(args.quota_limit)

    # Build niche list from config or topic
    if args.config:
        with open(args.config) as f:
            config = json.load(f)
        niches = config["niches"]
        lookback = config.get("lookback_days", args.lookback_days)
    elif args.topic:
        niches = [{
            "name": args.topic,
            "search_queries": generate_queries_from_topic(args.topic),
            "seed_channels": []
        }]
        lookback = args.lookback_days
    else:
        print("ERROR: Provide either --config or --topic")
        sys.exit(1)

    published_after = (datetime.now(timezone.utc) - timedelta(days=lookback)).strftime("%Y-%m-%dT%H:%M:%SZ")

    print(f"YouTube Data Collection")
    print(f"  Lookback: {lookback} days (since {published_after})")
    print(f"  Quota limit: {args.quota_limit} units")
    print(f"  Niches: {', '.join(n['name'] for n in niches)}")

    # Collect data for each niche
    results = {}
    for niche in niches:
        if not quota.can_afford(100):
            print(f"\nWARNING: Low quota ({quota.remaining()} remaining), skipping niche '{niche['name']}'")
            continue
        results[niche["name"]] = collect_niche(youtube, niche, published_after, args.max_results, quota)

    # Write output
    output = {
        "collected_at": datetime.now(timezone.utc).isoformat(),
        "lookback_days": lookback,
        "published_after": published_after,
        "niches": results,
        "quota_used": quota.used,
        "quota_limit": args.quota_limit,
    }

    os.makedirs(os.path.dirname(args.output) or ".", exist_ok=True)
    with open(args.output, "w") as f:
        json.dump(output, f, indent=2)

    print(f"\n{'='*60}")
    print(f"Collection complete!")
    print(f"  Total quota used: {quota.used}/{args.quota_limit}")
    print(f"  Output: {args.output}")
    for name, data in results.items():
        print(f"  {name}: {len(data['videos'])} videos, {len(data['channels'])} channels")
    print(f"{'='*60}")


if __name__ == "__main__":
    main()
