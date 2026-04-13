#!/usr/bin/env python3
"""
YouTube Chart Generation Tool
Creates professional publication-quality charts from analysis data.
All charts are 16:9 (1920x1080) at 150 DPI for slide compatibility.
"""

import argparse
import json
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker
import numpy as np
import seaborn as sns

DEFAULT_INPUT = ".tmp/youtube_analysis.json"
DEFAULT_OUTPUT_DIR = ".tmp/charts"

# Kaizanate brand colors
COLORS = {
    "bg": "#1B2A4A",
    "text": "#FFFFFF",
    "accent1": "#2EC4B6",
    "accent2": "#FF6B6B",
    "accent3": "#FFD166",
    "accent4": "#6C63FF",
    "grid": "#2D3F5E",
    "muted": "#8899AA",
}

FIGSIZE = (19.2, 10.8)
DPI = 150


def setup_style():
    """Set global matplotlib style for dark professional look."""
    plt.rcParams.update({
        "figure.facecolor": COLORS["bg"],
        "axes.facecolor": COLORS["bg"],
        "axes.edgecolor": COLORS["grid"],
        "axes.labelcolor": COLORS["text"],
        "text.color": COLORS["text"],
        "xtick.color": COLORS["muted"],
        "ytick.color": COLORS["muted"],
        "grid.color": COLORS["grid"],
        "grid.alpha": 0.3,
        "font.family": "sans-serif",
        "font.size": 14,
        "axes.titlesize": 22,
        "axes.labelsize": 16,
    })


def format_number(n):
    """Format large numbers for display (1.2M, 45.3K, etc.)."""
    if n >= 1_000_000:
        return f"{n/1_000_000:.1f}M"
    elif n >= 1_000:
        return f"{n/1_000:.1f}K"
    return str(int(n))


def truncate(text, max_len=45):
    """Truncate text with ellipsis."""
    return text[:max_len - 3] + "..." if len(text) > max_len else text


def chart_top_videos(niche_data, niche_name, output_dir, max_items=5):
    """Horizontal bar chart of top videos by views."""
    videos = niche_data["trending"]["top_videos_by_views"][:max_items]
    if not videos:
        return None

    fig, ax = plt.subplots(figsize=FIGSIZE)

    titles = [truncate(v["title"]) for v in reversed(videos)]
    views = [v["view_count"] for v in reversed(videos)]
    colors = [COLORS["accent1"]] * len(videos)
    colors[-1] = COLORS["accent3"]  # Highlight top video

    bars = ax.barh(titles, views, color=colors, height=0.6, edgecolor="none")

    for bar, view in zip(bars, views):
        ax.text(bar.get_width() + max(views) * 0.01, bar.get_y() + bar.get_height() / 2,
                format_number(view), va="center", fontsize=13, color=COLORS["muted"])

    ax.set_title(f"Top {len(videos)} Videos by Views — {niche_name}", fontweight="bold", pad=20)
    ax.set_xlabel("Views")
    ax.xaxis.set_major_formatter(ticker.FuncFormatter(lambda x, _: format_number(x)))
    ax.grid(axis="x", alpha=0.2)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    plt.tight_layout()
    path = os.path.join(output_dir, f"{niche_name.lower().replace(' ', '_')}_top_videos_bar.png")
    fig.savefig(path, dpi=DPI, bbox_inches="tight", facecolor=COLORS["bg"])
    plt.close(fig)
    return path


