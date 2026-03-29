"""Markdown + JSONL report generator.

Produces a structured daily report optimized for LLM consumption.
Every piece of data is in tables or lists — no ambiguous prose.
"""

import json
from collections import defaultdict
from datetime import datetime, timedelta
from typing import Any


def generate_report(events: list[dict], date_str: str,
                    start_time: str, end_time: str,
                    config: dict) -> str:
    """Generate the full markdown report from recorded events.

    This is the main output — designed to be copy-pasted into Claude/ChatGPT
    for productivity analysis.
    """
    # Filter to activity events only
    activities = [e for e in events if e.get("type") == "activity"]
    idle_events = [e for e in events if e.get("type") in ("idle_start", "idle_end")]

    if not activities:
        return f"# DayLog — {date_str}\n\nNo activity recorded.\n"

    # Parse day of week
    try:
        dt = datetime.strptime(date_str, "%Y-%m-%d")
        day_name = dt.strftime("%A")
    except ValueError:
        day_name = ""

    # --- Compute metrics ---
    poll_interval = config["settings"]["poll_interval"]
    deep_work_threshold = config["settings"]["deep_work_threshold"]

    # Time calculations
    total_samples = len(activities)
    active_seconds = total_samples * poll_interval
    active_hours = active_seconds / 3600

    # Idle time
    total_idle = sum(e.get("idle_seconds", 0) for e in idle_events if e.get("type") == "idle_end")
    idle_hours = total_idle / 3600

    # App usage
    app_time: dict[str, float] = defaultdict(float)
    app_category: dict[str, str] = {}
    for e in activities:
        app = e["app"]
        app_time[app] += poll_interval
        app_category[app] = e.get("category", "neutral")

    # Category breakdown
    cat_time: dict[str, float] = defaultdict(float)
    for e in activities:
        cat_time[e.get("category", "neutral")] += poll_interval

    # URL tracking
    url_visits: dict[str, dict] = defaultdict(lambda: {"count": 0, "seconds": 0})
    for e in activities:
        url = e.get("url", "")
        if url:
            domain = _extract_domain(url)
            if domain:
                url_visits[domain]["count"] += 1
                url_visits[domain]["seconds"] += poll_interval
                url_visits[domain]["category"] = e.get("category", "neutral")

    # App switches (count consecutive changes)
    switches = 0
    last_app = ""
    for e in activities:
        if e["app"] != last_app and last_app:
            switches += 1
        last_app = e["app"]

    # Switches per hour
    switches_per_hour = switches / max(active_hours, 0.1)

    # Unique apps and URLs
    unique_apps = len(app_time)
    unique_urls = len(url_visits)

    # Deep work blocks
    deep_blocks = _find_deep_work_blocks(activities, poll_interval, deep_work_threshold)

    # Productivity score: productive% - distraction% + 50, clamped 0-100
    productive_pct = (cat_time.get("productive", 0) / max(active_seconds, 1)) * 100
    distraction_pct = (cat_time.get("distraction", 0) / max(active_seconds, 1)) * 100
    score = max(0, min(100, int(productive_pct - distraction_pct + 50)))

    # Hourly breakdown
    hourly = _compute_hourly(activities, poll_interval)

    # Window title analysis (top activities)
    window_time: dict[str, float] = defaultdict(float)
    for e in activities:
        key = f"{e['app']} -> {e.get('title', '')[:60]}" if e.get("title") else e["app"]
        window_time[key] += poll_interval

    # Timeline (30-min blocks)
    timeline = _compute_timeline(activities, poll_interval,
                                  config["settings"]["summary_interval"])

    # TL;DR
    top_app = max(app_time, key=app_time.get) if app_time else "unknown"
    top_cat = max(cat_time, key=cat_time.get) if cat_time else "neutral"
    tldr = (
        f"Spent {active_hours:.1f}h active, primarily in {top_app} "
        f"({_fmt_duration(app_time.get(top_app, 0))}). "
        f"Productivity score: {score}/100. "
        f"{len(deep_blocks)} deep work block{'s' if len(deep_blocks) != 1 else ''}"
        f"{f', longest {deep_blocks[0][2]} min in {deep_blocks[0][0]}' if deep_blocks else ''}."
    )

    # --- Build report ---
    lines = []
    _w = lines.append

    _w(f"# DayLog — {date_str} ({day_name})\n")

    _w(f"## TL;DR")
    _w(f"{tldr}\n")

    # Overview table
    _w("## Overview")
    _w("| Metric | Value |")
    _w("|--------|-------|")
    _w(f"| Tracking period | {start_time} – {end_time} |")
    _w(f"| Active time | {active_hours:.1f} hours |")
    _w(f"| Idle time | {idle_hours:.1f} hours |")
    _w(f"| App switches | {switches} |")
    _w(f"| Context switches/hour | {switches_per_hour:.1f} |")
    _w(f"| Unique apps | {unique_apps} |")
    _w(f"| Unique URLs | {unique_urls} |")
    longest_block = f" (longest: {deep_blocks[0][2]} min in {deep_blocks[0][0]})" if deep_blocks else ""
    _w(f"| Deep work blocks | {len(deep_blocks)}{longest_block} |")
    _w("")

    # Productivity score
    _w(f"## Productivity Score: {score}/100\n")

    # Category breakdown
    _w("## Category Breakdown")
    cat_emoji = {"productive": "🟢", "communication": "🟡", "distraction": "🔴", "neutral": "⚪"}
    for cat in ["productive", "communication", "distraction", "neutral"]:
        secs = cat_time.get(cat, 0)
        pct = (secs / max(active_seconds, 1)) * 100
        emoji = cat_emoji.get(cat, "⚪")
        _w(f"{emoji} {cat.title()}: {pct:.1f}% ({_fmt_duration(secs)})")
    _w("")

    # Deep work blocks
    if deep_blocks:
        _w("## Deep Work Blocks")
        for i, (app, start, duration_min, title) in enumerate(deep_blocks, 1):
            title_str = f' — "{title[:50]}"' if title else ""
            _w(f"{i}. {start} ({duration_min} min) → {app}{title_str}")
        _w("")

    # Top apps
    _w("## Top Apps")
    sorted_apps = sorted(app_time.items(), key=lambda x: -x[1])
    for i, (app, secs) in enumerate(sorted_apps[:10], 1):
        cat = app_category.get(app, "neutral")
        emoji = cat_emoji.get(cat, "⚪")
        _w(f"{i}. {emoji} {app} — {_fmt_duration(secs)}")
    _w("")

    # Top activities by window
    _w("## Top Activities (by window)")
    sorted_windows = sorted(window_time.items(), key=lambda x: -x[1])
    for i, (window, secs) in enumerate(sorted_windows[:10], 1):
        _w(f"{i}. {window} — {_fmt_duration(secs)}")
    _w("")

    # Websites
    if url_visits:
        _w(f"## Websites Visited ({unique_urls} unique)")
        for cat_name in ["productive", "communication", "distraction", "neutral"]:
            cat_urls = {d: v for d, v in url_visits.items()
                        if v.get("category") == cat_name}
            if cat_urls:
                _w(f"### {cat_name.title()}")
                sorted_urls = sorted(cat_urls.items(), key=lambda x: -x[1]["seconds"])
                for domain, data in sorted_urls[:8]:
                    _w(f"- {domain} (visited {data['count']}x, {_fmt_duration(data['seconds'])} total)")
        _w("")

    # Hourly heatmap
    _w("## Hourly Heatmap")
    _w("| Hour | Active | Top Category | Switches | Notes |")
    _w("|------|--------|-------------|----------|-------|")
    for hour_data in hourly:
        h = hour_data["hour"]
        active_min = hour_data["active_min"]
        top_cat_h = hour_data["top_category"]
        sw = hour_data["switches"]
        notes = hour_data["notes"]
        emoji = cat_emoji.get(top_cat_h, "⚪")
        _w(f"| {h:02d}:00 | {active_min} min | {emoji} {top_cat_h} | {sw} | {notes} |")
    _w("")

    # Timeline (30-min blocks)
    _w("## Timeline (30-min blocks)")
    for block in timeline:
        _w(f"### {block['start']} – {block['end']}")
        for app, secs in block["apps"][:5]:
            _w(f"- {app}: {_fmt_duration(secs)}")
        if block["top_category"]:
            emoji = cat_emoji.get(block["top_category"], "⚪")
            _w(f"Category: {emoji} {block['top_category']}: {block['category_pct']:.0f}%")
        _w("")

    # Raw data reference
    _w("## Raw Data")
    _w(f"Event log: `{date_str}.jsonl`")
    _w(f"Config: `~/.daylog/config.yaml`")
    _w("")

    return "\n".join(lines)


