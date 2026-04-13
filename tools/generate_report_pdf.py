#!/usr/bin/env python3
"""Generate a branded PDF competitor analysis report using fpdf2.

Reads aggregated data from .tmp/ and generates a branded PDF report
with client's visual identity. Uses fpdf2 (pure Python, no system deps).

Usage:
    python tools/generate_report_pdf.py
    python tools/generate_report_pdf.py --config configs/client.json
"""

import argparse
import json
import os
import sys
from datetime import datetime

from fpdf import FPDF

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from load_config import add_config_arg, load_config

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TMP_DIR = os.path.join(BASE_DIR, ".tmp")

# These module-level variables get set by init_branding() before use
LOGO_PATH = ""
BG_PRIMARY = (10, 10, 10)
BG_SECONDARY = (51, 46, 46)
BG_CARD = (26, 26, 26)
ACCENT = (85, 151, 223)
ACCENT_LIGHT = (122, 179, 240)
TEXT_PRIMARY = (240, 240, 240)
TEXT_SECONDARY = (160, 160, 160)
TEXT_MUTED = (102, 102, 102)
SUCCESS = (76, 175, 80)
DANGER = (244, 67, 54)
BORDER = (42, 42, 42)

CANONICAL_SERVICES = []
CLIENT_NAME = ""
CLIENT_DOMAIN = ""
REPORT_TITLE = "Competitive Landscape Analysis"
REPORT_SUBTITLE = ""
FOOTER_TEXT = ""


def init_branding(config):
    """Set module-level branding variables from config."""
    global LOGO_PATH, BG_PRIMARY, BG_SECONDARY, BG_CARD, ACCENT, ACCENT_LIGHT
    global TEXT_PRIMARY, TEXT_SECONDARY, TEXT_MUTED, SUCCESS, DANGER, BORDER
    global CANONICAL_SERVICES, CLIENT_NAME, CLIENT_DOMAIN
    global REPORT_TITLE, REPORT_SUBTITLE, FOOTER_TEXT

    CLIENT_NAME = config.get("client", {}).get("name", "")
    CLIENT_DOMAIN = config.get("client", {}).get("domain", "")
    CANONICAL_SERVICES = list(config.get("services", {}).keys())

    branding = config.get("branding", {})
    LOGO_PATH = branding.get("logo_path", "")
    REPORT_TITLE = branding.get("report_title", "Competitive Landscape Analysis")
    REPORT_SUBTITLE = branding.get("report_subtitle", "")
    FOOTER_TEXT = branding.get("footer_text", f"Prepared by {CLIENT_NAME}")

    colors = branding.get("colors", {})
    BG_PRIMARY = tuple(colors.get("bg_primary", [10, 10, 10]))
    BG_SECONDARY = tuple(colors.get("bg_secondary", [51, 46, 46]))
    BG_CARD = tuple(colors.get("bg_card", [26, 26, 26]))
    ACCENT = tuple(colors.get("accent", [85, 151, 223]))
    ACCENT_LIGHT = tuple(colors.get("accent_light", [122, 179, 240]))
    TEXT_PRIMARY = tuple(colors.get("text_primary", [240, 240, 240]))
    TEXT_SECONDARY = tuple(colors.get("text_secondary", [160, 160, 160]))
    TEXT_MUTED = tuple(colors.get("text_muted", [102, 102, 102]))
    SUCCESS = tuple(colors.get("success", [76, 175, 80]))
    DANGER = tuple(colors.get("danger", [244, 67, 54]))
    BORDER = tuple(colors.get("border", [42, 42, 42]))


def load_json(filename):
    filepath = os.path.join(TMP_DIR, filename)
    if not os.path.exists(filepath):
        return None
    with open(filepath) as f:
        return json.load(f)


def sanitize(text):
    """Replace Unicode chars with ASCII equivalents for Helvetica compatibility."""
    replacements = {
        '\u2014': '-', '\u2013': '-', '\u2018': "'", '\u2019': "'",
        '\u201c': '"', '\u201d': '"', '\u2026': '...', '\u2022': '*',
        '\u2192': '->', '\u2190': '<-', '\u2713': 'Y', '\u2717': 'X',
        '\u2605': '*', '\u2606': '*', '\u00a0': ' ',
    }
    for old, new in replacements.items():
        text = text.replace(old, new)
    # Strip any remaining non-latin-1 chars
    return text.encode('latin-1', errors='replace').decode('latin-1')


