#!/usr/bin/env python3
"""Deliver competitor analysis report to ClickUp.

Creates a task in the Competitor Research list with:
- Full research summary as task description
- PDF report attached
- Assigned to configured user
- @mention notification comment

Usage:
    python tools/deliver_competitor_report.py
    python tools/deliver_competitor_report.py --config configs/client.json
"""

import argparse
import json
import os
import sys
from datetime import datetime

import requests
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"))

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from load_config import add_config_arg, load_config

CLICKUP_API_BASE = "https://api.clickup.com/api/v2"
TMP_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".tmp")


def get_headers():
    api_key = os.getenv("CLICKUP_API_KEY")
    if not api_key:
        print("ERROR: CLICKUP_API_KEY not set in .env")
        sys.exit(1)
    return {"Authorization": api_key}


def build_description(config):
    """Build rich markdown description from aggregated data."""
    website_data = json.load(open(os.path.join(TMP_DIR, "competitors_websites.json")))
    seo_data = json.load(open(os.path.join(TMP_DIR, "competitors_seo.json")))
    reviews_data = json.load(open(os.path.join(TMP_DIR, "competitors_reviews.json")))

    client_name = config.get("client", {}).get("name", "Client")
    client_domain = config.get("client", {}).get("domain", "")
    industry = config.get("client", {}).get("industry", "")
    location = config.get("client", {}).get("location", "").split(",")[0]

    competitors = website_data["competitors"]
    service_pop = website_data["service_popularity"]
    sorted_services = sorted(service_pop.items(), key=lambda x: -x[1])

    lines = [f"# Competitor Analysis Report - {location} {industry}\n"]
    lines.append("**Generated:** " + datetime.now().strftime("%B %d, %Y"))
    lines.append("**Competitors Analyzed:** " + str(len(competitors)) + "\n")

    # Competitor overview
    lines.append("---\n## Competitor Overview\n")
    for comp in competitors:
        tag = " (BASELINE)" if comp["domain"] == client_domain else ""
        name = comp["name"][:40]
        lines.append(f"### {name}{tag}")
        lines.append(f"- **Domain:** {comp['domain']}")
        svc_list = ", ".join(comp.get("services", [])[:5])
        lines.append(f"- **Services:** {comp.get('services_count', 0)} ({svc_list})")
        pricing = "Visible" if comp.get("pricing", {}).get("pricing_found") else "Hidden"
        lines.append(f"- **Pricing:** {pricing}")
        social = ", ".join(comp.get("social_links", {}).keys()) or "None found"
        lines.append(f"- **Social:** {social}\n")

    # Services comparison table
    lines.append("---\n## Services Comparison\n")
    lines.append("| Service | Offered By |")
    lines.append("|---------|-----------|")
    for service, count in sorted_services:
        lines.append(f"| {service} | {count}/{len(competitors)} companies |")

    # SEO rankings
    lines.append("\n---\n## SEO Rankings\n")
    lines.append("| Domain | Keywords Top 10 | Brand Position | Signals |")
    lines.append("|--------|----------------|----------------|---------|")
    for comp in seo_data["competitors"]:
        bp = f"#{comp['brand_search_position']}" if comp.get("brand_search_position") else "Not ranked"
        signals = comp.get("seo_signals", "")
        lines.append(f"| {comp['domain']} | {comp.get('keywords_in_top_10', 0)}/5 | {bp} | {signals} |")

    # Reviews
    lines.append("\n---\n## Reviews\n")
    lines.append("| Company | Rating | Reviews |")
    lines.append("|---------|--------|---------|")
    for comp in reviews_data["competitors"]:
        rating = f"{comp['google_rating']}/5" if comp.get("google_rating") else "N/A"
        bname = comp.get("business_name", comp.get("domain", ""))
        lines.append(f"| {bname} | {rating} | {comp.get('review_count', 0)} |")

    # Dynamic recommendations
    lines.append("\n---\n## Key Recommendations\n")

    # SEO recommendation
    if seo_data and seo_data.get("competitors"):
        baseline_seo = next((c for c in seo_data["competitors"] if c["domain"] == client_domain), None)
        top_seo = max(seo_data["competitors"], key=lambda x: x.get("keywords_in_top_10", 0))
        if baseline_seo and baseline_seo.get("keywords_in_top_10", 0) == 0 and top_seo.get("keywords_in_top_10", 0) > 0:
            lines.append(f"1. **SEO is a major gap** - {client_name} ranks for 0 target keywords. {top_seo['domain']} ranks for {top_seo['keywords_in_top_10']}. Invest in SEO content strategy.")

    # Unique services
    baseline_comp = next((c for c in competitors if c["domain"] == client_domain), None)
    if baseline_comp:
        baseline_services = set(baseline_comp.get("services", []))
        others = [c for c in competitors if c["domain"] != client_domain]
        unique = [s for s in baseline_services if all(s not in c.get("services", []) for c in others)]
        if unique:
            lines.append(f"2. **Unique services are your moat** - {client_name} is the only one offering {', '.join(unique[:5])}.")

    # Reviews
    if reviews_data and reviews_data.get("competitors"):
        baseline_rev = next((c for c in reviews_data["competitors"] if c.get("domain") == client_domain), None)
        if baseline_rev and not baseline_rev.get("google_rating"):
            lines.append(f"3. **Set up Google Business Profile** - Competitors have strong ratings. Without a listing, {client_name} is invisible in Google Maps.")

    lines.append("\n---\nPDF report attached with full visual analysis.")
    lines.append(f"\n*Generated by Competitor Analysis Automation ({client_name})*")

    return "\n".join(lines)


