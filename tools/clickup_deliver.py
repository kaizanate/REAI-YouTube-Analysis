#!/usr/bin/env python3
"""
ClickUp Delivery Tool
Creates or updates a ClickUp task with YouTube research deliverables.

Two modes:
  --create: Creates a new task in the target list (for scheduled reports)
  --update --task-id <id>: Updates an existing task (for on-demand triggered runs)
"""

import argparse
import json
import os
import sys
import time

import requests
from dotenv import load_dotenv

load_dotenv()

CLICKUP_API_BASE = "https://api.clickup.com/api/v2"


def get_headers():
    api_key = os.getenv("CLICKUP_API_KEY")
    if not api_key:
        print("ERROR: CLICKUP_API_KEY not set in .env")
        sys.exit(1)
    return {"Authorization": api_key}


def api_call(method, url, headers, **kwargs):
    """Make an API call with retry on rate limits."""
    for attempt in range(3):
        resp = getattr(requests, method)(url, headers=headers, **kwargs)
        if resp.status_code == 429:
            retry_after = int(resp.headers.get("Retry-After", 2 * (2 ** attempt)))
            print(f"  Rate limited, retrying in {retry_after}s...")
            time.sleep(retry_after)
            continue
        return resp
    return resp


def create_task(list_id, task_name, description, tags, status="review"):
    """Create a new task in the specified list."""
    headers = get_headers()
    url = f"{CLICKUP_API_BASE}/list/{list_id}/task"

    payload = {
        "name": task_name,
        "description": description,
        "tags": tags,
        "status": status,
        "priority": 2,
    }

    resp = api_call("post", url, headers, json=payload)
    if resp.status_code not in (200, 201):
        print(f"ERROR: Failed to create task: {resp.status_code} — {resp.text}")
        sys.exit(1)

    task = resp.json()
    task_id = task["id"]
    task_url = task.get("url", f"https://app.clickup.com/t/{task_id}")
    print(f"  Created task: {task_name}")
    print(f"  Task ID: {task_id}")
    print(f"  URL: {task_url}")
    return task_id, task_url


def update_task(task_id, description, status="complete"):
    """Update an existing task's description and status."""
    headers = get_headers()
    url = f"{CLICKUP_API_BASE}/task/{task_id}"

    payload = {
        "description": description,
        "status": status,
    }

    resp = api_call("put", url, headers, json=payload)
    if resp.status_code != 200:
        print(f"ERROR: Failed to update task: {resp.status_code} — {resp.text}")
        sys.exit(1)

    task = resp.json()
    task_url = task.get("url", f"https://app.clickup.com/t/{task_id}")
    print(f"  Updated task: {task_id}")
    print(f"  Status: {status}")
    print(f"  URL: {task_url}")
    return task_url


def attach_file(task_id, file_path):
    """Attach a file to a task."""
    headers = get_headers()
    url = f"{CLICKUP_API_BASE}/task/{task_id}/attachment"

    filename = os.path.basename(file_path)
    file_size = os.path.getsize(file_path) / (1024 * 1024)

    with open(file_path, "rb") as f:
        resp = api_call(
            "post", url, headers,
            files={"attachment": (filename, f, "application/octet-stream")}
        )

    if resp.status_code != 200:
        print(f"  WARNING: Failed to attach {filename}: {resp.status_code} — {resp.text}")
        return False

    print(f"  Attached: {filename} ({file_size:.1f} MB)")
    return True


def add_comment(task_id, comment_text):
    """Add a comment to a task."""
    headers = get_headers()
    url = f"{CLICKUP_API_BASE}/task/{task_id}/comment"

    payload = {"comment_text": comment_text}
    resp = api_call("post", url, headers, json=payload)

    if resp.status_code != 200:
        print(f"  WARNING: Failed to add comment: {resp.status_code}")
        return False

    print(f"  Added comment to task")
    return True