def chart_channel_benchmark(niche_data, niche_name, output_dir, max_items=5):
    """Grouped bar chart comparing top channels across key metrics."""
    channels = niche_data["benchmarking"]["channels"][:max_items]
    if len(channels) < 2:
        return None

    fig, axes = plt.subplots(1, 3, figsize=FIGSIZE)

    names = [truncate(c["title"], 20) for c in channels]
    x = np.arange(len(names))
    width = 0.6

    metrics = [
        ("Subscribers", [c["subscriber_count"] for c in channels], COLORS["accent1"]),
        ("Avg Views/Video", [c["avg_views_per_video"] for c in channels], COLORS["accent3"]),
        ("Uploads/Month", [c["uploads_per_month"] for c in channels], COLORS["accent2"]),
    ]

    for ax, (label, values, color) in zip(axes, metrics):
        bars = ax.bar(x, values, width, color=color, edgecolor="none")
        ax.set_title(label, fontweight="bold", fontsize=16)
        ax.set_xticks(x)
        ax.set_xticklabels(names, rotation=45, ha="right", fontsize=10)
        ax.yaxis.set_major_formatter(ticker.FuncFormatter(lambda y, _: format_number(y)))
        ax.grid(axis="y", alpha=0.2)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

    fig.suptitle(f"Channel Benchmarking — {niche_name}", fontweight="bold", fontsize=22, y=1.02)
    plt.tight_layout()
    path = os.path.join(output_dir, f"{niche_name.lower().replace(' ', '_')}_channel_benchmark.png")
    fig.savefig(path, dpi=DPI, bbox_inches="tight", facecolor=COLORS["bg"])
    plt.close(fig)
    return path


def chart_posting_heatmap(niche_data, niche_name, output_dir):
    """Heatmap showing average views by day of week and hour."""
    schedule = niche_data["strategy"]["posting_schedule"]
    avg_views_matrix = schedule["avg_views_matrix"]

    days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    hours = list(range(24))

    matrix = []
    for day in days:
        row = [avg_views_matrix.get(day, {}).get(str(h), 0) for h in hours]
        matrix.append(row)

    data = np.array(matrix)
    if data.max() == 0:
        return None

    fig, ax = plt.subplots(figsize=FIGSIZE)

    hour_labels = [f"{h:02d}" for h in hours]
    sns.heatmap(
        data, ax=ax,
        xticklabels=hour_labels,
        yticklabels=days,
        cmap="YlOrRd",
        linewidths=0.5,
        linecolor=COLORS["bg"],
        cbar_kws={"label": "Avg Views", "shrink": 0.8},
        fmt=".0f",
    )

    ax.set_title(f"Posting Schedule Performance — {niche_name}", fontweight="bold", pad=20)
    ax.set_xlabel("Hour (UTC)")
    ax.set_ylabel("")

    plt.tight_layout()
    path = os.path.join(output_dir, f"{niche_name.lower().replace(' ', '_')}_posting_heatmap.png")
    fig.savefig(path, dpi=DPI, bbox_inches="tight", facecolor=COLORS["bg"])
    plt.close(fig)
    return path


def chart_duration_performance(niche_data, niche_name, output_dir):
    """Bar chart of average views by video duration bucket."""
    duration_data = niche_data["strategy"]["duration_analysis"]
    if not duration_data:
        return None

    fig, ax = plt.subplots(figsize=FIGSIZE)

    buckets = [d["bucket"] for d in duration_data]
    avg_views = [d["avg_views"] for d in duration_data]
    counts = [d["count"] for d in duration_data]
    colors = [COLORS["accent1"], COLORS["accent3"], COLORS["accent2"], COLORS["accent4"]]

    bars = ax.bar(buckets, avg_views, color=colors[:len(buckets)], width=0.5, edgecolor="none")

    for bar, count, views in zip(bars, counts, avg_views):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + max(avg_views) * 0.02,
                f"{format_number(views)}\n({count} videos)", ha="center", fontsize=13, color=COLORS["muted"])

    ax.set_title(f"Performance by Video Duration — {niche_name}", fontweight="bold", pad=20)
    ax.set_ylabel("Average Views")
    ax.yaxis.set_major_formatter(ticker.FuncFormatter(lambda y, _: format_number(y)))
    ax.grid(axis="y", alpha=0.2)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    plt.tight_layout()
    path = os.path.join(output_dir, f"{niche_name.lower().replace(' ', '_')}_duration_performance.png")
    fig.savefig(path, dpi=DPI, bbox_inches="tight", facecolor=COLORS["bg"])
    plt.close(fig)
    return path


