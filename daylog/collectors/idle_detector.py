"""Idle time detection via ioreg.

Uses macOS IOKit HIDIdleTime to detect how long since last user input
(keyboard, mouse, trackpad). No external dependencies.
"""

import subprocess
import re
from typing import Optional


def get_idle_seconds() -> float:
    """Get the number of seconds since last user input.

    Uses: ioreg -c IOHIDSystem | grep HIDIdleTime
    The value is in nanoseconds, we convert to seconds.

    Returns 0.0 on any error.
    """
    try:
        result = subprocess.run(
            ["ioreg", "-c", "IOHIDSystem", "-d", "4"],
            capture_output=True,
            text=True,
            timeout=3.0,
        )
        if result.returncode != 0:
            return 0.0

        # Find HIDIdleTime in the output
        for line in result.stdout.splitlines():
            if "HIDIdleTime" in line:
                # Extract the numeric value
                match = re.search(r'=\s*(\d+)', line)
                if match:
                    nanoseconds = int(match.group(1))
                    return nanoseconds / 1_000_000_000
        return 0.0
    except (subprocess.TimeoutExpired, FileNotFoundError, OSError, ValueError):
        return 0.0
