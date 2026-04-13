#!/usr/bin/env python3
"""
ClickUp Delivery Tool
Creates or updates a ClickUp task with YouTube research deliverables.

Two modes:
  --create: Creates a new task in the target list (for scheduled reports)
  --update --task-id <id>: Updates an existing task (for on-demand triggered runs)

Features:
  - Rich research summary in task description
  - Auto-assigns to configured user
  - Moves task to "ready for review" (or fallback status)
  - @mentions assignee in a comment with task context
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

# Default assignee — Keric Wu
DEFAULT_ASSIGNEE_ID = 66631829

# Status preferences (in order of preference, tool tries each until one works)
STATUS_AFTER_DELIVERY = ["ready for review", "review", "done"]
STATUS_FOR_NEW_TASK = ["research", "to research", "backlog"]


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


def get_list_statuses(list_id):
    """Get available statuses for a list."""
    headers = get_headers()
    resp = api_call("get", f"{CLICKUP_API_BASE}/list/{list_id}", headers)
    if resp.status_code == 200:
        return [s["status"] for s in resp.json().get("statuses", [])]
    return []


def pick_status(available, preferences):
    """Pick the first matching status from preferences that exists in available."""
    available_lower = [s.lower() for s in available]
    for pref in preferences:
        if pref.lower() in available_lower:
            idx = available_lower.index(pref.lower())
            return available[idx]
    return available[0] if available else None


def create_task(list_id, task_name, description, tags, assignee_id=None):
    """Create a new task in the specified list, assigned to user."""
    headers = get_headers()
    url = f"{CLICKUP_API_BASE}/list/{list_id}/task"

    available_statuses = get_list_statuses(list_id)
    status = pick_status(available_statuses, STATUS_FOR_NEW_TASK)

    payload = {
        "name": task_name,
        "description": description,
        "tags": tags,
        "priority": 2,
    }
    if status:
        payload["status"] = status
    if assignee_id:
        payload["assignees"] = [assignee_id]

    resp = api_call("post", url, headers, json=payload)
    if resp.status_code not in (200, 201):
        print(f"ERROR: Failed to create task: {resp.status_code} — {resp.text}")
        sys.exit(1)

    task = resp.json()
    task_id = task["id"]
    task_url = task.get("url", f"https://app.clickup.com/t/{task_id}")
    print(f"  Created task: {task_name}")
    print(f"  Task ID: {task_id}")
    print(f"  Status: {status}")
    if assignee_id:
        print(f"  Assigned to user: {assignee_id}")
    print(f"  URL: {task_url}")
    return task_id, task_url


def update_task_status(task_id, list_id=None, status_override=None):
    """Move a task to the review status."""
    headers = get_headers()
    url = f"{CLICKUP_API_BASE}/task/{task_id}"

    if status_override:
        target_status = status_override
    elif list_id:
        available_statuses = get_list_statuses(list_id)
        target_status = pick_status(available_statuses, STATUS_AFTER_DELIVERY)
    else:
        target_status = "done"

    resp = api_call("put", url, headers, json={"status": target_status})
    if resp.status_code == 200:
        print(f"  Status updated to: {target_status}")
    else:
        print(f"  WARNING: Could not set status to '{target_status}': {resp.status_code}")


def update_task_description(task_id, description):
    """Update a task's description."""
    headers = get_headers()
    url = f"{CLICKUP_API_BASE}/task/{task_id}"

    resp = api_call("put", url, headers, json={"description": description})
    if resp.status_code != 200:
        print(f"ERROR: Failed to update task description: {resp.status_code} — {resp.text}")
        sys.exit(1)

    task = resp.json()
    task_url = task.get("url", f"https://app.clickup.com/t/{task_id}")
    print(f"  Updated task description: {task_id}")
    print(f"  URL: {task_url}")
    return task_url


def assign_task(task_id, assignee_id):
    """Add an assignee to a task."""
    headers = get_headers()
    url = f"{CLICKUP_API_BASE}/task/{task_id}"

    resp = api_call("put", url, headers, json={"assignees": {"add": [assignee_id]}})
    if resp.status_code == 200:
        print(f"  Assigned to user: {assignee_id}")
    else:
        print(f"  WARNING: Could not assign task: {resp.status_code}")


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