def chart_keywords(niche_data, niche_name, output_dir):
    """Horizontal bar chart of top keywords by frequency."""
    keywords = niche_data["trending"]["top_keywords"][:15]
    if not keywords:
        return None

    fig, ax = plt.subplots(figsize=FIGSIZE)

    kws = [k["keyword"] for k in reversed(keywords)]
    counts = [k["count"] for k in reversed(keywords)]
    types = [k.get("type", "unigram") for k in reversed(keywords)]
    colors = [COLORS["accent3"] if t == "bigram" else COLORS["accent1"] for t in types]

    bars = ax.barh(kws, counts, color=colors, height=0.6, edgecolor="none")

    for bar, count in zip(bars, counts):
        ax.text(bar.get_width() + 0.3, bar.get_y() + bar.get_height() / 2,
                str(count), va="center", fontsize=12, color=COLORS["muted"])

    ax.set_title(f"Trending Keywords — {niche_name}", fontweight="bold", pad=20)
    ax.set_xlabel("Frequency")
    ax.grid(axis="x", alpha=0.2)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    # Legend for unigram vs bigram
    from matplotlib.patches import Patch
    legend_elements = [
        Patch(facecolor=COLORS["accent1"], label="Single word"),
        Patch(facecolor=COLORS["accent3"], label="Two-word phrase"),
    ]
    ax.legend(handles=legend_elements, loc="lower right", fontsize=12,
              facecolor=COLORS["bg"], edgecolor=COLORS["grid"])

    plt.tight_layout()
    path = os.path.join(output_dir, f"{niche_name.lower().replace(' ', '_')}_keywords.png")
    fig.savefig(path, dpi=DPI, bbox_inches="tight", facecolor=COLORS["bg"])
    plt.close(fig)
    return path


def chart_engagement_scatter(niche_data, niche_name, output_dir):
    """Scatter plot of views vs engagement rate."""
    videos = niche_data["trending"]["top_videos_composite"][:50]
    if len(videos) < 3:
        return None

    # Use all videos from top_videos_by_views for broader coverage
    all_top = niche_data["trending"]["top_videos_by_views"][:50]

    fig, ax = plt.subplots(figsize=FIGSIZE)

    views = [v["view_count"] for v in all_top]
    engagement = [v["engagement_rate"] * 100 for v in all_top]
    comments = [max(v.get("comment_count", 1), 1) for v in all_top]

    # Normalize bubble size
    max_comments = max(comments)
    sizes = [max(c / max_comments * 500, 30) for c in comments]

    scatter = ax.scatter(views, engagement, s=sizes, c=COLORS["accent1"],
                         alpha=0.6, edgecolors=COLORS["accent3"], linewidths=0.5)

    # Label top 5 outliers by composite score
    top_5 = sorted(all_top, key=lambda x: x.get("composite_score", 0), reverse=True)[:5]
    for v in top_5:
        ax.annotate(
            truncate(v["title"], 30),
            (v["view_count"], v["engagement_rate"] * 100),
            fontsize=10, color=COLORS["accent3"],
            textcoords="offset points", xytext=(10, 5),
            arrowprops=dict(arrowstyle="->", color=COLORS["accent3"], lw=0.8),
        )

    ax.set_title(f"Views vs Engagement Rate — {niche_name}", fontweight="bold", pad=20)
    ax.set_xlabel("Views")
    ax.set_ylabel("Engagement Rate (%)")
    ax.xaxis.set_major_formatter(ticker.FuncFormatter(lambda x, _: format_number(x)))
    ax.grid(alpha=0.2)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    plt.tight_layout()
    path = os.path.join(output_dir, f"{niche_name.lower().replace(' ', '_')}_engagement_scatter.png")
    fig.savefig(path, dpi=DPI, bbox_inches="tight", facecolor=COLORS["bg"])
    plt.close(fig)
    return path


