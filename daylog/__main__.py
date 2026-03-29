"""daylog CLI entry point.

Usage: daylog [command] [options]
   or: python3 -m daylog [command] [options]
"""

import argparse
import json
import os
import sys
import time
from datetime import date
from pathlib import Path

from . import __version__


def main():
    parser = argparse.ArgumentParser(
        prog="daylog",
        description="Lightweight macOS activity tracker. Feed daily logs to Claude/ChatGPT for AI productivity analysis.",
    )
    parser.add_argument("--version", action="version", version=f"daylog {__version__}")

    subparsers = parser.add_subparsers(dest="command")

    # start
    start_p = subparsers.add_parser("start", help="Start tracking")
    start_p.add_argument("--bg", action="store_true", help="Run in background via launchd")
    start_p.add_argument("--interval", type=int, help="Poll interval in seconds")
    start_p.add_argument("--idle", type=int, help="Idle threshold in seconds")
    start_p.add_argument("--no-urls", action="store_true", help="Don't track browser URLs")
    start_p.add_argument("--output", help="Custom output directory")

    # stop
    subparsers.add_parser("stop", help="Stop tracking and generate report")

    # status
    subparsers.add_parser("status", help="Show tracker status")

    # install
    subparsers.add_parser("install", help="Install LaunchAgent (auto-start on login)")

    # uninstall
    subparsers.add_parser("uninstall", help="Remove LaunchAgent")

    # report
    report_p = subparsers.add_parser("report", help="Generate report from today's raw log")
    report_p.add_argument("--date", help="Date to report on (YYYY-MM-DD, default: today)")

    # config
    subparsers.add_parser("config", help="Open config file in $EDITOR")

    # tail
    subparsers.add_parser("tail", help="Live tail of current activity")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        return

    dispatch = {
        "start": cmd_start,
        "stop": cmd_stop,
        "status": cmd_status,
        "install": cmd_install,
        "uninstall": cmd_uninstall,
        "report": cmd_report,
        "config": cmd_config,
        "tail": cmd_tail,
    }

    dispatch[args.command](args)


def cmd_start(args):
    from .config import load_config
    from .tracker import Tracker, is_running

    running, pid = is_running()
    if running:
        print(f"daylog: already running (PID {pid})")
        print("  use 'daylog stop' to stop, or 'daylog status' for details")
        return

    if args.bg:
        from .launchd import install
        install()
        return

    config = load_config()

    if args.interval:
        config["settings"]["poll_interval"] = args.interval
    if args.idle:
        config["settings"]["idle_threshold"] = args.idle
    if args.no_urls:
        config["settings"]["track_urls"] = False
    if args.output:
        config["settings"]["log_directory"] = os.path.expanduser(args.output)

    tracker = Tracker(config)
    tracker.start()


def cmd_stop(args):
    from .tracker import stop_tracker
    stop_tracker()


def cmd_status(args):
    from .tracker import is_running
    from .launchd import status as agent_status
    from .config import load_config

    running, pid = is_running()
    agent = agent_status()
    config = load_config()
    log_dir = Path(config["settings"]["log_directory"])
    today_log = log_dir / f"{date.today().isoformat()}.jsonl"

    print(f"daylog status:")
    print(f"  Tracker:     {'running (PID ' + str(pid) + ')' if running else 'stopped'}")
    print(f"  LaunchAgent: {'installed' if agent['installed'] else 'not installed'}")
    print(f"  Log dir:     {log_dir}")

    if today_log.exists():
        size = today_log.stat().st_size
        lines = sum(1 for _ in open(today_log))
        print(f"  Today's log: {today_log.name} ({lines} events, {size:,} bytes)")
    else:
        print(f"  Today's log: none yet")


def cmd_install(args):
    from .launchd import install
    install()


def cmd_uninstall(args):
    from .launchd import uninstall
    uninstall()


def cmd_report(args):
    from .config import load_config
    from .report import generate_report

    config = load_config()
    log_dir = Path(config["settings"]["log_directory"])
    report_date = args.date or date.today().isoformat()
    jsonl_path = log_dir / f"{report_date}.jsonl"

    if not jsonl_path.exists():
        print(f"daylog: no log found for {report_date}")
        print(f"  expected: {jsonl_path}")
        return

    events = []
    with open(jsonl_path) as f:
        for line in f:
            line = line.strip()
            if line:
                events.append(json.loads(line))

    if not events:
        print(f"daylog: empty log for {report_date}")
        return

    # Find start/end times
    activity_events = [e for e in events if e.get("type") == "activity"]
    if activity_events:
        start_time = activity_events[0]["ts"][11:16]
        end_time = activity_events[-1]["ts"][11:16]
    else:
        start_time = "00:00"
        end_time = "23:59"

    report = generate_report(events, report_date, start_time, end_time, config)
    report_path = log_dir / f"{report_date}.md"
    report_path.write_text(report)
    print(f"daylog: report generated at {report_path}")


def cmd_config(args):
    config_path = Path.home() / ".daylog" / "config.yaml"

    if not config_path.exists():
        config_path.parent.mkdir(parents=True, exist_ok=True)
        # Copy default config
        from .config import DEFAULT_CONFIG
        try:
            import yaml
            config_path.write_text(yaml.dump(DEFAULT_CONFIG, default_flow_style=False))
        except ImportError:
            config_path.write_text(json.dumps(DEFAULT_CONFIG, indent=2))
        print(f"daylog: created default config at {config_path}")

    editor = os.environ.get("EDITOR", "nano")
    os.execlp(editor, editor, str(config_path))


def cmd_tail(args):
    from .collectors.active_window import get_active_window
    from .collectors.browser_url import is_browser, get_browser_url
    from .collectors.idle_detector import get_idle_seconds
    from .config import load_config
    from .categorizer import Categorizer

    config = load_config()
    categorizer = Categorizer(config["categories"])
    ignore = set(config["settings"]["ignore_apps"])

    print("daylog tail — live activity feed (Ctrl+C to stop)\n")

    cat_emoji = {"productive": "🟢", "communication": "🟡", "distraction": "🔴", "neutral": "⚪"}
    last_app = ""

    try:
        while True:
            window = get_active_window()
            app = window["app_name"]
            idle = get_idle_seconds()

            if idle > config["settings"]["idle_threshold"]:
                ts = time.strftime("%H:%M:%S")
                print(f"  {ts}  💤 idle ({int(idle)}s)", end="\r")
                time.sleep(2)
                continue

            if app and app not in ignore:
                url = ""
                if config["settings"]["track_urls"] and is_browser(app):
                    url = get_browser_url(app) or ""

                cat = categorizer.categorize(app, url, window["window_title"])
                emoji = cat_emoji.get(cat, "⚪")
                ts = time.strftime("%H:%M:%S")

                title = window["window_title"][:50] if window["window_title"] else ""
                url_str = f" ({url[:50]})" if url else ""

                if app != last_app:
                    print(f"  {ts}  {emoji} {app:20s} {title}{url_str}")
                    last_app = app

            time.sleep(2)
    except KeyboardInterrupt:
        print("\n")


if __name__ == "__main__":
    main()
