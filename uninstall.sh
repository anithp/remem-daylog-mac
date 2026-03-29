#!/bin/bash
# Uninstall daylog
echo ""
echo "  Uninstalling daylog..."

# Stop and remove LaunchAgent
daylog uninstall 2>/dev/null
daylog stop 2>/dev/null

# Remove package
pip3 uninstall daylog -y 2>/dev/null

# Remove install dir (if cloned)
rm -rf ~/.daylog-install 2>/dev/null

# Remove PID file
rm -f /tmp/daylog.pid /tmp/daylog.log 2>/dev/null

echo ""
echo "  daylog uninstalled."
echo "  Your logs in ~/Desktop/daylog/ are preserved."
echo "  Your config at ~/.daylog/config.yaml is preserved."
echo ""