def _fmt_duration(seconds: float) -> str:
    """Format seconds as human-readable duration."""
    if seconds < 60:
        return f"{int(seconds)}s"
    minutes = seconds / 60
    if minutes < 60:
        return f"{minutes:.1f} min"
    hours = minutes / 60
    return f"{hours:.1f} hours"


def _extract_domain(url: str) -> str:
    if not url:
        return ""
    url = url.split("://", 1)[-1]
    domain = url.split("/", 1)[0].split("?", 1)[0].split(":")[0]
    if domain.startswith("www."):
        domain = domain[4:]
    return domain


def _find_deep_work_blocks(activities: list[dict], poll_interval: int,
                            threshold: int) -> list[tuple[str, str, int, str]]:
    """Find uninterrupted blocks in a single app exceeding threshold.

    Returns list of (app_name, start_time, duration_minutes, window_title).
    """
    blocks = []
    if not activities:
        return blocks

    current_app = activities[0]["app"]
    current_title = activities[0].get("title", "")
    block_start = activities[0]["ts"]
    block_duration = poll_interval

    for event in activities[1:]:
        if event["app"] == current_app:
            block_duration += poll_interval
        else:
            if block_duration >= threshold:
                start_hhmm = block_start[11:16] if len(block_start) > 16 else block_start
                blocks.append((current_app, start_hhmm, block_duration // 60, current_title))

            current_app = event["app"]
            current_title = event.get("title", "")
            block_start = event["ts"]
            block_duration = poll_interval

    # Check last block
    if block_duration >= threshold:
        start_hhmm = block_start[11:16] if len(block_start) > 16 else block_start
        blocks.append((current_app, start_hhmm, block_duration // 60, current_title))

    return sorted(blocks, key=lambda x: -x[2])


def _compute_hourly(activities: list[dict],
                     poll_interval: int) -> list[dict]:
    """Compute per-hour statistics."""
    hours: dict[int, dict] = {}

    for event in activities:
        try:
            h = int(event["ts"][11:13])
        except (ValueError, IndexError):
            continue

        if h not in hours:
            hours[h] = {"samples": 0, "categories": defaultdict(int),
                        "apps": set(), "last_app": "", "switches": 0}

        hours[h]["samples"] += 1
        hours[h]["categories"][event.get("category", "neutral")] += 1
        if event["app"] != hours[h]["last_app"] and hours[h]["last_app"]:
            hours[h]["switches"] += 1
        hours[h]["last_app"] = event["app"]
        hours[h]["apps"].add(event["app"])

    result = []
    for h in sorted(hours.keys()):
        data = hours[h]
        active_min = (data["samples"] * poll_interval) // 60
        top_cat = max(data["categories"], key=data["categories"].get) if data["categories"] else "neutral"

        notes = ""
        # Check for deep work (>80% in one category)
        if data["samples"] > 0:
            max_cat_pct = max(data["categories"].values()) / data["samples"]
            if max_cat_pct > 0.8 and top_cat == "productive":
                notes = "Deep work block"
            elif data["switches"] > 20:
                notes = "High context switching"

        result.append({
            "hour": h,
            "active_min": active_min,
            "top_category": top_cat,
            "switches": data["switches"],
            "notes": notes,
        })

    return result


def _compute_timeline(activities: list[dict], poll_interval: int,
                       summary_interval: int) -> list[dict]:
    """Compute 30-minute summary blocks."""
    if not activities:
        return []

    blocks = []
    block_events = []
    block_start_ts = activities[0]["ts"]

    try:
        block_start = datetime.fromisoformat(block_start_ts)
    except ValueError:
        return []

    block_end = block_start + timedelta(seconds=summary_interval)

    for event in activities:
        try:
            event_time = datetime.fromisoformat(event["ts"])
        except ValueError:
            continue

        if event_time >= block_end:
            # Close current block
            if block_events:
                blocks.append(_summarize_block(
                    block_events, block_start, block_end, poll_interval,
                ))
            # Start new block
            block_start = block_end
            block_end = block_start + timedelta(seconds=summary_interval)
            block_events = []

        block_events.append(event)

    # Close last block
    if block_events:
        blocks.append(_summarize_block(
            block_events, block_start, block_end, poll_interval,
        ))

    return blocks


def _summarize_block(events: list[dict], start: datetime,
                      end: datetime, poll_interval: int) -> dict:
    """Summarize a 30-minute block of events."""
    app_time: dict[str, float] = defaultdict(float)
    cat_time: dict[str, float] = defaultdict(float)

    for e in events:
        app_time[e["app"]] += poll_interval
        cat_time[e.get("category", "neutral")] += poll_interval

    total = sum(cat_time.values()) or 1
    top_cat = max(cat_time, key=cat_time.get) if cat_time else "neutral"
    top_pct = (cat_time[top_cat] / total) * 100

    sorted_apps = sorted(app_time.items(), key=lambda x: -x[1])

    return {
        "start": start.strftime("%H:%M"),
        "end": end.strftime("%H:%M"),
        "apps": sorted_apps[:5],
        "top_category": top_cat,
        "category_pct": top_pct,
    }
