#!/usr/bin/env python3
"""Generate a branded PDF news research report using fpdf2.

Reads news articles from .tmp/news_articles.json and generates a branded PDF
report with Kaizanate visual identity. Reuses BrandedPDF from generate_report_pdf.

Usage:
    python tools/generate_news_report_pdf.py
    python tools/generate_news_report_pdf.py --config configs/kaizanate_ai_news_research.json
"""

import argparse
import json
import os
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from load_config import add_config_arg, load_config
from generate_report_pdf import BrandedPDF, init_branding, sanitize

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TMP_DIR = os.path.join(BASE_DIR, ".tmp")

# These get set by init_branding() via generate_report_pdf module
import generate_report_pdf as _rpdf


def generate_news_report(config):
    """Generate branded PDF news report from .tmp/news_articles.json."""
    init_branding(config)
    print("Generating AI & Real Estate news report PDF...")

    # Load articles
    articles_path = os.path.join(TMP_DIR, "news_articles.json")
    if not os.path.exists(articles_path):
        print("ERROR: No news articles found at", articles_path)
        sys.exit(1)

    with open(articles_path) as f:
        data = json.load(f)

    articles = data.get("articles", [])
    if not articles:
        print("ERROR: No articles in news_articles.json")
        sys.exit(1)

    report_date = datetime.now().strftime("%B %d, %Y")
    report_title = config.get("branding", {}).get("report_title", "AI & Real Estate News Briefing")
    report_subtitle = config.get("branding", {}).get("report_subtitle", "Weekly Research Digest")
    footer_text = config.get("branding", {}).get("footer_text", "Prepared by Kaizanate")
    logo_path = config.get("branding", {}).get("logo_path", "")

    # Count by category
    ai_articles = [a for a in articles if "Real Estate" not in a.get("category", "")]
    re_articles = [a for a in articles if "Real Estate" in a.get("category", "")]

    pdf = BrandedPDF()
    pdf.set_left_margin(15)
    pdf.set_right_margin(15)

    # === COVER PAGE ===
    pdf.add_page()
    if logo_path and os.path.exists(logo_path):
        pdf.image(logo_path, x=55, y=60, w=100)
    pdf.set_y(110)
    pdf.set_draw_color(*_rpdf.ACCENT)
    pdf.set_line_width(1)
    pdf.line(85, 115, 125, 115)
    pdf.ln(15)
    pdf.set_font("Helvetica", "B", 26)
    pdf.set_text_color(*_rpdf.TEXT_PRIMARY)
    pdf.cell(0, 12, sanitize(report_title), 0, 1, "C")
    pdf.ln(5)
    pdf.set_font("Helvetica", "", 13)
    pdf.set_text_color(*_rpdf.ACCENT)
    pdf.cell(0, 8, sanitize(report_subtitle), 0, 1, "C")
    pdf.ln(15)
    pdf.set_font("Helvetica", "", 11)
    pdf.set_text_color(*_rpdf.TEXT_SECONDARY)
    pdf.cell(0, 6, report_date, 0, 1, "C")
    pdf.ln(5)
    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(*_rpdf.TEXT_MUTED)
    pdf.cell(0, 6, f"{len(articles)} Articles  |  AI: {len(ai_articles)}  |  Real Estate: {len(re_articles)}", 0, 1, "C")

    pdf.set_y(260)
    pdf.set_font("Helvetica", "", 8)
    pdf.set_text_color(*_rpdf.TEXT_MUTED)
    pdf.cell(0, 4, sanitize(footer_text), 0, 1, "C")

    # === ARTICLES OVERVIEW TABLE ===
    pdf.add_page()
    pdf.section_title(1, "Articles Overview")
    pdf.callout("Summary", f"This report covers {len(articles)} articles across AI and Real Estate industries, sourced from Google News on {report_date}.")

    cols = ["#", "Title", "Source", "Date", "Category"]
    widths = [8, 82, 30, 30, 30]
    pdf.table_header(cols, widths)
    for i, article in enumerate(articles, 1):
        pdf.table_row(
            [str(i), sanitize(article["title"][:40]), sanitize(article["source"][:15]),
             sanitize(article["date"][:15]), sanitize(article["category"][:15])],
            widths,
            highlight=(i % 2 == 0)
        )

    # === ARTICLE DETAILS ===
    pdf.add_page()
    pdf.section_title(2, "Article Details")

    for i, article in enumerate(articles, 1):
        # Check if we need a new page (leave room for at least article header + some text)
        if pdf.get_y() > 230:
            pdf.add_page()

        # Article number and title
        pdf.set_font("Helvetica", "B", 11)
        pdf.set_text_color(*_rpdf.ACCENT)
        pdf.cell(0, 7, sanitize(f"Article {i}"), 0, 1)

        pdf.set_font("Helvetica", "B", 10)
        pdf.set_text_color(*_rpdf.TEXT_PRIMARY)
        pdf.multi_cell(180, 5, sanitize(article["title"]))
        pdf.ln(1)

        # Source, date, category
        pdf.set_font("Helvetica", "", 8)
        pdf.set_text_color(*_rpdf.TEXT_SECONDARY)
        meta_line = f"Source: {article['source']}  |  Date: {article['date']}  |  Category: {article['category']}"
        pdf.cell(0, 5, sanitize(meta_line), 0, 1)
        pdf.ln(1)

        # Source URL
        pdf.set_font("Helvetica", "", 7)
        pdf.set_text_color(*_rpdf.ACCENT_LIGHT)
        pdf.cell(0, 4, sanitize(article["url"][:100]), 0, 1, link=article["url"])
        pdf.ln(2)

        # Summary text
        summary = article.get("summary", article.get("snippet", "No summary available."))
        # Truncate very long summaries for PDF readability
        words = summary.split()
        if len(words) > 150:
            summary = " ".join(words[:150]) + "..."

        pdf.body_text(summary)

        # Separator line
        pdf.set_draw_color(*_rpdf.BORDER)
        pdf.set_line_width(0.3)
        pdf.line(15, pdf.get_y(), 195, pdf.get_y())
        pdf.ln(5)

    # === METHODOLOGY ===
    if pdf.get_y() > 220:
        pdf.add_page()

    pdf.ln(10)
    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(*_rpdf.ACCENT)
    pdf.cell(0, 6, "APPENDIX", 0, 1)
    pdf.set_font("Helvetica", "B", 14)
    pdf.set_text_color(*_rpdf.TEXT_PRIMARY)
    pdf.cell(0, 8, "Methodology", 0, 1)
    pdf.set_draw_color(*_rpdf.ACCENT)
    pdf.line(15, pdf.get_y(), 195, pdf.get_y())
    pdf.ln(6)

    pdf.muted_text(f"Report generated on {report_date}")
    pdf.muted_text(f"Sources: {len(articles)} articles collected via Google News (Serper.dev API)")
    pdf.muted_text("Article summaries extracted from original sources where possible, with Google News snippets as fallback.")
    pdf.muted_text("Articles are categorized as AI, Real Estate, or AI & Real Estate based on content analysis.")

    pdf.ln(8)
    pdf.set_font("Helvetica", "", 8)
    pdf.set_text_color(*_rpdf.TEXT_MUTED)
    pdf.cell(0, 4, sanitize(f"{footer_text}  |  {report_date}"), 0, 1, "C")

    # Save PDF
    os.makedirs(TMP_DIR, exist_ok=True)
    date_str = datetime.now().strftime("%Y-%m-%d")
    pdf_path = os.path.join(TMP_DIR, f"ai_news_report_{date_str}.pdf")
    pdf.output(pdf_path)

    file_size = os.path.getsize(pdf_path)
    print(f"\n  PDF generated: {pdf_path}")
    print(f"  File size: {file_size / 1024:.0f} KB")
    return pdf_path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generate AI & Real Estate news PDF report")
    add_config_arg(parser)
    args = parser.parse_args()
    cfg = load_config(args.config)
    generate_news_report(cfg)