class BrandedPDF(FPDF):
    def __init__(self):
        super().__init__()
        self.set_auto_page_break(auto=True, margin=20)

    def cell(self, *args, **kwargs):
        if args and len(args) >= 4 and isinstance(args[3], str):
            args = list(args)
            args[3] = sanitize(args[3])
        if 'text' in kwargs:
            kwargs['text'] = sanitize(kwargs['text'])
        # Also handle positional text (5th arg in old API)
        if args and len(args) >= 5 and isinstance(args[4], str):
            args = list(args)
            args[4] = sanitize(args[4])
        return super().cell(*args, **kwargs)

    def multi_cell(self, w, h, text="", *args, **kwargs):
        return super().multi_cell(w, h, sanitize(text), *args, **kwargs)

    def dark_bg(self):
        self.set_fill_color(*BG_PRIMARY)
        self.rect(0, 0, 210, 297, "F")

    def header(self):
        if self.page_no() > 1:
            self.dark_bg()
            self.set_draw_color(*ACCENT)
            self.set_line_width(0.5)
            self.line(15, 12, 195, 12)
            self.set_font("Helvetica", "I", 7)
            self.set_text_color(*TEXT_MUTED)
            self.set_xy(15, 6)
            self.cell(0, 5, f"{CLIENT_NAME} {REPORT_TITLE}", 0, 0, "L")
            self.set_xy(15, 6)
            self.cell(0, 5, "Confidential", 0, 0, "R")
        else:
            self.dark_bg()

    def footer(self):
        if self.page_no() > 1:
            self.set_y(-15)
            self.set_font("Helvetica", "", 8)
            self.set_text_color(*TEXT_MUTED)
            self.cell(0, 10, f"Page {self.page_no()}", 0, 0, "C")

    def section_title(self, number, title):
        self.set_font("Helvetica", "", 9)
        self.set_text_color(*ACCENT)
        self.cell(0, 6, f"SECTION {number:02d}", 0, 1)
        self.set_font("Helvetica", "B", 18)
        self.set_text_color(*TEXT_PRIMARY)
        self.cell(0, 10, title, 0, 1)
        self.set_draw_color(*ACCENT)
        self.set_line_width(0.8)
        self.line(self.l_margin, self.get_y(), 195, self.get_y())
        self.ln(8)

    def card_start(self, title=""):
        self.set_fill_color(*BG_CARD)
        y = self.get_y()
        self.rect(self.l_margin, y, 180, 6, "F")
        if title:
            self.set_font("Helvetica", "B", 10)
            self.set_text_color(*ACCENT)
            self.set_xy(self.l_margin + 3, y + 1)
            self.cell(0, 4, title, 0, 1)
        self.ln(4)

    def body_text(self, text, size=9):
        self.set_font("Helvetica", "", size)
        self.set_text_color(*TEXT_PRIMARY)
        self.multi_cell(180, 5, text)
        self.ln(3)

    def muted_text(self, text, size=8):
        self.set_font("Helvetica", "", size)
        self.set_text_color(*TEXT_SECONDARY)
        self.multi_cell(180, 4, text)
        self.ln(2)

    def callout(self, title, text):
        y = self.get_y()
        self.set_fill_color(15, 25, 40)
        self.rect(self.l_margin, y, 180, max(16, len(text) // 3), "F")
        self.set_draw_color(*ACCENT)
        self.set_line_width(1)
        self.line(self.l_margin, y, self.l_margin, y + max(16, len(text) // 3))
        self.set_xy(self.l_margin + 4, y + 2)
        self.set_font("Helvetica", "B", 9)
        self.set_text_color(*ACCENT)
        self.cell(0, 4, title, 0, 1)
        self.set_xy(self.l_margin + 4, self.get_y())
        self.set_font("Helvetica", "", 8)
        self.set_text_color(*TEXT_SECONDARY)
        self.multi_cell(172, 4, text)
        self.ln(6)

    def table_header(self, cols, widths):
        self.set_fill_color(*BG_SECONDARY)
        self.set_font("Helvetica", "B", 7)
        self.set_text_color(*ACCENT_LIGHT)
        for i, col in enumerate(cols):
            self.cell(widths[i], 7, col.upper(), 0, 0, "L", True)
        self.ln()

    def table_row(self, cells, widths, highlight=False):
        if highlight:
            self.set_fill_color(20, 30, 50)
        else:
            self.set_fill_color(*BG_PRIMARY)
        self.set_font("Helvetica", "", 8)
        self.set_text_color(*TEXT_PRIMARY)
        for i, cell in enumerate(cells):
            self.cell(widths[i], 6, str(cell)[:30], 0, 0, "L", True)
        self.ln()
        self.set_draw_color(*BORDER)
        self.line(self.l_margin, self.get_y(), self.l_margin + sum(widths), self.get_y())

    def rec_item(self, rec_type, text):
        colors = {"opportunity": SUCCESS, "threat": DANGER, "insight": ACCENT}
        labels = {"opportunity": "OPPORTUNITY", "threat": "THREAT", "insight": "INSIGHT"}
        color = colors.get(rec_type, ACCENT)

        y = self.get_y()
        self.set_draw_color(*color)
        self.set_line_width(1.2)
        self.line(self.l_margin, y, self.l_margin, y + 12)

        self.set_xy(self.l_margin + 4, y)
        self.set_font("Helvetica", "B", 7)
        self.set_text_color(*color)
        self.cell(0, 4, labels.get(rec_type, rec_type.upper()), 0, 1)

        self.set_x(self.l_margin + 4)
        self.set_font("Helvetica", "", 8)
        self.set_text_color(*TEXT_PRIMARY)
        self.multi_cell(172, 4, text)
        self.ln(4)


def generate_executive_summary(website_data, seo_data, reviews_data):
    summary = []
    competitors = website_data.get("competitors", [])
    service_pop = website_data.get("service_popularity", {})
    baseline = next((c for c in competitors if c["domain"] == CLIENT_DOMAIN), None)
    others = [c for c in competitors if c["domain"] != CLIENT_DOMAIN]

    if others:
        avg_services = sum(c.get("services_count", 0) for c in others) / len(others)
        if baseline:
            k_services = baseline.get("services_count", 0)
            if k_services > avg_services:
                summary.append(f"{CLIENT_NAME} offers {k_services} services, above the competitor average of {avg_services:.1f}. This breadth is a significant competitive advantage.")
            else:
                summary.append(f"{CLIENT_NAME} offers {k_services} services vs. the competitor average of {avg_services:.1f}.")

    if service_pop:
        sorted_s = sorted(service_pop.items(), key=lambda x: -x[1])
        summary.append(f"Most common service: {sorted_s[0][0]} ({sorted_s[0][1]}/{len(competitors)} companies). Least common: {sorted_s[-1][0]} ({sorted_s[-1][1]}).")

    with_pricing = sum(1 for c in others if c.get("pricing", {}).get("pricing_found", False))
    if others:
        summary.append(f"{with_pricing} of {len(others)} competitors show pricing publicly. {'Transparent pricing is the norm.' if with_pricing > len(others)/2 else 'Most keep pricing hidden.'}")

    if seo_data and seo_data.get("competitors"):
        top_seo = max(seo_data["competitors"], key=lambda x: x.get("keywords_in_top_10", 0))
        baseline_seo = next((c for c in seo_data["competitors"] if c["domain"] == CLIENT_DOMAIN), None)
        baseline_kw = baseline_seo.get("keywords_in_top_10", 0) if baseline_seo else 0
        num_kw = len(seo_data.get("keyword_rankings_table", {}) or top_seo.get("keyword_rankings", {}))
        if num_kw == 0:
            num_kw = 5
        if top_seo.get("keywords_in_top_10", 0) > 0:
            summary.append(f"SEO leader: {top_seo['domain']} ranks for {top_seo['keywords_in_top_10']}/{num_kw} target keywords. {CLIENT_NAME} currently ranks for {baseline_kw}/{num_kw}.")

    return summary


def generate_recommendations(website_data, seo_data, reviews_data):
    recs = []
    competitors = website_data.get("competitors", [])
    service_pop = website_data.get("service_popularity", {})
    baseline = next((c for c in competitors if c["domain"] == CLIENT_DOMAIN), None)
    others = [c for c in competitors if c["domain"] != CLIENT_DOMAIN]
    baseline_services = set(baseline.get("services", [])) if baseline else set()

    for service in CANONICAL_SERVICES:
        count = service_pop.get(service, 0)
        total = len(competitors)
        if service in baseline_services and count <= total * 0.3 and count > 0:
            recs.append({"type": "opportunity", "text": f"Only {count} of {total} competitors offer {service}. Feature this more prominently as a differentiator."})

    for service in CANONICAL_SERVICES:
        count = service_pop.get(service, 0)
        total = len(competitors)
        if service not in baseline_services and count > total * 0.5:
            recs.append({"type": "threat", "text": f"{count} of {total} competitors offer {service}, but {CLIENT_NAME} does not."})

    competitors_with_tiktok = sum(1 for c in others if "tiktok" in c.get("social_links", {}))
    if others and competitors_with_tiktok < len(others) * 0.3:
        recs.append({"type": "opportunity", "text": f"Only {competitors_with_tiktok} of {len(others)} competitors are on TikTok. This platform is underutilized in this market."})

    if seo_data:
        b_seo = next((c for c in seo_data.get("competitors", []) if c["domain"] == CLIENT_DOMAIN), None)
        if b_seo and b_seo.get("keywords_in_top_10", 0) == 0:
            top_seo = max(seo_data["competitors"], key=lambda x: x.get("keywords_in_top_10", 0))
            num_kw = len(b_seo.get("keyword_rankings", {})) or 5
            recs.append({"type": "threat", "text": f"{CLIENT_NAME} doesn't rank for any target keywords. {top_seo['domain']} ranks for {top_seo.get('keywords_in_top_10', 0)}/{num_kw}. SEO content strategy is a priority."})

    # Check if client has a Google Business Profile
    if reviews_data:
        b_reviews = next((c for c in reviews_data.get("competitors", []) if c.get("domain") == CLIENT_DOMAIN), None)
        rated_others = [c for c in reviews_data.get("competitors", []) if c.get("google_rating") and c.get("domain") != CLIENT_DOMAIN]
        if b_reviews and not b_reviews.get("google_rating") and rated_others:
            avg_rating = sum(c["google_rating"] for c in rated_others) / len(rated_others)
            recs.append({"type": "insight", "text": f"Set up a Google Business Profile - competitors average {avg_rating:.1f}/5 rating. Without one, {CLIENT_NAME} is invisible in Google Maps searches."})

    return recs


def generate_report(config=None):
    if config:
        init_branding(config)
    print("Generating competitor analysis report...")

    website_data = load_json("competitors_websites.json")
    if not website_data:
        print("ERROR: No website data found.")
        sys.exit(1)

    seo_data = load_json("competitors_seo.json")
    social_data = load_json("competitors_social.json")
    reviews_data = load_json("competitors_reviews.json")

    competitors = website_data.get("competitors", [])
    services_grid = website_data.get("services_grid", {})
    service_pop = website_data.get("service_popularity", {})
    sorted_services = sorted(service_pop.items(), key=lambda x: -x[1])
    report_date = datetime.now().strftime("%B %d, %Y")

    pdf = BrandedPDF()
    pdf.set_left_margin(15)
    pdf.set_right_margin(15)

    # === COVER PAGE ===
    pdf.add_page()
    if os.path.exists(LOGO_PATH):
        pdf.image(LOGO_PATH, x=55, y=60, w=100)
    pdf.set_y(110)
    pdf.set_draw_color(*ACCENT)
    pdf.set_line_width(1)
    pdf.line(85, 115, 125, 115)
    pdf.ln(15)
    pdf.set_font("Helvetica", "B", 26)
    pdf.set_text_color(*TEXT_PRIMARY)
    pdf.cell(0, 12, "Competitive Landscape", 0, 1, "C")
    pdf.cell(0, 12, "Analysis", 0, 1, "C")
    pdf.ln(5)
    pdf.set_font("Helvetica", "", 13)
    pdf.set_text_color(*ACCENT)
    pdf.cell(0, 8, REPORT_SUBTITLE, 0, 1, "C")
    pdf.ln(15)
    pdf.set_font("Helvetica", "", 11)
    pdf.set_text_color(*TEXT_SECONDARY)
    pdf.cell(0, 6, report_date, 0, 1, "C")
    pdf.set_y(260)
    pdf.set_font("Helvetica", "", 8)
    pdf.set_text_color(*TEXT_MUTED)
    pdf.cell(0, 4, FOOTER_TEXT, 0, 1, "C")

    # === EXECUTIVE SUMMARY ===
    pdf.add_page()
    pdf.section_title(1, "Executive Summary")
    industry_text = config.get("client", {}).get("industry", "the target market")
    location_text = config.get("client", {}).get("location", "").split(",")[0]
    pdf.callout("Overview", f"This report analyzes {len(competitors)} competitors in the {location_text} {industry_text.lower()} space. Data collected on {report_date} covering website offerings, SEO, social media, and reviews.")

    for point in generate_executive_summary(website_data, seo_data, reviews_data):
        pdf.body_text(f"  {point}")

    pdf.ln(4)
    pdf.card_start("Quick Stats")
    stats_cols = ["Metric", "Value"]
    stats_widths = [100, 80]
    pdf.table_header(stats_cols, stats_widths)
    pdf.table_row(["Competitors Analyzed", str(len(competitors))], stats_widths)
    pdf.table_row(["Most Common Service", sorted_services[0][0] if sorted_services else "N/A"], stats_widths)
    pdf.table_row(["Least Common Service", sorted_services[-1][0] if sorted_services else "N/A"], stats_widths)
    pricing_count = sum(1 for c in competitors if c.get("pricing", {}).get("pricing_found", False))
    pdf.table_row(["Competitors with Visible Pricing", str(pricing_count)], stats_widths)

    # === COMPETITOR OVERVIEW ===
    pdf.add_page()
    pdf.section_title(2, "Competitor Overview")
    cols = ["Company", "Domain", "Services", "Pricing", "Social"]
    widths = [50, 40, 20, 20, 50]
    pdf.table_header(cols, widths)
    for comp in competitors:
        social_str = ", ".join(comp.get("social_links", {}).keys())[:20] or "None"
        pricing_str = "Visible" if comp.get("pricing", {}).get("pricing_found") else "Hidden"
        is_baseline = comp["domain"] == CLIENT_DOMAIN
        pdf.table_row(
            [comp["name"][:25], comp["domain"][:20], str(comp.get("services_count", 0)), pricing_str, social_str],
            widths, highlight=is_baseline
        )

    # === SERVICES COMPARISON ===
    pdf.add_page()
    pdf.section_title(3, "Services Comparison")
    # Build dynamic column widths
    comp_names = [c["name"][:10] for c in competitors]
    svc_widths = [55] + [int(125 / len(competitors))] * len(competitors)
    pdf.table_header(["Service"] + comp_names, svc_widths)

    for service in CANONICAL_SERVICES:
        row = [service]
        for comp in competitors:
            has_it = services_grid.get(comp["domain"], {}).get(service, False)
            row.append("Yes" if has_it else "-")
        pdf.table_row(row, svc_widths)

    # Service gap analysis
    baseline = next((c for c in competitors if c["domain"] == CLIENT_DOMAIN), None)
    if baseline:
        b_services = set(baseline.get("services", []))
        others = [c for c in competitors if c["domain"] != CLIENT_DOMAIN]
        unique = [s for s in CANONICAL_SERVICES if s in b_services and all(not services_grid.get(c["domain"], {}).get(s, False) for c in others)]
        if unique:
            pdf.ln(4)
            pdf.callout("Service Gap Analysis", f"{CLIENT_NAME} is the only company offering: {', '.join(unique)}. These are strong competitive moats.")

    # === SEO COMPARISON ===
    if seo_data and seo_data.get("competitors"):
        pdf.add_page()
        pdf.section_title(4, "SEO Comparison")
        seo_cols = ["Domain", "Indexed Pages", "Brand Pos.", "Keywords Top 10", "Signals"]
        seo_widths = [35, 25, 20, 25, 75]
        pdf.table_header(seo_cols, seo_widths)
        for comp in seo_data["competitors"]:
            brand_pos = str(comp.get("brand_search_position", "-")) if comp.get("brand_search_position") else "Not top 10"
            pdf.table_row(
                [comp["domain"][:18], str(comp.get("indexed_pages", 0)), brand_pos, f"{comp.get('keywords_in_top_10', 0)}/5", comp.get("seo_signals", "")[:35]],
                seo_widths, highlight=comp["domain"] == CLIENT_DOMAIN
            )

        # Keyword rankings table
        keyword_table = seo_data.get("keyword_rankings_table", {})
        if keyword_table:
            pdf.ln(6)
            pdf.card_start("Keyword Rankings (position in Google top 10)")
            domains = [c["domain"] for c in seo_data["competitors"]]
            kw_widths = [55] + [int(125 / len(domains))] * len(domains)
            pdf.table_header(["Keyword"] + [d[:10] for d in domains], kw_widths)
            for kw, rankings in keyword_table.items():
                row = [kw[:25]]
                for d in domains:
                    pos = rankings.get(d)
                    row.append(f"#{pos}" if pos else "-")
                pdf.table_row(row, kw_widths)

        pdf.ln(4)
        pdf.callout("Note", "SEO metrics are directional estimates from free sources. For precise data, consider premium tools like Ahrefs or SEMrush.")

    # === REVIEWS ===
    if reviews_data and reviews_data.get("competitors"):
        pdf.add_page()
        section_num = 5 if seo_data else 4
        pdf.section_title(section_num, "Reviews & Reputation")
        rev_cols = ["Company", "Google Rating", "Reviews", "Sentiment"]
        rev_widths = [60, 40, 35, 45]
        pdf.table_header(rev_cols, rev_widths)
        for comp in reviews_data["competitors"]:
            rating = f"{comp['google_rating']}/5" if comp.get("google_rating") else "N/A"
            sentiment = comp.get("sentiment", "N/A") or "N/A"
            pdf.table_row(
                [comp.get("business_name", comp.get("domain", ""))[:28], rating, str(comp.get("review_count", 0)), sentiment.capitalize()],
                rev_widths, highlight=comp.get("domain") == CLIENT_DOMAIN
            )

        pdf.ln(4)
        baseline_rev = next((c for c in reviews_data["competitors"] if c.get("domain") == CLIENT_DOMAIN), None)
        if baseline_rev and not baseline_rev.get("google_rating"):
            pdf.muted_text(f"Note: {CLIENT_NAME}'s review data may be inaccurate as no Google Business Profile was found. Setting up a profile is recommended.")

    # === RECOMMENDATIONS ===
    pdf.add_page()
    pdf.section_title(0, "Opportunities & Recommendations")
    for rec in generate_recommendations(website_data, seo_data, reviews_data):
        pdf.rec_item(rec["type"], rec["text"])

    # === METHODOLOGY ===
    pdf.add_page()
    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(*ACCENT)
    pdf.cell(0, 6, "APPENDIX", 0, 1)
    pdf.set_font("Helvetica", "B", 18)
    pdf.set_text_color(*TEXT_PRIMARY)
    pdf.cell(0, 10, "Methodology & Data Sources", 0, 1)
    pdf.set_draw_color(*ACCENT)
    pdf.line(15, pdf.get_y(), 195, pdf.get_y())
    pdf.ln(8)

    pdf.card_start("Data Collection")
    pdf.muted_text(f"Report generated on {report_date}")
    sources = [f"Website analysis: {len(competitors)} competitor websites scraped"]
    if seo_data:
        sources.append("SEO data: Google index analysis via Serper.dev")
    if reviews_data:
        sources.append("Reviews: Google Maps data via Serper.dev")
    for s in sources:
        pdf.body_text(f"  -> {s}", 8)

    pdf.ln(4)
    pdf.card_start("Caveats")
    caveats = [
        "SEO metrics are estimates and should be treated as directional.",
        "Pricing data only included when publicly visible on websites.",
        "Service detection is keyword-based and may not capture all offerings.",
        "Social media data requires EnsembleData API for follower counts.",
    ]
    for c in caveats:
        pdf.muted_text(f"  * {c}")

    pdf.ln(8)
    pdf.set_font("Helvetica", "", 8)
    pdf.set_text_color(*TEXT_MUTED)
    pdf.cell(0, 4, f"{FOOTER_TEXT}  |  {report_date}", 0, 1, "C")

    # Save
    os.makedirs(TMP_DIR, exist_ok=True)
    date_str = datetime.now().strftime("%Y-%m-%d")
    pdf_path = os.path.join(TMP_DIR, f"competitor_analysis_report_{date_str}.pdf")
    pdf.output(pdf_path)

    file_size = os.path.getsize(pdf_path)
    print(f"\n  PDF generated: {pdf_path}")
    print(f"  File size: {file_size / 1024:.0f} KB")
    return pdf_path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generate competitor analysis PDF report")
    add_config_arg(parser)
    args = parser.parse_args()
    cfg = load_config(args.config)
    generate_report(config=cfg)