def deliver(config=None):
    if not config:
        config = load_config()

    delivery = config.get("delivery", {})
    list_id = delivery.get("clickup_list_id", "")
    assignee_id = delivery.get("clickup_assignee_id", 0)
    tags = delivery.get("task_tags", ["competitor-analysis", "automated"])
    client_name = config.get("client", {}).get("name", "Client")

    if not list_id:
        print("ERROR: clickup_list_id not set in config delivery section")
        sys.exit(1)

    headers = get_headers()
    date_str = datetime.now().strftime("%Y-%m-%d")
    task_name = f"Competitor Analysis Report - {client_name} - {date_str}"

    print("Building task description...")
    description = build_description(config)

    # Create task with due date set to today
    print("Creating ClickUp task...")
    today_ms = int(datetime.now().timestamp() * 1000)
    payload = {
        "name": task_name,
        "description": description,
        "tags": tags,
        "priority": 2,
        "assignees": [assignee_id] if assignee_id else [],
        "due_date": today_ms,
        "due_date_time": False,
    }

    resp = requests.post(
        f"{CLICKUP_API_BASE}/list/{list_id}/task",
        headers=headers, json=payload
    )
    if resp.status_code not in (200, 201):
        print(f"ERROR creating task: {resp.status_code} - {resp.text}")
        sys.exit(1)

    task = resp.json()
    task_id = task["id"]
    task_url = task.get("url", f"https://app.clickup.com/t/{task_id}")
    print(f"  Created: {task_name}")
    print(f"  Task ID: {task_id}")
    print(f"  URL: {task_url}")

    # Attach PDF
    pdf_path = os.path.join(TMP_DIR, f"competitor_analysis_report_{date_str}.pdf")
    if os.path.exists(pdf_path):
        print("Attaching PDF...")
        with open(pdf_path, "rb") as f:
            attach_resp = requests.post(
                f"{CLICKUP_API_BASE}/task/{task_id}/attachment",
                headers=headers,
                files={"attachment": (os.path.basename(pdf_path), f, "application/pdf")}
            )
        if attach_resp.status_code == 200:
            size_kb = os.path.getsize(pdf_path) / 1024
            print(f"  Attached: {os.path.basename(pdf_path)} ({size_kb:.0f} KB)")
        else:
            print(f"  WARNING: Attach failed: {attach_resp.status_code}")
    else:
        print(f"  WARNING: PDF not found at {pdf_path}")

    # Move task from research to review
    print("Moving task to review...")
    status_resp = requests.put(
        f"{CLICKUP_API_BASE}/task/{task_id}",
        headers=headers,
        json={"status": "review"}
    )
    if status_resp.status_code == 200:
        print("  Status: review")
    else:
        print(f"  WARNING: Status update failed: {status_resp.status_code}")

    # Add @mention notification comment
    print("Adding notification comment...")

    # Build dynamic findings from data
    findings = []
    try:
        website_data = json.load(open(os.path.join(TMP_DIR, "competitors_websites.json")))
        comps = website_data.get("competitors", [])
        findings.append(f"- Analyzed {len(comps)} competitors")
        baseline_comp = next((c for c in comps if c["domain"] == config.get("client", {}).get("domain", "")), None)
        if baseline_comp:
            findings.append(f"- {client_name} offers {baseline_comp.get('services_count', 0)} services")
    except Exception:
        pass

    comment = (
        f"@{assignee_id} - Your Competitor Analysis Report is ready!\n\n"
        f"Task: {task_name}\n"
        f"Link: {task_url}\n\n"
        f"Key findings:\n"
        + "\n".join(findings) + "\n\n"
        f"Full PDF report is attached. Please review!"
    )
    comment_resp = requests.post(
        f"{CLICKUP_API_BASE}/task/{task_id}/comment",
        headers=headers,
        json={"comment_text": comment, "notify_all": True}
    )
    if comment_resp.status_code == 200:
        print("  Notification comment added")
    else:
        print(f"  WARNING: Comment failed: {comment_resp.status_code}")

    print(f"\nDelivery complete!")
    print(f"Task URL: {task_url}")
    return task_url


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Deliver competitor analysis report to ClickUp")
    add_config_arg(parser)
    args = parser.parse_args()
    cfg = load_config(args.config)
    deliver(config=cfg)
