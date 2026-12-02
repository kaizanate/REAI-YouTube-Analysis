#!/usr/bin/env python3
"""Check ClickUp for whether the weekly AI News report was already delivered.

ClickUp is the shared source of truth so every device (Mac, Claude Desktop,
claude.ai / iOS cloud sessions) agrees on whether this week's report exists.

Looks in the Research list for a task named "AI News Research - YYYY-MM-DD"
created at or after --since (epoch seconds, i.e. the latest Monday 10:00 slot).

Exit codes:
    0  delivered already (prints the task URL)
    1  not delivered yet
    2  could not check (missing key, network/firewall error) — caller should NOT run

Usage:
    python3 tools/check_news_delivered.py --since 1764522000
"""

import argparse
import os
import sys

import requests
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"))

DEFAULT_LIST_ID = "901712303877"
TASK_PREFIX = "AI News Research - "


def main():
    parser = argparse.ArgumentParser(description="Check if this week's AI News report is in ClickUp")
    parser.add_argument("--since", type=int, required=True, help="Epoch seconds of the current weekly slot")
    parser.add_argument("--list-id", default=DEFAULT_LIST_ID)
    args = parser.parse_args()

    api_key = os.getenv("CLICKUP_API_KEY")
    if not api_key:
        print("ERROR: CLICKUP_API_KEY not set")
        sys.exit(2)

    try:
        resp = requests.get(
            f"https://api.clickup.com/api/v2/list/{args.list_id}/task",
            headers={"Authorization": api_key},
            params={
                "include_closed": "true",
                "date_created_gt": str(args.since * 1000 - 1),
                "order_by": "created",
            },
            timeout=20,
        )
        resp.raise_for_status()
    except requests.RequestException as e:
        print(f"ERROR: could not reach ClickUp: {e}")
        sys.exit(2)

    for task in resp.json().get("tasks", []):
        if task.get("name", "").startswith(TASK_PREFIX):
            print(f"Delivered: {task['name']} {task.get('url', '')}")
            sys.exit(0)

    print("Not delivered yet")
    sys.exit(1)


if __name__ == "__main__":
    main()
