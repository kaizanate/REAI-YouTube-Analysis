#!/usr/bin/env python3
"""
YouTube Data Analysis Tool
Processes raw YouTube data into structured insights:
  - Trending videos & topics
  - Channel benchmarking
  - Content strategy patterns
"""

import argparse
import json
import os
import re
import sys
from collections import Counter
from datetime import datetime

DEFAULT_INPUT = ".tmp/youtube_raw.json"
DEFAULT_OUTPUT = ".tmp/youtube_analysis.json"

STOP_WORDS = {
    "the", "a", "an", "and", "or", "but", "in", "on", "at", "to", "for",
    "of", "with", "by", "from", "is", "it", "this", "that", "was", "are",
    "be", "has", "had", "have", "do", "does", "did", "will", "would", "can",
    "could", "should", "may", "might", "i", "you", "he", "she", "we", "they",
    "my", "your", "his", "her", "our", "its", "how", "what", "why", "when",
    "where", "who", "which", "not", "no", "so", "if", "as", "up", "out",
    "about", "just", "get", "make", "like", "new", "one", "all", "more",
    "into", "over", "also", "than", "most", "very", "much", "been", "being",
    "here", "there", "then", "now", "only", "every", "each", "any", "some",
    "|", "-", "–", "—", "&", "+",
}


def parse_duration(iso_duration):
    """Parse ISO 8601 duration (PT1H2M3S) to minutes."""
    if not iso_duration:
        return 0
    match = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso_duration)
    if not match:
        return 0
    hours = int(match.group(1) or 0)
    minutes = int(match.group(2) or 0)
    seconds = int(match.group(3) or 0)
    return hours * 60 + minutes + seconds / 60


def duration_bucket(minutes):
    """Categorize video duration into buckets."""
    if minutes < 5:
        return "Short (<5m)"
    elif minutes < 15:
        return "Medium (5-15m)"
    elif minutes < 30:
        return "Long (15-30m)"
    else:
        return "Extended (30m+)"


def engagement_rate(video):
    """Calculate engagement rate: (likes + comments) / views."""
    views = video.get("view_count", 0)
    if views == 0:
        return 0
    likes = video.get("like_count", 0)
    comments = video.get("comment_count", 0)
    return (likes + comments) / views


def extract_keywords(titles):
    """Extract meaningful keywords and bigrams from video titles."""
    words = []
    for title in titles:
        cleaned = re.sub(r"[^\w\s]", " ", title.lower())
        tokens = [w for w in cleaned.split() if w not in STOP_WORDS and len(w) > 2]
        words.extend(tokens)

    # Unigrams
    unigram_counts = Counter(words)

    # Bigrams
    bigrams = []
    for title in titles:
        cleaned = re.sub(r"[^\w\s]", " ", title.lower())
        tokens = [w for w in cleaned.split() if w not in STOP_WORDS and len(w) > 2]
        for i in range(len(tokens) - 1):
            bigrams.append(f"{tokens[i]} {tokens[i+1]}")
    bigram_counts = Counter(bigrams)

    # Combine and rank
    all_keywords = []
    for word, count in unigram_counts.most_common(30):
        all_keywords.append({"keyword": word, "count": count, "type": "unigram"})
    for bigram, count in bigram_counts.most_common(15):
        if count >= 2:
            all_keywords.append({"keyword": bigram, "count": count, "type": "bigram"})

    return sorted(all_keywords, key=lambda x: x["count"], reverse=True)[:20]


