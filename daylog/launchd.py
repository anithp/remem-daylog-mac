"""macOS LaunchAgent management for auto-start on login.

Creates/removes a LaunchAgent plist that starts daylog automatically
when the user logs in. The agent keeps alive (restarts on crash).
"""

import os
import subprocess
import sys
from pathlib import Path

PLIST_NAME = "com.daylog.tracker"
PLIST_PATH = Path.home() / "Library" / "LaunchAgents" / f"{PLIST_NAME}.plist"

PLIST_TEMPLATE = """<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>{label}</string>
    <key>ProgramArguments</key>
    <array>
        <string>{python}</string>
        <string>-m</string>
        <string>daylog</string>
        <string>start</string>
    </array>
    <key>RunAtLoad</key>
    <true/>
    <key>KeepAlive</key>
    <true/>
    <key>WorkingDirectory</key>
    <string>{home}</string>
    <key>StandardOutPath</key>
    <string>/tmp/daylog.log</string>
    <key>StandardErrorPath</key>
    <string>/tmp/daylog.log</string>
</dict>
</plist>
"""


def install():
    """Install the LaunchAgent for auto-start on login."""
    # Ensure LaunchAgents directory exists
    PLIST_PATH.parent.mkdir(parents=True, exist_ok=True)

    python_path = sys.executable
    home = str(Path.home())

    plist_content = PLIST_TEMPLATE.format(
        label=PLIST_NAME,
        python=python_path,
        home=home,
    )

    PLIST_PATH.write_text(plist_content)

    # Load the agent
    result = subprocess.run(
        ["launchctl", "load", str(PLIST_PATH)],
        capture_output=True,
        text=True,
    )

    if result.returncode == 0:
        print(f"daylog: LaunchAgent installed at {PLIST_PATH}")
        print("daylog: will auto-start on login and restart on crash")
    else:
        # Try bootout/bootstrap for newer macOS
        uid = os.getuid()
        subprocess.run(
            ["launchctl", "bootstrap", f"gui/{uid}", str(PLIST_PATH)],
            capture_output=True,
        )
        print(f"daylog: LaunchAgent installed at {PLIST_PATH}")


def uninstall():
    """Remove the LaunchAgent."""
    if not PLIST_PATH.exists():
        print("daylog: LaunchAgent not installed")
        return

    # Unload
    subprocess.run(
        ["launchctl", "unload", str(PLIST_PATH)],
        capture_output=True,
    )

    # Also try bootout for newer macOS
    uid = os.getuid()
    subprocess.run(
        ["launchctl", "bootout", f"gui/{uid}/{PLIST_NAME}"],
        capture_output=True,
    )

    PLIST_PATH.unlink(missing_ok=True)
    print("daylog: LaunchAgent uninstalled")


def status() -> dict:
    """Check if the LaunchAgent is installed and running."""
    installed = PLIST_PATH.exists()

    running = False
    pid = None
    if installed:
        result = subprocess.run(
            ["launchctl", "list", PLIST_NAME],
            capture_output=True,
            text=True,
        )
        if result.returncode == 0:
            running = True
            # Parse PID from output
            for line in result.stdout.splitlines():
                parts = line.split()
                if len(parts) >= 1 and parts[0].isdigit():
                    pid = int(parts[0])

    return {
        "installed": installed,
        "running": running,
        "pid": pid,
        "plist_path": str(PLIST_PATH),
    }
