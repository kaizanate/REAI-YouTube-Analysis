#!/usr/bin/env python3
"""
Slide Deck Builder
Assembles YouTube research analysis and charts into a professional .pptx
presentation with client branding (logo on every slide).
"""

import argparse
import json
import os
import sys
from datetime import datetime

from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE

DEFAULT_ANALYSIS = ".tmp/youtube_analysis.json"
DEFAULT_CHARTS_DIR = ".tmp/charts"
DEFAULT_OUTPUT = ".tmp/youtube_research.pptx"
DEFAULT_CONFIG = "configs/kaizanate_default.json"

# Slide dimensions (16:9 widescreen)
SLIDE_WIDTH = Inches(13.333)
SLIDE_HEIGHT = Inches(7.5)


def hex_to_rgb(hex_color):
    """Convert hex color string to RGBColor."""
    h = hex_color.lstrip("#")
    return RGBColor(int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


class SlideBuilder:
    def __init__(self, branding):
        self.prs = Presentation()
        self.prs.slide_width = SLIDE_WIDTH
        self.prs.slide_height = SLIDE_HEIGHT

        self.colors = {
            "bg": hex_to_rgb(branding.get("primary_color", "#1B2A4A")),
            "accent": hex_to_rgb(branding.get("accent_color", "#2EC4B6")),
            "accent2": hex_to_rgb(branding.get("secondary_accent", "#FF6B6B")),
            "highlight": hex_to_rgb(branding.get("highlight", "#FFD166")),
            "white": RGBColor(255, 255, 255),
            "muted": RGBColor(136, 153, 170),
        }

        self.logo_path = branding.get("logo", "")
        if self.logo_path and not os.path.isabs(self.logo_path):
            self.logo_path = os.path.join(os.getcwd(), self.logo_path)

    def _set_bg(self, slide):
        """Set slide background color."""
        background = slide.background
        fill = background.fill
        fill.solid()
        fill.fore_color.rgb = self.colors["bg"]

    def _add_logo(self, slide):
        """Add client logo to bottom-right corner of slide."""
        if not self.logo_path or not os.path.exists(self.logo_path):
            return
        logo_width = Inches(1.8)
        logo_height = Inches(0.6)
        left = SLIDE_WIDTH - logo_width - Inches(0.3)
        top = SLIDE_HEIGHT - logo_height - Inches(0.2)
        slide.shapes.add_picture(self.logo_path, left, top, logo_width, logo_height)

    def _add_text_box(self, slide, left, top, width, height, text, font_size=14,
                      bold=False, color=None, alignment=PP_ALIGN.LEFT):
        """Add a formatted text box to a slide."""
        txBox = slide.shapes.add_textbox(left, top, width, height)
        tf = txBox.text_frame
        tf.word_wrap = True
        p = tf.paragraphs[0]
        p.text = text
        p.font.size = Pt(font_size)
        p.font.bold = bold
        p.font.color.rgb = color or self.colors["white"]
        p.alignment = alignment
        return txBox

    def _add_accent_bar(self, slide, top):
        """Add a thin accent bar across the slide."""
        shape = slide.shapes.add_shape(
            MSO_SHAPE.RECTANGLE,
            Inches(0.5), top, Inches(12.333), Pt(3)
        )
        shape.fill.solid()
        shape.fill.fore_color.rgb = self.colors["accent"]
        shape.line.fill.background()

    def add_title_slide(self, title, subtitle):
        """Create the title slide."""
        slide = self.prs.slides.add_slide(self.prs.slide_layouts[6])  # Blank
        self._set_bg(slide)

        self._add_text_box(slide, Inches(1), Inches(2), Inches(11), Inches(1.5),
                           title, font_size=40, bold=True, color=self.colors["white"],
                           alignment=PP_ALIGN.CENTER)

        self._add_accent_bar(slide, Inches(3.6))

        self._add_text_box(slide, Inches(1), Inches(4), Inches(11), Inches(1),
                           subtitle, font_size=20, color=self.colors["muted"],
                           alignment=PP_ALIGN.CENTER)

        # Add logo larger and centered on title slide
        if self.logo_path and os.path.exists(self.logo_path):
            logo_width = Inches(3)
            logo_height = Inches(1)
            left = (SLIDE_WIDTH - logo_width) / 2
            slide.shapes.add_picture(self.logo_path, int(left), Inches(5.5), logo_width, logo_height)

    def add_section_header(self, title):
        """Create a section header slide."""
        slide = self.prs.slides.add_slide(self.prs.slide_layouts[6])
        self._set_bg(slide)
        self._add_text_box(slide, Inches(1), Inches(3), Inches(11), Inches(1.5),
                           title, font_size=36, bold=True, color=self.colors["accent"],
                           alignment=PP_ALIGN.CENTER)
        self._add_accent_bar(slide, Inches(4.6))
        self._add_logo(slide)

    def add_executive_summary(self, niche_name, insights):
        """Create executive summary slide with key findings."""
        slide = self.prs.slides.add_slide(self.prs.slide_layouts[6])
        self._set_bg(slide)

        self._add_text_box(slide, Inches(0.5), Inches(0.3), Inches(12), Inches(0.7),
                           f"Executive Summary — {niche_name}", font_size=28, bold=True)
        self._add_accent_bar(slide, Inches(1.1))

        # Add bullet points
        txBox = slide.shapes.add_textbox(Inches(0.8), Inches(1.5), Inches(11.5), Inches(5.5))
        tf = txBox.text_frame
        tf.word_wrap = True

        for i, insight in enumerate(insights):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.text = f"▸  {insight}"
            p.font.size = Pt(18)
            p.font.color.rgb = self.colors["white"]
            p.space_after = Pt(16)

        self._add_logo(slide)

    def add_chart_slide(self, title, chart_path, insights=None):
        """Create a slide with a chart and optional insight text."""
        slide = self.prs.slides.add_slide(self.prs.slide_layouts[6])
        self._set_bg(slide)

        self._add_text_box(slide, Inches(0.5), Inches(0.3), Inches(12), Inches(0.7),
                           title, font_size=24, bold=True)
        self._add_accent_bar(slide, Inches(1.0))

        if chart_path and os.path.exists(chart_path):
            if insights:
                # Chart on left (60%), text on right (40%)
                slide.shapes.add_picture(chart_path, Inches(0.3), Inches(1.3),
                                         Inches(7.8), Inches(5.5))

                txBox = slide.shapes.add_textbox(Inches(8.3), Inches(1.5), Inches(4.5), Inches(5))
                tf = txBox.text_frame
                tf.word_wrap = True
                for i, insight in enumerate(insights):
                    p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
                    p.text = f"▸  {insight}"
                    p.font.size = Pt(14)
                    p.font.color.rgb = self.colors["muted"]
                    p.space_after = Pt(12)
            else:
                # Full-width chart
                slide.shapes.add_picture(chart_path, Inches(0.3), Inches(1.3),
                                         Inches(12.5), Inches(5.8))

        self._add_logo(slide)

    def add_table_slide(self, title, headers, rows, col_widths=None):
        """Create a slide with a data table."""
        slide = self.prs.slides.add_slide(self.prs.slide_layouts[6])
        self._set_bg(slide)

        self._add_text_box(slide, Inches(0.5), Inches(0.3), Inches(12), Inches(0.7),
                           title, font_size=24, bold=True)
        self._add_accent_bar(slide, Inches(1.0))

        n_rows = min(len(rows) + 1, 11)  # Header + max 10 data rows
        n_cols = len(headers)

        if not col_widths:
            total_width = 12.0
            col_widths = [total_width / n_cols] * n_cols

        table_shape = slide.shapes.add_table(
            n_rows, n_cols,
            Inches(0.5), Inches(1.3),
            Inches(sum(col_widths)), Inches(5.5)
        )
        table = table_shape.table

        # Set column widths
        for i, w in enumerate(col_widths):
            table.columns[i].width = Inches(w)

        # Header row
        for i, header in enumerate(headers):
            cell = table.cell(0, i)
            cell.text = header
            for paragraph in cell.text_frame.paragraphs:
                paragraph.font.size = Pt(12)
                paragraph.font.bold = True
                paragraph.font.color.rgb = self.colors["white"]
            cell.fill.solid()
            cell.fill.fore_color.rgb = hex_to_rgb("#2D3F5E")

        # Data rows
        for row_idx, row_data in enumerate(rows[:10]):
            for col_idx, value in enumerate(row_data):
                cell = table.cell(row_idx + 1, col_idx)
                cell.text = str(value)
                for paragraph in cell.text_frame.paragraphs:
                    paragraph.font.size = Pt(11)
                    paragraph.font.color.rgb = self.colors["white"]
                cell.fill.solid()
                if row_idx % 2 == 0:
                    cell.fill.fore_color.rgb = hex_to_rgb("#1B2A4A")
                else:
                    cell.fill.fore_color.rgb = hex_to_rgb("#233456")

        self._add_logo(slide)

    def add_recommendations_slide(self, niche_name, recommendations):
        """Create recommendations slide with numbered action items."""
        slide = self.prs.slides.add_slide(self.prs.slide_layouts[6])
        self._set_bg(slide)

        self._add_text_box(slide, Inches(0.5), Inches(0.3), Inches(12), Inches(0.7),
                           f"Recommendations — {niche_name}", font_size=28, bold=True,
                           color=self.colors["accent"])
        self._add_accent_bar(slide, Inches(1.1))

        txBox = slide.shapes.add_textbox(Inches(0.8), Inches(1.5), Inches(11.5), Inches(5.5))
        tf = txBox.text_frame
        tf.word_wrap = True

        for i, rec in enumerate(recommendations):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.text = f"{i+1}.  {rec}"
            p.font.size = Pt(16)
            p.font.color.rgb = self.colors["white"]
            p.space_after = Pt(14)

        self._add_logo(slide)

    def save(self, output_path):
        """Save the presentation."""
        os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
        self.prs.save(output_path)


def format_number(n):
    if n >= 1_000_000:
        return f"{n/1_000_000:.1f}M"
    elif n >= 1_000:
        return f"{n/1_000:.1f}K"
    return str(int(n))


def generate_executive_insights(niche_data):
    """Generate key insight bullets from analysis data."""
    insights = []
    trending = niche_data.get("trending", {})
    benchmarking = niche_data.get("benchmarking", {})
    strategy = niche_data.get("strategy", {})

    top_videos = trending.get("top_videos_by_views", [])
    if top_videos:
        v = top_videos[0]
        insights.append(
            f"Top video: \"{v['title'][:60]}\" by {v['channel_title']} "
            f"({format_number(v['view_count'])} views)"
        )

    total = trending.get("total_videos_analyzed", 0)
    insights.append(f"{total} videos analyzed across this niche")

    channels = benchmarking.get("channels", [])
    if channels:
        insights.append(
            f"Top channel: {channels[0]['title']} "
            f"({format_number(channels[0]['subscriber_count'])} subscribers)"
        )

    keywords = trending.get("top_keywords", [])
    if keywords:
        top_kw = ", ".join(k["keyword"] for k in keywords[:4])
        insights.append(f"Trending keywords: {top_kw}")

    duration = strategy.get("duration_analysis", [])
    if duration:
        best = max(duration, key=lambda x: x["avg_views"])
        insights.append(
            f"Best performing duration: {best['bucket']} "
            f"({format_number(best['avg_views'])} avg views)"
        )

    schedule = strategy.get("posting_schedule", {})
    best_times = schedule.get("best_posting_times", [])
    if best_times:
        t = best_times[0]
        insights.append(f"Best posting time: {t['day']} at {t['hour']:02d}:00 UTC")

    return insights


def generate_recommendations(niche_name, niche_data):
    """Generate actionable recommendations from analysis."""
    recs = []
    strategy = niche_data.get("strategy", {})
    trending = niche_data.get("trending", {})

    # Duration recommendation
    duration = strategy.get("duration_analysis", [])
    if duration:
        best = max(duration, key=lambda x: x["avg_views"])
        recs.append(f"Target {best['bucket'].lower()} videos — they average {format_number(best['avg_views'])} views in this niche")

    # Posting schedule recommendation
    schedule = strategy.get("posting_schedule", {})
    best_times = schedule.get("best_posting_times", [])
    if best_times:
        top_3 = best_times[:3]
        times_str = ", ".join(f"{t['day']} {t['hour']:02d}:00" for t in top_3)
        recs.append(f"Post during peak windows: {times_str} (UTC)")

    # Title pattern recommendations
    patterns = strategy.get("title_patterns", [])
    above_avg = [p for p in patterns if p["vs_average"] > 1.2]
    if above_avg:
        best_pattern = above_avg[0]
        recs.append(
            f"Use \"{best_pattern['pattern'].lower()}\" in titles — "
            f"they perform {best_pattern['vs_average']}x above average"
        )

    # Keyword recommendations
    keywords = trending.get("top_keywords", [])
    if keywords:
        top_kw = ", ".join(k["keyword"] for k in keywords[:5])
        recs.append(f"Include trending keywords in titles and descriptions: {top_kw}")

    # Channel benchmark insight
    channels = niche_data.get("benchmarking", {}).get("channels", [])
    if channels:
        top_ch = channels[0]
        recs.append(
            f"Study {top_ch['title']}'s strategy — "
            f"they upload ~{top_ch.get('uploads_per_month', 0):.0f} videos/month "
            f"with {format_number(top_ch.get('avg_views_per_video', 0))} avg views"
        )

    recs.append("Review the engagement scatter plot to find high-engagement, low-competition topics")

    return recs


def build_deck(analysis_data, charts_dir, config, output_path):
    """Build the complete slide deck."""
    branding = config.get("branding", {})
    client_name = config.get("client_name", "YouTube Research")
    max_items = config.get("max_report_items", 5)
    builder = SlideBuilder(branding)

    date_str = datetime.now().strftime("%B %d, %Y")
    lookback = analysis_data.get("lookback_days", 30)

    # Load chart manifest
    manifest_path = os.path.join(charts_dir, "manifest.json")
    manifest = {}
    if os.path.exists(manifest_path):
        with open(manifest_path) as f:
            manifest = json.load(f)

    # Title slide
    niche_names = ", ".join(analysis_data.get("niches", {}).keys())
    builder.add_title_slide(
        "YouTube Research Report",
        f"{client_name}  |  {niche_names}  |  {date_str}  |  Last {lookback} days"
    )

    # Per-niche slides
    for niche_name, niche_data in analysis_data.get("niches", {}).items():
        charts = manifest.get(niche_name, {})

        # Section header
        builder.add_section_header(f"{niche_name} Niche")

        # Executive summary
        insights = generate_executive_insights(niche_data)
        builder.add_executive_summary(niche_name, insights)

        # Top videos table
        top_videos = niche_data.get("trending", {}).get("top_videos_by_views", [])[:max_items]
        if top_videos:
            headers = ["#", "Title", "Channel", "Views", "Engagement"]
            rows = []
            for i, v in enumerate(top_videos):
                rows.append([
                    str(i + 1),
                    v["title"][:50],
                    v["channel_title"][:20],
                    format_number(v["view_count"]),
                    f"{v.get('engagement_rate', 0)*100:.2f}%",
                ])
            builder.add_table_slide(
                f"Top Trending Videos — {niche_name}",
                headers, rows,
                col_widths=[0.5, 5.0, 2.5, 1.5, 1.5]
            )

        # Top videos chart
        chart_path = charts.get("top_videos_bar")
        if chart_path:
            builder.add_chart_slide(f"Top Videos by Views — {niche_name}", chart_path)

        # Keywords chart
        chart_path = charts.get("keywords")
        if chart_path:
            kw_data = niche_data.get("trending", {}).get("top_keywords", [])
            kw_insights = None
            if kw_data:
                kw_insights = [
                    f"\"{k['keyword']}\" appears {k['count']} times" for k in kw_data[:5]
                ]
            builder.add_chart_slide(f"Trending Keywords — {niche_name}", chart_path, kw_insights)

        # Channel benchmarking
        chart_path = charts.get("channel_benchmark")
        if chart_path:
            builder.add_chart_slide(f"Channel Benchmarking — {niche_name}", chart_path)

        # Channel table
        channels = niche_data.get("benchmarking", {}).get("channels", [])[:max_items]
        if channels:
            headers = ["Channel", "Subscribers", "Avg Views", "Uploads/Mo"]
            rows = [
                [c["title"][:25], format_number(c["subscriber_count"]),
                 format_number(c["avg_views_per_video"]), f"{c.get('uploads_per_month', 0):.1f}"]
                for c in channels
            ]
            builder.add_table_slide(
                f"Top Channels — {niche_name}",
                headers, rows,
                col_widths=[4.0, 2.5, 2.5, 2.0]
            )

        # Duration performance
        chart_path = charts.get("duration_performance")
        if chart_path:
            dur_data = niche_data.get("strategy", {}).get("duration_analysis", [])
            dur_insights = None
            if dur_data:
                best = max(dur_data, key=lambda x: x["avg_views"])
                dur_insights = [
                    f"{best['bucket']} videos perform best",
                    f"Average {format_number(best['avg_views'])} views ({best['count']} videos sampled)",
                ]
            builder.add_chart_slide(f"Video Duration vs Performance — {niche_name}", chart_path, dur_insights)

        # Posting schedule heatmap
        chart_path = charts.get("posting_heatmap")
        if chart_path:
            sched = niche_data.get("strategy", {}).get("posting_schedule", {})
            best_times = sched.get("best_posting_times", [])
            sched_insights = None
            if best_times:
                sched_insights = [
                    f"Best: {t['day']} at {t['hour']:02d}:00 ({format_number(t['avg_views'])} avg views)"
                    for t in best_times[:4]
                ]
            builder.add_chart_slide(f"Posting Schedule Analysis — {niche_name}", chart_path, sched_insights)

        # Title patterns
        chart_path = charts.get("title_patterns")
        if chart_path:
            builder.add_chart_slide(f"Title Patterns vs Performance — {niche_name}", chart_path)

        # Engagement scatter
        chart_path = charts.get("engagement_scatter")
        if chart_path:
            builder.add_chart_slide(f"Views vs Engagement — {niche_name}", chart_path)

        # Recommendations
        recs = generate_recommendations(niche_name, niche_data)
        builder.add_recommendations_slide(niche_name, recs)

    builder.save(output_path)
    return output_path


def main():
    parser = argparse.ArgumentParser(description="Build YouTube research slide deck")
    parser.add_argument("--analysis", default=DEFAULT_ANALYSIS)
    parser.add_argument("--charts-dir", default=DEFAULT_CHARTS_DIR)
    parser.add_argument("--config", default=DEFAULT_CONFIG)
    parser.add_argument("--output", default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    if not os.path.exists(args.analysis):
        print(f"ERROR: Analysis file not found: {args.analysis}")
        sys.exit(1)

    with open(args.analysis) as f:
        analysis_data = json.load(f)

    config = {}
    if os.path.exists(args.config):
        with open(args.config) as f:
            config = json.load(f)
    else:
        print(f"WARNING: Config file not found: {args.config}, using defaults")

    print(f"Building slide deck...")
    print(f"  Analysis: {args.analysis}")
    print(f"  Charts: {args.charts_dir}")
    print(f"  Config: {args.config}")

    output = build_deck(analysis_data, args.charts_dir, config, args.output)

    file_size = os.path.getsize(output) / (1024 * 1024)
    print(f"\nSlide deck complete!")
    print(f"  Output: {output}")
    print(f"  Size: {file_size:.1f} MB")

    niche_count = len(analysis_data.get("niches", {}))
    approx_slides = 1 + (niche_count * 11)
    print(f"  Approx slides: {approx_slides}")


if __name__ == "__main__":
    main()