def chart_title_patterns(niche_data, niche_name, output_dir):
    """Bar chart showing average views by title pattern."""
    patterns = niche_data["strategy"]["title_patterns"]
    if not patterns:
        return None

    fig, ax = plt.subplots(figsize=FIGSIZE)

    labels = [p["pattern"] for p in patterns]
    avg_views = [p["avg_views"] for p in patterns]
    vs_avg = [p["vs_average"] for p in patterns]
    colors = [COLORS["accent1"] if v >= 1.0 else COLORS["accent2"] for v in vs_avg]

    bars = ax.bar(labels, avg_views, color=colors, width=0.5, edgecolor="none")

    for bar, vs, views in zip(bars, vs_avg, avg_views):
        label = f"{format_number(views)}\n({vs:.1f}x avg)"
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + max(avg_views) * 0.02,
                label, ha="center", fontsize=12, color=COLORS["muted"])

    ax.set_title(f"Title Patterns vs Performance — {niche_name}", fontweight="bold", pad=20)
    ax.set_ylabel("Average Views")
    ax.yaxis.set_major_formatter(ticker.FuncFormatter(lambda y, _: format_number(y)))
    ax.grid(axis="y", alpha=0.2)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    plt.xticks(rotation=30, ha="right")

    # Legend
    from matplotlib.patches import Patch
    legend_elements = [
        Patch(facecolor=COLORS["accent1"], label="Above average"),
        Patch(facecolor=COLORS["accent2"], label="Below average"),
    ]
    ax.legend(handles=legend_elements, loc="upper right", fontsize=12,
              facecolor=COLORS["bg"], edgecolor=COLORS["grid"])

    plt.tight_layout()
    path = os.path.join(output_dir, f"{niche_name.lower().replace(' ', '_')}_title_patterns.png")
    fig.savefig(path, dpi=DPI, bbox_inches="tight", facecolor=COLORS["bg"])
    plt.close(fig)
    return path


def generate_all_charts(analysis_data, output_dir, max_items=5):
    """Generate all charts for all niches."""
    os.makedirs(output_dir, exist_ok=True)
    manifest = {}

    # Charts that accept max_items
    capped_charts = [
        ("top_videos_bar", chart_top_videos),
        ("channel_benchmark", chart_channel_benchmark),
    ]
    # Charts that don't need capping
    standard_charts = [
        ("posting_heatmap", chart_posting_heatmap),
        ("duration_performance", chart_duration_performance),
        ("keywords", chart_keywords),
        ("engagement_scatter", chart_engagement_scatter),
        ("title_patterns", chart_title_patterns),
    ]

    for niche_name, niche_data in analysis_data.get("niches", {}).items():
        print(f"\nGenerating charts for: {niche_name}")
        manifest[niche_name] = {}

        for chart_name, chart_func in capped_charts:
            try:
                path = chart_func(niche_data, niche_name, output_dir, max_items=max_items)
                if path:
                    manifest[niche_name][chart_name] = path
                    print(f"  ✓ {chart_name}")
                else:
                    print(f"  ⊘ {chart_name} (insufficient data)")
            except Exception as e:
                print(f"  ✗ {chart_name}: {e}")

        for chart_name, chart_func in standard_charts:
            try:
                path = chart_func(niche_data, niche_name, output_dir)
                if path:
                    manifest[niche_name][chart_name] = path
                    print(f"  ✓ {chart_name}")
                else:
                    print(f"  ⊘ {chart_name} (insufficient data)")
            except Exception as e:
                print(f"  ✗ {chart_name}: {e}")

    return manifest


def main():
    parser = argparse.ArgumentParser(description="Generate charts from YouTube analysis data")
    parser.add_argument("--input", default=DEFAULT_INPUT)
    parser.add_argument("--output-dir", default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--max-items", type=int, default=5, help="Max items per niche in charts (default: 5)")
    args = parser.parse_args()

    if not os.path.exists(args.input):
        print(f"ERROR: Input file not found: {args.input}")
        sys.exit(1)

    with open(args.input) as f:
        analysis_data = json.load(f)

    setup_style()
    manifest = generate_all_charts(analysis_data, args.output_dir, max_items=args.max_items)

    # Save manifest
    manifest_path = os.path.join(args.output_dir, "manifest.json")
    with open(manifest_path, "w") as f:
        json.dump(manifest, f, indent=2)

    total = sum(len(charts) for charts in manifest.values())
    print(f"\nChart generation complete!")
    print(f"  Total charts: {total}")
    print(f"  Output directory: {args.output_dir}")
    print(f"  Manifest: {manifest_path}")


if __name__ == "__main__":
    main()
