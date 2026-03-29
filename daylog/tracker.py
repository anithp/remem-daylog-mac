"""Core tracking engine.

The main loop that polls the system every N seconds, records activity,
detects idle periods, tracks app switches, and writes events to the
JSONL log. Handles clean shutdown, date rollover, and PID management.
"""

import json
import os
import signal
import sys
import time
from datetime import datetime, date
from pathlib import Path
from typing import Optional

from .collectors.active_window import get_active_window
from .collectors.browser_url import is_browser, get_browser_url
from .collectors.idle_detector import get_idle_seconds
from .collectors.system_info import get_wifi_network, get_battery_level, get_display_count
from .categorizer import Categorizer
from .config import load_config
from .report import generate_report

PID_FILE = "/tmp/daylog.pid"


class ActivityEvent:
    """A single activity snapshot."""

    __slots__ = ("timestamp", "app_name", "window_title", "bundle_id",
                 "url", "category", "domain")

    def __init__(self, timestamp: str, app_name: str, window_title: str,
                 bundle_id: str, url: str, category: str):
        self.timestamp = timestamp
        self.app_name = app_name
        self.window_title = window_title
        self.bundle_id = bundle_id
        self.url = url
        self.category = category
        self.domain = ""

    def to_dict(self) -> dict:
        d = {
            "ts": self.timestamp,
            "type": "activity",
            "app": self.app_name,
            "title": self.window_title,
            "bundle_id": self.bundle_id,
            "category": self.category,
        }
        if self.url:
            d["url"] = self.url
        return d