def analyze_title_patterns(videos):
    """Analyze what title patterns correlate with higher views."""
    patterns = {
        "has_number": {"videos": [], "label": "Contains Numbers"},
        "has_question": {"videos": [], "label": "Question Format"},
        "has_brackets": {"videos": [], "label": "Has [Brackets]"},
        "has_emoji": {"videos": [], "label": "Contains Emoji"},
        "all_caps_word": {"videos": [], "label": "Has ALL CAPS Word"},
        "short_title": {"videos": [], "label": "Short Title (≤50 chars)"},
        "long_title": {"videos": [], "label": "Long Title (>80 chars)"},
    }

    for v in videos:
        title = v.get("title", "")
        if re.search(r"\d+", title):
            patterns["has_number"]["videos"].append(v)
        if "?" in title:
            patterns["has_question"]["videos"].append(v)
        if re.search(r"[\[\(].*[\]\)]", title):
            patterns["has_brackets"]["videos"].append(v)
        if re.search(r"[^\w\s\-\[\]\(\).,!?:;\'\"&|/\\@#$%^*+=~`<>{}]", title):
            patterns["has_emoji"]["videos"].append(v)
        if re.search(r"\b[A-Z]{2,}\b", title):
            patterns["all_caps_word"]["videos"].append(v)
        if len(title) <= 50:
            patterns["short_title"]["videos"].append(v)
        if len(title) > 80:
            patterns["long_title"]["videos"].append(v)

    results = []
    total_avg = sum(v["view_count"] for v in videos) / max(len(videos), 1)

    for key, data in patterns.items():
        vids = data["videos"]
        if len(vids) < 2:
            continue
        avg_views = sum(v["view_count"] for v in vids) / len(vids)
        results.append({
            "pattern": data["label"],
            "count": len(vids),
            "avg_views": round(avg_views),
            "vs_average": round(avg_views / max(total_avg, 1), 2),
            "pct_of_total": round(len(vids) / max(len(videos), 1) * 100, 1),
        })

    return sorted(results, key=lambda x: x["avg_views"], reverse=True)


def analyze_posting_schedule(videos):
    """Build posting frequency and performance matrices by day/hour."""
    frequency = {}  # {day: {hour: count}}
    views = {}      # {day: {hour: total_views}}
    day_names = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

    for day in day_names:
        frequency[day] = {str(h): 0 for h in range(24)}
        views[day] = {str(h): 0 for h in range(24)}

    for v in videos:
        published = v.get("published_at", "")
        if not published:
            continue
        try:
            dt = datetime.fromisoformat(published.replace("Z", "+00:00"))
            day = day_names[dt.weekday()]
            hour = str(dt.hour)
            frequency[day][hour] += 1
            views[day][hour] += v.get("view_count", 0)
        except (ValueError, IndexError):
            continue

    # Calculate average views per slot
    avg_views = {}
    for day in day_names:
        avg_views[day] = {}
        for h in range(24):
            hour = str(h)
            count = frequency[day][hour]
            avg_views[day][hour] = round(views[day][hour] / count) if count > 0 else 0

    # Find best posting times
    best_slots = []
    for day in day_names:
        for h in range(24):
            hour = str(h)
            if frequency[day][hour] >= 2 and avg_views[day][hour] > 0:
                best_slots.append({
                    "day": day,
                    "hour": h,
                    "avg_views": avg_views[day][hour],
                    "video_count": frequency[day][hour],
                })
    best_slots.sort(key=lambda x: x["avg_views"], reverse=True)

    return {
        "frequency_matrix": frequency,
        "avg_views_matrix": avg_views,
        "best_posting_times": best_slots[:10],
    }


def analyze_duration_performance(videos):
    """Analyze how video duration correlates with performance."""
    buckets = {}
    for v in videos:
        minutes = parse_duration(v.get("duration", ""))
        bucket = duration_bucket(minutes)
        if bucket not in buckets:
            buckets[bucket] = {"videos": [], "total_views": 0, "total_engagement": 0}
        buckets[bucket]["videos"].append(v)
        buckets[bucket]["total_views"] += v.get("view_count", 0)
        buckets[bucket]["total_engagement"] += engagement_rate(v)

    results = []
    for bucket_name in ["Short (<5m)", "Medium (5-15m)", "Long (15-30m)", "Extended (30m+)"]:
        data = buckets.get(bucket_name, {"videos": [], "total_views": 0, "total_engagement": 0})
        count = len(data["videos"])
        if count == 0:
            continue
        results.append({
            "bucket": bucket_name,
            "count": count,
            "avg_views": round(data["total_views"] / count),
            "avg_engagement": round(data["total_engagement"] / count, 4),
        })

    return results


