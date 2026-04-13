#!/usr/bin/env python3
"""Scrape a single competitor's website for services, pricing, positioning, and social links.

Usage:
    python tools/scrape_competitor_website.py https://example.com
    python tools/scrape_competitor_website.py https://example.com --name "Company Name"
    python tools/scrape_competitor_website.py https://example.com --config configs/client.json

No API key required.
"""

import argparse
import json
import os
import re
import sys
import time
from datetime import datetime, timezone
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from load_config import add_config_arg, load_config

TMP_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".tmp")

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}

# Default service keywords (overridden by --config)
DEFAULT_SERVICE_KEYWORDS = {
    "HDR Photography": ["hdr", "photography", "photo", "listing photo", "real estate photo"],
    "Video Tours": ["video tour", "video", "cinematic", "walkthrough video", "property video"],
    "Drone / Aerial": ["drone", "aerial", "uav", "dji"],
    "3D Virtual Tours": ["matterport", "3d tour", "virtual tour", "3d scan", "360"],
    "Floor Plans": ["floor plan", "floorplan", "2d floor", "layout"],
    "Virtual Staging": ["virtual staging", "staging", "digital staging"],
    "Social Media Marketing": ["social media", "instagram", "tiktok", "facebook marketing", "social marketing"],
    "Paid Advertising": ["paid ads", "ppc", "google ads", "facebook ads", "advertising", "paid media"],
    "Listing Websites": ["single property website", "listing website", "property website", "landing page"],
    "Email Marketing": ["email marketing", "email campaign", "newsletter"],
    "AI / Automation": ["ai", "artificial intelligence", "automation", "chatbot", "machine learning"],
    "SEO": ["seo", "search engine", "organic search"],
    "Graphic Design": ["graphic design", "branding", "logo", "design"],
    "Copywriting": ["copywriting", "copy writing", "listing description", "property description"],
}

# Module-level reference that gets set at runtime
SERVICE_KEYWORDS = DEFAULT_SERVICE_KEYWORDS

SOCIAL_PLATFORMS = {
    "instagram": ["instagram.com", "instagr.am"],
    "facebook": ["facebook.com", "fb.com"],
    "tiktok": ["tiktok.com"],
    "youtube": ["youtube.com", "youtu.be"],
    "linkedin": ["linkedin.com"],
    "twitter": ["twitter.com", "x.com"],
}


def fetch_page(url, timeout=15):
    try:
        resp = requests.get(url, headers=HEADERS, timeout=timeout, allow_redirects=True)
        resp.raise_for_status()
        return BeautifulSoup(resp.text, "lxml")
    except Exception as e:
        print(f"  WARNING: Failed to fetch {url}: {e}")
        return None


def extract_text(soup):
    for tag in soup(["script", "style", "noscript", "meta", "link"]):
        tag.decompose()
    return soup.get_text(separator=" ", strip=True).lower()


def find_services(text):
    found = []
    for service, keywords in SERVICE_KEYWORDS.items():
        for kw in keywords:
            if kw in text:
                found.append(service)
                break
    return sorted(set(found))


def find_social_links(soup):
    links = {}
    for a_tag in soup.find_all("a", href=True):
        href = a_tag["href"].lower()
        for platform, domains in SOCIAL_PLATFORMS.items():
            if platform not in links:
                for domain in domains:
                    if domain in href:
                        links[platform] = a_tag["href"]
                        break
    return links


def find_pricing(soup, text):
    pricing_found = False
    pricing_details = []
    price_pattern = r'\$[\d,]+(?:\.\d{2})?'
    prices = re.findall(price_pattern, soup.get_text())
    if prices:
        pricing_found = True
        pricing_details = list(set(prices))[:10]

    pricing_links = []
    for a_tag in soup.find_all("a", href=True):
        link_text = a_tag.get_text(strip=True).lower()
        if any(word in link_text for word in ["pricing", "rates", "packages", "price"]):
            pricing_links.append(a_tag["href"])

    return {
        "pricing_found": pricing_found,
        "prices_mentioned": pricing_details,
        "pricing_page_links": pricing_links[:5],
    }


def find_contact_info(soup, text):
    contact = {}
    phone_pattern = r'[\(]?\d{3}[\)]?[-.\s]?\d{3}[-.\s]?\d{4}'
    phones = re.findall(phone_pattern, soup.get_text())
    if phones:
        contact["phone"] = list(set(phones))[:3]

    email_pattern = r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}'
    emails = re.findall(email_pattern, soup.get_text())
    emails = [e for e in emails if not any(x in e.lower() for x in ["example.com", "sentry", "webpack"])]
    if emails:
        contact["email"] = list(set(emails))[:3]

    return contact


def find_testimonials(soup):
    testimonials = []
    for quote in soup.find_all("blockquote"):
        text = quote.get_text(strip=True)
        if len(text) > 20:
            testimonials.append({"text": text[:300], "source": "blockquote"})

    for cls_pattern in ["testimonial", "review", "quote", "client-say"]:
        for el in soup.find_all(class_=lambda c: c and cls_pattern in str(c).lower()):
            text = el.get_text(strip=True)
            if len(text) > 20 and text not in [t["text"] for t in testimonials]:
                testimonials.append({"text": text[:300], "source": f"class:{cls_pattern}"})

    return testimonials[:5]