def add_comment(task_id, comment_text, notify_all=False):
    """Add a comment to a task."""
    headers = get_headers()
    url = f"{CLICKUP_API_BASE}/task/{task_id}/comment"

    payload = {"comment_text": comment_text, "notify_all": notify_all}
    resp = api_call("post", url, headers, json=payload)

    if resp.status_code != 200:
        print(f"  WARNING: Failed to add comment: {resp.status_code}")
        return False

    print(f"  Added comment to task")
    return True


def format_number(n):
    if n >= 1_000_000:
        return f"{n/1_000_000:.1f}M"
    elif n >= 1_000:
        return f"{n/1_000:.1f}K"
    return str(int(n))


def build_description(analysis_path):
    """Build a rich markdown description with full research summary."""
    if not analysis_path or not os.path.exists(analysis_path):
        return "YouTube research report attached."

    with open(analysis_path) as f:
        data = json.load(f)

    lines = ["# YouTube Research Report\n"]
    lines.append(f"**Generated:** {data.get('generated_at', 'N/A')}")
    lines.append(f"**Lookback:** {data.get('lookback_days', 30)} days")
    lines.append(f"**Niches:** {', '.join(data.get('niches', {}).keys())}\n")

    for niche_name, niche_data in data.get("niches", {}).items():
        lines.append(f"---\n## {niche_name}\n")

        trending = niche_data.get("trending", {})
        benchmarking = niche_data.get("benchmarking", {})
        strategy = niche_data.get("strategy", {})
        total = trending.get("total_videos_analyzed", 0)

        lines.append(f"### Overview")
        lines.append(f"- **{total} videos** and **{benchmarking.get('total_channels', 0)} channels** analyzed")

        # Top videos
        top_videos = trending.get("top_videos_by_views", [])[:5]
        if top_videos:
            lines.append(f"\n### Top {len(top_videos)} Trending Videos")
            for i, v in enumerate(top_videos):
                views = format_number(v["view_count"])
                engagement = f"{v.get('engagement_rate', 0)*100:.2f}%"
                lines.append(f"{i+1}. **{v['title'][:70]}**")
                lines.append(f"   - Channel: {v['channel_title']} | Views: {views} | Engagement: {engagement}")

        # Top channels
        channels = benchmarking.get("channels", [])[:5]
        if channels:
            lines.append(f"\n### Top {len(channels)} Channels")
            for i, c in enumerate(channels):
                subs = format_number(c["subscriber_count"])
                avg_views = format_number(c.get("avg_views_per_video", 0))
                lines.append(f"{i+1}. **{c['title']}** — {subs} subscribers, {avg_views} avg views/video, {c.get('uploads_per_month', 0):.1f} uploads/month")

        # Trending keywords
        keywords = trending.get("top_keywords", [])
        if keywords:
            top_kw = ", ".join(f"**{k['keyword']}** ({k['count']})" for k in keywords[:8])
            lines.append(f"\n### Trending Keywords")
            lines.append(top_kw)

        # Content strategy insights
        duration = strategy.get("duration_analysis", [])
        if duration:
            best = max(duration, key=lambda x: x["avg_views"])
            lines.append(f"\n### Content Strategy Insights")
            lines.append(f"- **Best video length:** {best['bucket']} ({format_number(best['avg_views'])} avg views)")

        schedule = strategy.get("posting_schedule", {})
        best_times = schedule.get("best_posting_times", [])
        if best_times:
            top_time = best_times[0]
            lines.append(f"- **Best posting time:** {top_time['day']} at {top_time['hour']:02d}:00 UTC ({format_number(top_time['avg_views'])} avg views)")

        title_patterns = strategy.get("title_patterns", [])
        above_avg = [p for p in title_patterns if p.get("vs_average", 0) > 1.2]
        if above_avg:
            best_pattern = above_avg[0]
            lines.append(f"- **Best title pattern:** {best_pattern['pattern']} ({best_pattern['vs_average']}x above average)")

        lines.append("")

    lines.append("---")
    lines.append("📎 **Slide deck attached** — open the .pptx to see charts, tables, and full visual analysis.")
    lines.append("💡 **To edit in Canva:** Open Canva → Create a Design → Import → upload the .pptx file")
    lines.append("\n*Generated by YouTube Research Automation (Kaizanate)*")

    return "\n".join(lines)


