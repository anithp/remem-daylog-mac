#!/bin/bash
# Install daylog — macOS activity tracker
set -e

echo ""
echo "  daylog installer"
echo "  ─────────────────"
echo ""

# Check macOS
if [[ "$(uname)" != "Darwin" ]]; then
    echo "  Error: daylog only works on macOS."
    exit 1
fi

# Check Python
if ! command -v python3 &> /dev/null; then
    echo "  Error: python3 not found."
    exit 1
fi

# Install
echo "  Installing daylog..."
pip3 install -e . --break-system-packages -q 2>/dev/null || pip3 install -e . -q

# Create directories
mkdir -p ~/Desktop/daylog
mkdir -p ~/.daylog

# Copy default config if not exists
if [ ! -f ~/.daylog/config.yaml ]; then
    cp config/default_config.yaml ~/.daylog/config.yaml
    echo "  Created config at ~/.daylog/config.yaml"
fi

echo ""
echo "  daylog installed!"
echo ""
echo "  REQUIRED: Grant Accessibility permission to your terminal:"
echo "    System Settings -> Privacy & Security -> Accessibility"
echo "    Add: Terminal (or iTerm, Warp, etc.)"
echo ""
echo "  Commands:"
echo "    daylog start        Start tracking (foreground)"
echo "    daylog start --bg   Start tracking (background, auto-start on login)"
echo "    daylog stop         Stop and generate report"
echo "    daylog status       Check if running"
echo "    daylog tail         Live activity feed"
echo "    daylog report       Generate report from today's data"
echo "    daylog install      Auto-start on login"
echo "    daylog config       Edit configuration"
echo ""
echo "  Reports saved to: ~/Desktop/daylog/"
echo ""
