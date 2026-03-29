"""Active window detection via AppleScript.

Uses osascript to query the frontmost application and its window title.
Handles apps that don't support window title queries gracefully.
"""

import subprocess
from typing import Optional


def get_active_window() -> dict:
    """Get the currently active application and window title.

    Returns:
        dict with keys: app_name, window_title, bundle_id
        Returns empty strings for fields that can't be determined.
    """
    app_name = _get_frontmost_app()
    bundle_id = _get_bundle_id(app_name) if app_name else ""
    window_title = _get_window_title(app_name) if app_name else ""

    return {
        "app_name": app_name or "",
        "window_title": window_title or "",
        "bundle_id": bundle_id or "",
    }


def _get_frontmost_app() -> Optional[str]:
    """Get the name of the frontmost application."""
    script = 'tell application "System Events" to get name of first application process whose frontmost is true'
    return _run_osascript(script)


def _get_bundle_id(app_name: str) -> Optional[str]:
    """Get the bundle identifier of an application."""
    script = f'id of application "{app_name}"'
    return _run_osascript(script)


def _get_window_title(app_name: str) -> Optional[str]:
    """Get the title of the frontmost window of an application.

    Not all apps support this — some return empty or raise errors.
    We handle both gracefully.
    """
    script = f'''
    tell application "System Events"
        tell process "{app_name}"
            try
                get name of front window
            on error
                return ""
            end try
        end tell
    end tell
    '''
    return _run_osascript(script)


def _run_osascript(script: str, timeout: float = 3.0) -> Optional[str]:
    """Execute an AppleScript and return the result.

    Returns None on any error (timeout, permission denied, etc.).
    """
    try:
        result = subprocess.run(
            ["osascript", "-e", script],
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        if result.returncode == 0:
            return result.stdout.strip()
        return None
    except (subprocess.TimeoutExpired, FileNotFoundError, OSError):
        return None
