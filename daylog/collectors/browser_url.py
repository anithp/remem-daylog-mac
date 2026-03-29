"""Browser URL extraction via AppleScript.

Supports: Chrome, Safari, Arc, Brave, Edge.
Firefox: best-effort (limited AppleScript support).

Each browser has its own AppleScript syntax for getting the active tab URL.
"""

import subprocess
from typing import Optional


# Map of browser names to their AppleScript URL extraction commands
_BROWSER_SCRIPTS: dict[str, str] = {
    "Google Chrome": '''
        tell application "Google Chrome"
            get URL of active tab of front window
        end tell
    ''',
    "Google Chrome Canary": '''
        tell application "Google Chrome Canary"
            get URL of active tab of front window
        end tell
    ''',
    "Safari": '''
        tell application "Safari"
            get URL of front document
        end tell
    ''',
    "Arc": '''
        tell application "Arc"
            get URL of active tab of front window
        end tell
    ''',
    "Brave Browser": '''
        tell application "Brave Browser"
            get URL of active tab of front window
        end tell
    ''',
    "Microsoft Edge": '''
        tell application "Microsoft Edge"
            get URL of active tab of front window
        end tell
    ''',
    "Vivaldi": '''
        tell application "Vivaldi"
            get URL of active tab of front window
        end tell
    ''',
}

# Firefox doesn't support tab URL via AppleScript reliably.
# We extract the window title instead, which often contains the URL or page title.
_FIREFOX_NAMES = {"Firefox", "Firefox Developer Edition", "Firefox Nightly"}

# All browser names we recognize
BROWSER_NAMES: set[str] = set(_BROWSER_SCRIPTS.keys()) | _FIREFOX_NAMES


def is_browser(app_name: str) -> bool:
    """Check if an app name is a known browser."""
    return app_name in BROWSER_NAMES


def get_browser_url(app_name: str) -> Optional[str]:
    """Get the URL of the active tab in the given browser.

    Returns None if the browser isn't supported or the URL can't be extracted.
    Firefox returns None (URL is in the window title instead).
    """
    if app_name in _FIREFOX_NAMES:
        return None  # Firefox URL is best-effort via window title

    script = _BROWSER_SCRIPTS.get(app_name)
    if not script:
        return None

    try:
        result = subprocess.run(
            ["osascript", "-e", script],
            capture_output=True,
            text=True,
            timeout=3.0,
        )
        if result.returncode == 0:
            url = result.stdout.strip()
            if url and url.startswith(("http://", "https://", "file://")):
                return url
        return None
    except (subprocess.TimeoutExpired, FileNotFoundError, OSError):
        return None


def extract_domain(url: str) -> str:
    """Extract the domain from a URL. No external dependencies."""
    if not url:
        return ""
    # Simple domain extraction without urllib
    url = url.split("://", 1)[-1]  # Remove scheme
    domain = url.split("/", 1)[0]  # Remove path
    domain = domain.split("?", 1)[0]  # Remove query
    domain = domain.split(":")[0]  # Remove port
    # Remove www.
    if domain.startswith("www."):
        domain = domain[4:]
    return domain