def analyze_niche(niche_name, data):
    """Run all analysis for a single niche."""
    videos = data.get("videos", [])
    channels = data.get("channels", [])

    if not videos:
        print(f"  WARNING: No videos found for niche '{niche_name}'")
        return None

    print(f"\nAnalyzing niche: {niche_name} ({len(videos)} videos, {len(channels)} channels)")

    # Compute engagement rate for each video
    for v in videos:
        v["engagement_rate"] = round(engagement_rate(v), 4)

    # 1. Trending Videos & Topics
    top_by_views = sorted(videos, key=lambda x: x["view_count"], reverse=True)[:20]
    top_by_engagement = sorted(videos, key=lambda x: x["engagement_rate"], reverse=True)[:20]

    # Composite score: normalize views and engagement, weighted average
    max_views = max(v["view_count"] for v in videos) or 1
    max_engagement = max(v["engagement_rate"] for v in videos) or 1
    for v in videos:
        v["composite_score"] = round(
            0.6 * (v["view_count"] / max_views) +
            0.4 * (v["engagement_rate"] / max_engagement), 4
        )
    top_by_composite = sorted(videos, key=lambda x: x["composite_score"], reverse=True)[:20]

    titles = [v["title"] for v in videos]
    keywords = extract_keywords(titles)

    trending = {
        "top_videos_by_views": top_by_views,
        "top_videos_by_engagement": top_by_engagement,
        "top_videos_composite": top_by_composite,
        "top_keywords": keywords,
        "total_videos_analyzed": len(videos),
    }

    # 2. Channel Benchmarking
    for ch in channels:
        video_count = ch.get("video_count", 0)
        ch["avg_views_per_video"] = round(ch["view_count"] / video_count) if video_count > 0 else 0

        published = ch.get("published_at", "")
        if published:
            try:
                created = datetime.fromisoformat(published.replace("Z", "+00:00"))
                months_active = max((datetime.now(created.tzinfo) - created).days / 30, 1)
                ch["uploads_per_month"] = round(video_count / months_active, 1)
            except ValueError:
                ch["uploads_per_month"] = 0
        else:
            ch["uploads_per_month"] = 0

    channels_ranked = sorted(channels, key=lambda x: x["subscriber_count"], reverse=True)

    benchmarking = {
        "channels": channels_ranked[:20],
        "total_channels": len(channels),
        "avg_subscriber_count": round(sum(c["subscriber_count"] for c in channels) / max(len(channels), 1)),
        "avg_views_per_video": round(sum(c["avg_views_per_video"] for c in channels) / max(len(channels), 1)),
    }

    # 3. Content Strategy
    strategy = {
        "duration_analysis": analyze_duration_performance(videos),
        "posting_schedule": analyze_posting_schedule(videos),
        "title_patterns": analyze_title_patterns(videos),
    }

    return {
        "trending": trending,
        "benchmarking": benchmarking,
        "strategy": strategy,
    }


def main():
    parser = argparse.ArgumentParser(description="Analyze YouTube data for insights")
    parser.add_argument("--input", default=DEFAULT_INPUT)
    parser.add_argument("--output", default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    if not os.path.exists(args.input):
        print(f"ERROR: Input file not found: {args.input}")
        sys.exit(1)

    with open(args.input) as f:
        raw_data = json.load(f)

    print(f"YouTube Data Analysis")
    print(f"  Input: {args.input}")
    print(f"  Collected at: {raw_data.get('collected_at', 'unknown')}")

    results = {}
    for niche_name, niche_data in raw_data.get("niches", {}).items():
        analysis = analyze_niche(niche_name, niche_data)
        if analysis:
            results[niche_name] = analysis

    output = {
        "generated_at": datetime.now().isoformat(),
        "source_collected_at": raw_data.get("collected_at", ""),
        "lookback_days": raw_data.get("lookback_days", 0),
        "niches": results,
    }

    os.makedirs(os.path.dirname(args.output) or ".", exist_ok=True)
    with open(args.output, "w") as f:
        json.dump(output, f, indent=2)

    print(f"\nAnalysis complete!")
    print(f"  Output: {args.output}")
    for name, data in results.items():
        t = data["trending"]
        b = data["benchmarking"]
        print(f"  {name}: {t['total_videos_analyzed']} videos, {b['total_channels']} channels analyzed")
        if t["top_keywords"]:
            top_kw = ", ".join(k["keyword"] for k in t["top_keywords"][:5])
            print(f"    Top keywords: {top_kw}")


if __name__ == "__main__":
    main()