def build_description(analysis_path):
    """Build a markdown description from analysis data."""
    if not analysis_path or not os.path.exists(analysis_path):
        return "YouTube research report attached."

    with open(analysis_path) as f:
        data = json.load(f)

    lines = ["# YouTube Research Report\n"]
    lines.append(f"**Generated:** {data.get('generated_at', 'N/A')}")
    lines.append(f"**Lookback:** {data.get('lookback_days', 30)} days\n")

    for niche_name, niche_data in data.get("niches", {}).items():
        lines.append(f"## {niche_name}\n")

        trending = niche_data.get("trending", {})
        total = trending.get("total_videos_analyzed", 0)
        lines.append(f"- **{total} videos analyzed**")

        top_videos = trending.get("top_videos_by_views", [])
        if top_videos:
            v = top_videos[0]
            views = v["view_count"]
            fmt = f"{views/1_000_000:.1f}M" if views >= 1_000_000 else f"{views/1_000:.1f}K"
            lines.append(f"- Top video: \"{v['title'][:60]}\" ({fmt} views)")

        channels = niche_data.get("benchmarking", {}).get("channels", [])
        if channels:
            c = channels[0]
            subs = c["subscriber_count"]
            fmt = f"{subs/1_000_000:.1f}M" if subs >= 1_000_000 else f"{subs/1_000:.1f}K"
            lines.append(f"- Top channel: {c['title']} ({fmt} subscribers)")

        keywords = trending.get("top_keywords", [])
        if keywords:
            top_kw = ", ".join(k["keyword"] for k in keywords[:5])
            lines.append(f"- Trending keywords: {top_kw}")

        lines.append("")

    lines.append("---")
    lines.append("*Generated by YouTube Research Automation*")

    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="Deliver YouTube research to ClickUp")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--create", action="store_true", help="Create a new task")
    mode.add_argument("--update", action="store_true", help="Update an existing task")

    parser.add_argument("--task-id", help="Task ID (required for --update)")
    parser.add_argument("--list-id", help="ClickUp list ID (required for --create, or uses CLICKUP_LIST_ID env)")
    parser.add_argument("--task-name", help="Task title (for --create)")
    parser.add_argument("--analysis", default=".tmp/youtube_analysis.json", help="Analysis JSON for description")
    parser.add_argument("--attachments", help="Comma-separated file paths to attach")
    parser.add_argument("--canva-link", help="Optional Canva edit link to include")
    args = parser.parse_args()

    if args.update and not args.task_id:
        print("ERROR: --task-id is required when using --update")
        sys.exit(1)

    print("ClickUp Delivery")

    # Build description from analysis
    description = build_description(args.analysis)

    if args.create:
        list_id = args.list_id or os.getenv("CLICKUP_LIST_ID")
        if not list_id:
            print("ERROR: --list-id or CLICKUP_LIST_ID env var required for --create")
            sys.exit(1)

        from datetime import datetime
        task_name = args.task_name or f"YouTube Research Report — {datetime.now().strftime('%Y-%m-%d')}"
        tags = ["youtube-research", "automated"]

        task_id, task_url = create_task(list_id, task_name, description, tags)
    else:
        task_id = args.task_id
        task_url = update_task(task_id, description, status="complete")

    # Attach files
    if args.attachments:
        files = [f.strip() for f in args.attachments.split(",") if f.strip()]
        for file_path in files:
            if os.path.exists(file_path):
                attach_file(task_id, file_path)
            else:
                print(f"  WARNING: File not found: {file_path}")

    # Add Canva link as comment
    if args.canva_link:
        add_comment(task_id, f"Canva edit link: {args.canva_link}")

    # Add import instructions
    add_comment(
        task_id,
        "💡 To edit in Canva: Open Canva → Create a Design → Import → upload the .pptx file"
    )

    print(f"\nDelivery complete!")
    print(f"  Task URL: {task_url}")


if __name__ == "__main__":
    main()
