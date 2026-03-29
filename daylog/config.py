"""Configuration management for daylog.

Loads config from YAML (if pyyaml installed) or JSON fallback.
User config at ~/.daylog/config.yaml overrides defaults.
"""

import json
import os
from pathlib import Path
from typing import Any

# Default config embedded in code (same as config/default_config.yaml)
DEFAULT_CONFIG: dict[str, Any] = {
    "categories": {
        "productive": {
            "apps": [
                "VS Code", "Visual Studio Code", "Cursor", "Terminal", "iTerm",
                "iTerm2", "Xcode", "IntelliJ IDEA", "PyCharm", "Sublime Text",
                "Notion", "Obsidian", "Bear", "Notes", "Google Docs",
                "Google Sheets", "Microsoft Word", "Microsoft Excel", "Figma",
                "Linear", "Jira", "Asana", "GitHub Desktop", "Postman",
                "TablePlus", "DataGrip", "Docker Desktop", "Warp", "Alacritty",
            ],
            "urls": [
                "github.com", "gitlab.com", "stackoverflow.com", "docs.google.com",
                "notion.so", "figma.com", "linear.app", "vercel.com",
                "cloud.google.com", "console.aws.amazon.com", "claude.ai",
                "chatgpt.com", "perplexity.ai",
            ],
            "window_title_keywords": [
                "Pull Request", "Issue #", "merge",
            ],
        },
        "communication": {
            "apps": [
                "Slack", "Discord", "Messages", "Mail", "Spark", "Superhuman",
                "Zoom", "Google Meet", "Microsoft Teams", "Telegram", "WhatsApp",
                "FaceTime", "Webex",
            ],
            "urls": [
                "mail.google.com", "outlook.live.com", "slack.com",
            ],
        },
        "distraction": {
            "apps": [
                "Music", "Spotify", "Apple Music", "TV", "News",
            ],
            "urls": [
                "youtube.com", "netflix.com", "twitter.com", "x.com",
                "instagram.com", "facebook.com", "reddit.com", "tiktok.com",
                "twitch.tv", "hulu.com", "disneyplus.com", "primevideo.com",
                "threads.net", "bsky.app",
            ],
        },
    },
    "settings": {
        "poll_interval": 2,
        "idle_threshold": 120,
        "summary_interval": 1800,
        "log_directory": "~/Desktop/daylog/",
        "ignore_apps": [
            "loginwindow", "ScreenSaverEngine", "SystemUIServer", "Dock",
            "Finder", "Window Server", "Control Center", "Notification Center",
            "UserNotificationCenter",
        ],
        "track_urls": True,
        "track_system_context": False,
        "deep_work_threshold": 2700,
    },
}


def load_config() -> dict[str, Any]:
    """Load configuration, merging user overrides with defaults.

    Priority: ~/.daylog/config.yaml > defaults
    User config replaces entire keys (arrays are replaced, not merged).
    """
    config = _deep_copy(DEFAULT_CONFIG)

    user_config_path = Path.home() / ".daylog" / "config.yaml"
    if user_config_path.exists():
        user_config = _load_file(user_config_path)
        if user_config:
            _deep_merge(config, user_config)

    # Expand ~ in log directory
    log_dir = config.get("settings", {}).get("log_directory", "~/Desktop/daylog/")
    config["settings"]["log_directory"] = os.path.expanduser(log_dir)

    return config


def _load_file(path: Path) -> dict | None:
    """Load a YAML or JSON config file."""
    text = path.read_text()

    # Try YAML first (if pyyaml installed)
    try:
        import yaml
        return yaml.safe_load(text)
    except ImportError:
        pass

    # Fallback to JSON
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return None


def _deep_merge(base: dict, override: dict):
    """Merge override into base. Arrays are replaced, dicts are recursed."""
    for key, value in override.items():
        if key in base and isinstance(base[key], dict) and isinstance(value, dict):
            _deep_merge(base[key], value)
        else:
            base[key] = value


def _deep_copy(d: dict) -> dict:
    """Simple deep copy for nested dicts/lists (no external deps)."""
    return json.loads(json.dumps(d))
