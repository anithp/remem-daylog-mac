"""System context collectors: WiFi, battery, display count.

Optional context signals that help distinguish work vs home vs cafe,
and on-power vs battery-saver mode.
"""

import subprocess
import re
from typing import Optional


def get_wifi_network() -> Optional[str]:
    """Get the current WiFi network name (SSID).

    Uses the networksetup command (no external dependencies).
    Returns None if not connected to WiFi.
    """
    try:
        # macOS 14+ uses 'networksetup'
        result = subprocess.run(
            ["networksetup", "-getairportnetwork", "en0"],
            capture_output=True,
            text=True,
            timeout=3.0,
        )
        if result.returncode == 0:
            output = result.stdout.strip()
            # Output format: "Current Wi-Fi Network: NetworkName"
            if ":" in output and "not associated" not in output.lower():
                return output.split(":", 1)[1].strip()
        return None
    except (subprocess.TimeoutExpired, FileNotFoundError, OSError):
        return None


def get_battery_level() -> Optional[int]:
    """Get the current battery percentage.

    Returns None on desktops (no battery) or on error.
    """
    try:
        result = subprocess.run(
            ["pmset", "-g", "batt"],
            capture_output=True,
            text=True,
            timeout=3.0,
        )
        if result.returncode == 0:
            match = re.search(r'(\d+)%', result.stdout)
            if match:
                return int(match.group(1))
        return None
    except (subprocess.TimeoutExpired, FileNotFoundError, OSError):
        return None


def get_display_count() -> int:
    """Get the number of connected displays.

    Uses system_profiler (slow-ish, ~1s). Default to 1 on error.
    """
    try:
        result = subprocess.run(
            ["system_profiler", "SPDisplaysDataType"],
            capture_output=True,
            text=True,
            timeout=5.0,
        )
        if result.returncode == 0:
            # Count occurrences of "Resolution:" which appears once per display
            count = result.stdout.count("Resolution:")
            return max(count, 1)
        return 1
    except (subprocess.TimeoutExpired, FileNotFoundError, OSError):
        return 1