class Tracker:
    """The main tracking engine.

    Polls the system at configured intervals, records activities,
    detects idle periods, and writes events to JSONL.
    """

    def __init__(self, config: Optional[dict] = None):
        self.config = config or load_config()
        self.settings = self.config["settings"]
        self.categorizer = Categorizer(self.config["categories"])

        self.poll_interval: int = self.settings["poll_interval"]
        self.idle_threshold: int = self.settings["idle_threshold"]
        self.log_dir = Path(self.settings["log_directory"])
        self.ignore_apps: set[str] = set(self.settings["ignore_apps"])
        self.track_urls: bool = self.settings["track_urls"]
        self.track_system: bool = self.settings["track_system_context"]
        self.deep_work_threshold: int = self.settings["deep_work_threshold"]
        self.summary_interval: int = self.settings["summary_interval"]

        # State
        self.events: list[dict] = []
        self.running = False
        self.current_date: Optional[date] = None
        self.log_file: Optional[Path] = None
        self.start_time: Optional[str] = None

        # Tracking state
        self.last_app: str = ""
        self.app_switches: int = 0
        self.is_idle: bool = False
        self.idle_start: Optional[float] = None
        self.last_system_check: float = 0

        # Deep work tracking
        self.current_focus_app: str = ""
        self.focus_start: float = 0

    def start(self):
        """Start the tracking loop. Blocks until stopped."""
        self._write_pid()
        self._setup_signals()

        self.running = True
        self.current_date = date.today()
        self.start_time = datetime.now().strftime("%H:%M")
        self._open_log()

        print(f"daylog: tracking started at {self.start_time}")
        print(f"daylog: logging to {self.log_dir}")
        print(f"daylog: press Ctrl+C to stop and generate report")

        try:
            while self.running:
                self._poll()
                time.sleep(self.poll_interval)
        except KeyboardInterrupt:
            pass
        finally:
            self.stop()

    def stop(self):
        """Stop tracking and generate the report."""
        if not self.running and not self.events:
            return

        self.running = False
        end_time = datetime.now().strftime("%H:%M")
        print(f"\ndaylog: stopped at {end_time}")

        # Close idle if still idle
        if self.is_idle:
            self._end_idle()

        # Generate report
        if self.events:
            report_path = self.log_dir / f"{self.current_date.isoformat()}.md"
            jsonl_path = self.log_dir / f"{self.current_date.isoformat()}.jsonl"

            print(f"daylog: generating report...")
            report = generate_report(
                events=self.events,
                date_str=self.current_date.isoformat(),
                start_time=self.start_time or "00:00",
                end_time=end_time,
                config=self.config,
            )

            report_path.write_text(report)
            print(f"daylog: report saved to {report_path}")
            print(f"daylog: raw events at {jsonl_path}")
        else:
            print("daylog: no events recorded")

        self._remove_pid()

    def _poll(self):
        """Single poll iteration."""
        now = datetime.now()
        ts = now.isoformat(timespec="seconds")

        # Date rollover check
        today = now.date()
        if today != self.current_date:
            self._date_rollover(today)

        # Check idle
        idle_secs = get_idle_seconds()
        if idle_secs >= self.idle_threshold:
            if not self.is_idle:
                self._start_idle(ts)
            return  # Don't record activity while idle
        elif self.is_idle:
            self._end_idle()

        # Get active window
        window = get_active_window()
        app_name = window["app_name"]

        if not app_name or app_name in self.ignore_apps:
            return

        # Get URL if it's a browser
        url = ""
        if self.track_urls and is_browser(app_name):
            url = get_browser_url(app_name) or ""

        # Categorize
        category = self.categorizer.categorize(
            app_name, url, window["window_title"],
        )

        # Track app switches
        if app_name != self.last_app:
            if self.last_app:
                self.app_switches += 1
            self.last_app = app_name

        # Deep work focus tracking
        if app_name != self.current_focus_app:
            self.current_focus_app = app_name
            self.focus_start = time.time()

        # Record event
        event = {
            "ts": ts,
            "type": "activity",
            "app": app_name,
            "title": window["window_title"],
            "bundle_id": window["bundle_id"],
            "url": url,
            "category": category,
        }
        self.events.append(event)
        self._write_event(event)

        # System context (every 5 minutes)
        if self.track_system and (time.time() - self.last_system_check) > 300:
            self._record_system_context(ts)
            self.last_system_check = time.time()

    def _start_idle(self, ts: str):
        """Mark the start of an idle period."""
        self.is_idle = True
        self.idle_start = time.time()
        event = {"ts": ts, "type": "idle_start"}
        self.events.append(event)
        self._write_event(event)

    def _end_idle(self):
        """Mark the end of an idle period."""
        if self.idle_start:
            idle_duration = time.time() - self.idle_start
            ts = datetime.now().isoformat(timespec="seconds")
            event = {
                "ts": ts,
                "type": "idle_end",
                "idle_seconds": round(idle_duration),
            }
            self.events.append(event)
            self._write_event(event)
        self.is_idle = False
        self.idle_start = None

    def _record_system_context(self, ts: str):
        """Record system context (WiFi, battery, displays)."""
        event = {"ts": ts, "type": "system"}

        wifi = get_wifi_network()
        if wifi:
            event["wifi"] = wifi

        battery = get_battery_level()
        if battery is not None:
            event["battery"] = battery

        event["displays"] = get_display_count()
        self.events.append(event)
        self._write_event(event)

    def _date_rollover(self, new_date: date):
        """Handle midnight rollover: close current day, start new one."""
        end_time = "23:59"
        if self.events:
            report = generate_report(
                events=self.events,
                date_str=self.current_date.isoformat(),
                start_time=self.start_time or "00:00",
                end_time=end_time,
                config=self.config,
            )
            report_path = self.log_dir / f"{self.current_date.isoformat()}.md"
            report_path.write_text(report)

        self.current_date = new_date
        self.events = []
        self.start_time = "00:00"
        self.app_switches = 0
        self._open_log()

    def _open_log(self):
        """Open/create the JSONL log file for the current date."""
        self.log_dir.mkdir(parents=True, exist_ok=True)
        self.log_file = self.log_dir / f"{self.current_date.isoformat()}.jsonl"

    def _write_event(self, event: dict):
        """Append an event to the JSONL log file."""
        if self.log_file:
            with open(self.log_file, "a") as f:
                f.write(json.dumps(event) + "\n")

    def _write_pid(self):
        """Write PID file for background management."""
        with open(PID_FILE, "w") as f:
            f.write(str(os.getpid()))

    def _remove_pid(self):
        """Remove PID file."""
        try:
            os.remove(PID_FILE)
        except OSError:
            pass

    def _setup_signals(self):
        """Register signal handlers for clean shutdown."""
        signal.signal(signal.SIGTERM, self._handle_signal)
        signal.signal(signal.SIGINT, self._handle_signal)

    def _handle_signal(self, signum, frame):
        """Handle SIGTERM/SIGINT for clean shutdown."""
        self.running = False


def is_running() -> tuple[bool, Optional[int]]:
    """Check if daylog is currently running. Returns (running, pid)."""
    try:
        pid = int(Path(PID_FILE).read_text().strip())
        # Check if process exists
        os.kill(pid, 0)
        return True, pid
    except (FileNotFoundError, ValueError, ProcessLookupError, PermissionError):
        return False, None


def stop_tracker():
    """Send SIGTERM to a running tracker."""
    running, pid = is_running()
    if running and pid:
        os.kill(pid, signal.SIGTERM)
        print(f"daylog: sent stop signal to PID {pid}")
        # Wait briefly for clean shutdown
        for _ in range(10):
            time.sleep(0.5)
            try:
                os.kill(pid, 0)
            except ProcessLookupError:
                print("daylog: stopped")
                return
        print("daylog: process still running (may need force kill)")
    else:
        print("daylog: not running")