def extract_positioning(text):
    positioning_terms = [
        "premium", "luxury", "professional", "affordable", "innovative",
        "cutting-edge", "award-winning", "trusted", "experienced", "expert",
        "boutique", "full-service", "end-to-end", "one-stop", "custom",
        "personalized", "fast turnaround", "same-day", "next-day",
        "high-end", "quality", "reliable", "creative", "modern",
    ]
    return [term for term in positioning_terms if term in text]


def scrape_subpages(base_url, soup):
    target_pages = []
    important_keywords = ["service", "about", "pricing", "price", "package", "portfolio", "team", "contact"]
    for a_tag in soup.find_all("a", href=True):
        href = a_tag["href"]
        link_text = a_tag.get_text(strip=True).lower()
        href_lower = href.lower()
        if any(kw in link_text or kw in href_lower for kw in important_keywords):
            full_url = urljoin(base_url, href)
            if urlparse(full_url).netloc == urlparse(base_url).netloc:
                if full_url not in target_pages and full_url != base_url:
                    target_pages.append(full_url)
    return target_pages[:5]


def scrape_competitor(url, name=""):
    domain = urlparse(url).netloc.lower()
    if domain.startswith("www."):
        domain = domain[4:]

    print(f"Scraping {name or domain} ({url})...")
    errors = []

    soup = fetch_page(url)
    if not soup:
        errors.append(f"Failed to fetch main page: {url}")
        output = {
            "_meta": {
                "tool": "scrape_competitor_website",
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "status": "error",
                "errors": errors,
            },
            "domain": domain, "name": name, "url": url,
        }
        os.makedirs(TMP_DIR, exist_ok=True)
        output_path = os.path.join(TMP_DIR, f"website_{domain.replace('.', '_')}.json")
        with open(output_path, "w") as f:
            json.dump(output, f, indent=2)
        print(f"  ERROR: Could not fetch site. Saved error record to {output_path}")
        return output

    text = extract_text(soup)
    all_services = find_services(text)
    all_social = find_social_links(soup)
    all_testimonials = find_testimonials(soup)
    pricing_info = find_pricing(soup, text)
    contact_info = find_contact_info(soup, text)
    positioning = extract_positioning(text)

    title = soup.title.string.strip() if soup.title and soup.title.string else ""
    meta_desc = ""
    meta_tag = soup.find("meta", attrs={"name": "description"})
    if meta_tag and meta_tag.get("content"):
        meta_desc = meta_tag["content"].strip()

    # Scrape subpages
    subpages = scrape_subpages(url, soup)
    print(f"  Found {len(subpages)} subpages to check...")
    for i, sub_url in enumerate(subpages):
        time.sleep(1)
        print(f"  [{i+1}/{len(subpages)}] {sub_url}")
        sub_soup = fetch_page(sub_url)
        if sub_soup:
            sub_text = extract_text(sub_soup)
            all_services.extend(find_services(sub_text))
            all_social.update(find_social_links(sub_soup))
            all_testimonials.extend(find_testimonials(sub_soup))
            sub_pricing = find_pricing(sub_soup, sub_text)
            if sub_pricing["pricing_found"]:
                pricing_info["pricing_found"] = True
                pricing_info["prices_mentioned"].extend(sub_pricing["prices_mentioned"])
            sub_contact = find_contact_info(sub_soup, sub_text)
            for key, val in sub_contact.items():
                if key not in contact_info:
                    contact_info[key] = val
            positioning.extend(extract_positioning(sub_text))

    all_services = sorted(set(all_services))
    positioning = sorted(set(positioning))
    pricing_info["prices_mentioned"] = list(set(pricing_info["prices_mentioned"]))[:10]

    seen_texts = set()
    unique_testimonials = []
    for t in all_testimonials:
        if t["text"] not in seen_texts:
            seen_texts.add(t["text"])
            unique_testimonials.append(t)

    output = {
        "_meta": {
            "tool": "scrape_competitor_website",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "status": "success" if not errors else "partial",
            "errors": errors,
            "pages_scraped": 1 + len(subpages),
        },
        "domain": domain,
        "name": name or title,
        "url": url,
        "title": title,
        "meta_description": meta_desc,
        "services": all_services,
        "pricing": pricing_info,
        "positioning_keywords": positioning,
        "social_links": all_social,
        "contact_info": contact_info,
        "testimonials": unique_testimonials[:5],
    }

    os.makedirs(TMP_DIR, exist_ok=True)
    output_path = os.path.join(TMP_DIR, f"website_{domain.replace('.', '_')}.json")
    with open(output_path, "w") as f:
        json.dump(output, f, indent=2)

    print(f"\n  Services found: {', '.join(all_services) if all_services else 'None identified'}")
    print(f"  Social links: {', '.join(all_social.keys()) if all_social else 'None found'}")
    print(f"  Pricing visible: {'Yes' if pricing_info['pricing_found'] else 'No'}")
    print(f"  Saved to {output_path}")

    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Scrape a competitor website")
    add_config_arg(parser)
    parser.add_argument("url", help="Competitor website URL")
    parser.add_argument("--name", default="", help="Company name (optional)")
    args = parser.parse_args()
    config = load_config(args.config)
    # Override service keywords from config if present
    if config.get("services"):
        SERVICE_KEYWORDS = config["services"]
    if not args.url.startswith("http"):
        args.url = f"https://{args.url}"
    scrape_competitor(args.url, args.name)
