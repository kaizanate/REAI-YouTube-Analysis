#!/usr/bin/env python3
"""
ClickUp Task Monitor
Detects new tasks in the YouTube Research List with "to research" status.
Returns pending tasks so the automation can process them.
"""

import argparse
import json
import os
import sys
import time
from datetime import datetime

import requests
from dotenv import load_dotenv

load_dotenv()

CLICKUP_API_BASE = "https://api.clickup.com/api/v2"
LAST_CHECK_FILE = ".tmp/clickup_last_check.txt"


def get_headers():
    api_key = os.getenv("CLICKUP_API_KEY")
    if not api_key:
        print("ERROR: CLICKUP_API_KEY not set in .env")
        sys.exit(1)
    return {"Authorization": api_key}


def get_last_check_time():
    """Get the timestamp of the last check."""
    if os.path.exists(LAST_CHECK_FILE):
        with open(LAST_CHECK_FILE) as f:
            try:
                return int(f.read().strip())
            except ValueError:
                pass
    return 0


def save_check_time(timestamp_ms):
    """Save the current check timestamp."""
    os.makedirs(os.path.dirname(LAST_CHECK_FILE) or ".", exist_ok=True)
    with open(LAST_CHECK_FILE, "w") as f:
        f.write(str(timestamp_ms))


def get_tasks_in_list(list_id, statuses=None):
    """Fetch tasks from a ClickUp list, optionally filtered by status."""
    headers = get_headers()
    url = f"{CLICKUP_API_BASE}/list/{list_id}/task"

    params = {"include_closed": "false"}
    if statuses:
        for i, status in enumerate(statuses):
            params[f"statuses[]"] = status

    for attempt in range(3):
        resp = requests.get(url, headers=headers, params=params)
        if resp.status_code == 429:
            retry_after = int(resp.headers.get("Retry-After", 2 * (2 ** attempt)))
            time.sleep(retry_after)
            continue
        break

    if resp.status_code != 200:
        print(f"ERROR: Failed to fetch tasks: {resp.status_code} — {resp.text}")
        sys.exit(1)

    return resp.json().get("tasks", [])


def update_task_status(task_id, status):
    """Update a task's status."""
    headers = get_headers()
    url = f"{CLICKUP_API_BASE}/task/{task_id}"
    resp = requests.put(url, headers=headers, json={"status": status})
    return resp.status_code == 200


def find_pending_tasks(list_id, target_statuses):
    """Find tasks that need research processing."""
    tasks = get_tasks_in_list(list_id, statuses=target_statuses)
    last_check = get_last_check_time()

    pending = []
    for task in tasks:
        task_info = {
            "task_id": task["id"],
            "title": task["name"],
            "status": task.get("status", {}).get("status", ""),
            "date_created": task.get("date_created", ""),
            "url": task.get("url", ""),
        }
        pending.append(task_info)

    return pending


def main():
    parser = argparse.ArgumentParser(description="Monitor ClickUp for new research tasks")
    parser.add_argument("--list-id", help="ClickUp list ID (or uses CLICKUP_LIST_ID env)")
    parser.add_argument("--statuses", default="to research",
                        help="Comma-separated statuses to look for (default: 'to research')")
    parser.add_argument("--output", default=".tmp/pending_tasks.json",
                        help="Output path for pending tasks JSON")
    parser.add_argument("--mark-in-progress", action="store_true",
                        help="Mark found tasks as 'in progress'")
    args = parser.parse_args()

    list_id = args.list_id or os.getenv("CLICKUP_LIST_ID")
    if not list_id:
        print("ERROR: --list-id or CLICKUP_LIST_ID env var required")
        sys.exit(1)

    target_statuses = [s.strip() for s in args.statuses.split(",")]

    print(f"ClickUp Monitor")
    print(f"  List ID: {list_id}")
    print(f"  Looking for statuses: {', '.join(target_statuses)}")

    pending = find_pending_tasks(list_id, target_statuses)

    if not pending:
        print(f"  No pending tasks found.")
        # Save empty result
        os.makedirs(os.path.dirname(args.output) or ".", exist_ok=True)
        with open(args.output, "w") as f:
            json.dump([], f)
        save_check_time(int(datetime.now().timestamp() * 1000))
        return

    print(f"  Found {len(pending)} pending task(s):")
    for task in pending:
        print(f"    • [{task['task_id']}] {task['title']}")

        if args.mark_in_progress:
            if update_task_status(task["task_id"], "in progress"):
                print(f"      → Marked as 'in progress'")
                task["status"] = "in progress"

    # Save results
    os.makedirs(os.path.dirname(args.output) or ".", exist_ok=True)
    with open(args.output, "w") as f:
        json.dump(pending, f, indent=2)

    save_check_time(int(datetime.now().timestamp() * 1000))

    print(f"\n  Output: {args.output}")


if __name__ == "__main__":
    main()