def build_notification_comment(task_name, task_url, analysis_path, assignee_id, space_name="Kaizanate"):
    """Build an @mention notification comment summarizing the delivery."""
    summary_parts = []

    if analysis_path and os.path.exists(analysis_path):
        with open(analysis_path) as f:
            data = json.load(f)
        niches = list(data.get("niches", {}).keys())
        summary_parts.append(f"Niches covered: {', '.join(niches)}")

        for niche_name, niche_data in data.get("niches", {}).items():
            top = niche_data.get("trending", {}).get("top_videos_by_views", [])
            if top:
                summary_parts.append(f"Top {niche_name} video: \"{top[0]['title'][:50]}\" ({format_number(top[0]['view_count'])} views)")

    summary = "\n".join(f"• {p}" for p in summary_parts)

    comment = (
        f"@{assignee_id} — Your weekly YouTube Research Report is ready!\n\n"
        f"📊 Task: {task_name}\n"
        f"📍 Space: {space_name} > AI Research & Posts > YouTube Research\n"
        f"🔗 {task_url}\n\n"
        f"{summary}\n\n"
        f"The slide deck (.pptx) is attached with charts, benchmarks, and recommendations. "
        f"Review it and import to Canva if you want to customize further."
    )
    return comment


def main():
    parser = argparse.ArgumentParser(description="Deliver YouTube research to ClickUp")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--create", action="store_true", help="Create a new task")
    mode.add_argument("--update", action="store_true", help="Update an existing task")

    parser.add_argument("--task-id", help="Task ID (required for --update)")
    parser.add_argument("--list-id", help="ClickUp list ID (or uses CLICKUP_LIST_ID env)")
    parser.add_argument("--task-name", help="Task title (for --create)")
    parser.add_argument("--analysis", default=".tmp/youtube_analysis.json", help="Analysis JSON for description")
    parser.add_argument("--attachments", help="Comma-separated file paths to attach")
    parser.add_argument("--assignee", type=int, default=DEFAULT_ASSIGNEE_ID, help="ClickUp user ID to assign")
    parser.add_argument("--canva-link", help="Optional Canva edit link to include")
    args = parser.parse_args()

    if args.update and not args.task_id:
        print("ERROR: --task-id is required when using --update")
        sys.exit(1)

    list_id = args.list_id or os.getenv("CLICKUP_LIST_ID")

    print("ClickUp Delivery")

    # Build rich description from analysis
    description = build_description(args.analysis)

    if args.create:
        if not list_id:
            print("ERROR: --list-id or CLICKUP_LIST_ID env var required for --create")
            sys.exit(1)

        from datetime import datetime
        task_name = args.task_name or f"YouTube Research Report — {datetime.now().strftime('%Y-%m-%d')}"
        tags = ["youtube-research", "automated"]

        task_id, task_url = create_task(list_id, task_name, description, tags, assignee_id=args.assignee)
    else:
        task_id = args.task_id
        task_url = update_task_description(task_id, description)
        assign_task(task_id, args.assignee)

    # Attach files
    if args.attachments:
        files = [f.strip() for f in args.attachments.split(",") if f.strip()]
        for file_path in files:
            if os.path.exists(file_path):
                attach_file(task_id, file_path)
            else:
                print(f"  WARNING: File not found: {file_path}")

    # Move to review status after everything is attached
    update_task_status(task_id, list_id=list_id)

    # Add Canva link as comment if provided
    if args.canva_link:
        add_comment(task_id, f"Canva edit link: {args.canva_link}")

    # Add @mention notification comment
    notification = build_notification_comment(
        task_name if args.create else f"Task {task_id}",
        task_url, args.analysis, args.assignee
    )
    add_comment(task_id, notification, notify_all=True)

    print(f"\nDelivery complete!")
    print(f"  Task URL: {task_url}")


if __name__ == "__main__":
    main()
