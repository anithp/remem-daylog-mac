# daylog

**Lightweight macOS activity tracker. Feed daily reports to Claude/ChatGPT for AI-powered productivity analysis.**

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE) ![macOS](https://img.shields.io/badge/platform-macOS-lightgrey) ![Python 3.9+](https://img.shields.io/badge/python-3.9+-green)

---

- Tracks active app, window title, and browser URL every 2 seconds
- Detects idle time, deep work blocks, and context switching patterns
- Generates structured daily reports (Markdown + JSONL)
- Designed to be fed to Claude/ChatGPT for AI productivity analysis
- 100% local. Zero telemetry. No cloud. No external dependencies.

## Quick Start

```bash
git clone https://github.com/anithp/remem-daylog-mac.git
cd remem-daylog-mac
./setup.sh
daylog start
```

> **Required**: Grant Accessibility permission to your terminal app.
> System Settings → Privacy & Security → Accessibility → add Terminal/iTerm/Warp.

## Sample Report

```
# DayLog — 2026-03-30 (Monday)

## TL;DR
Spent 7.2h active, primarily in VS Code (2.4 hours). Productivity score: 72/100.
3 deep work blocks, longest 67 min in VS Code.

## Overview
| Metric | Value |
|--------|-------|
| Active time | 7.2 hours |
| App switches | 247 |
| Deep work blocks | 3 (longest: 67 min in VS Code) |

## Productivity Score: 72/100

## Category Breakdown
🟢 Productive: 58.2% (4.2 hours)
🟡 Communication: 22.1% (1.6 hours)
🔴 Distraction: 8.4% (0.6 hours)
```

## Commands

```bash
daylog start           # Start tracking (foreground, Ctrl+C to stop)
daylog start --bg      # Start via LaunchAgent (background)
daylog stop            # Stop tracking + generate report
daylog status          # Is it running? Today's log size?
daylog tail            # Live feed of current activity
daylog report          # Generate report from today's raw log
daylog report --date 2026-03-28   # Report for a specific date
daylog install         # Auto-start on login (LaunchAgent)
daylog uninstall       # Remove auto-start
daylog config          # Open config in $EDITOR
```

### Options

```bash
daylog start --interval 5     # Poll every 5 seconds instead of 2
daylog start --idle 300       # 5 minute idle threshold
daylog start --no-urls        # Don't track browser URLs
daylog start --output ~/logs  # Custom output directory
```

## How It Works

daylog uses **only macOS native commands** — no external dependencies:

| Data | Method |
|------|--------|
| Active app + window title | AppleScript via `osascript` (System Events) |
| Browser URL | AppleScript per browser (Chrome, Safari, Arc, Brave, Edge) |
| Idle time | `ioreg -c IOHIDSystem` (HIDIdleTime in nanoseconds) |
| WiFi network | `networksetup -getairportnetwork en0` |
| Battery level | `pmset -g batt` |

Every poll (default 2s), daylog records the active app, window title, URL (if browser), and categorizes it. Events are written to a JSONL file in real-time. When you stop, a full Markdown report is generated.

### What Gets Tracked

- **App name** and window title
- **Browser URLs** (Chrome, Safari, Arc, Brave, Edge; Firefox best-effort)
- **Category**: productive / communication / distraction / neutral
- **Idle periods**: when they start, when they end, duration
- **App switches**: every time you change apps
- **Deep work blocks**: 45+ minutes in a single productive app

### What Doesn't Get Tracked

- Keystrokes or screen content
- File contents
- Clipboard data
- Audio or video

## Feeding to Claude/ChatGPT

### Option 1: Claude Project (Recommended)

1. Create a new Claude Project at [claude.ai](https://claude.ai)
2. Set the system prompt from `claude-project/system-prompt.md`
3. Each day, paste your `~/Desktop/daylog/YYYY-MM-DD.md` into the conversation
4. Claude will analyze your productivity and give specific recommendations

### Option 2: Quick Analysis

Copy your daily report and paste it into any LLM with:

> "Analyze this activity log. What was my most productive period? Where did I lose focus? Give me one specific recommendation for tomorrow."

### Option 3: Weekly Review

On weekends, paste all the week's `.md` files and use the prompt from `claude-project/weekly-review-prompt.md`.

## Configuration

Edit `~/.daylog/config.yaml` (or run `daylog config`):

```yaml
categories:
  productive:
    apps:
      - VS Code
      - Cursor
      - Terminal
    urls:
      - github.com
      - claude.ai
  distraction:
    urls:
      - youtube.com
      - twitter.com

settings:
  poll_interval: 2
  idle_threshold: 120
  log_directory: ~/Desktop/daylog/
  deep_work_threshold: 2700  # 45 minutes
```

See `config/example_config.yaml` for all options with comments.

## Privacy

- **All data stays on your machine.** Logs are saved to `~/Desktop/daylog/`.
- **No telemetry.** No analytics. No network requests. No cloud.
- **No keylogging.** Only tracks app names, window titles, and URLs.
- **You choose** what to share with an LLM — copy-paste only what you want.

## Auto-Start on Login

```bash
daylog install    # Creates LaunchAgent, starts on every login
daylog uninstall  # Removes it
```

The LaunchAgent restarts daylog if it crashes. Logs go to `/tmp/daylog.log`.

## Permissions

daylog needs **Accessibility** permission to read window titles:

1. Open **System Settings** → **Privacy & Security** → **Accessibility**
2. Click the `+` button
3. Add your terminal app (Terminal, iTerm2, Warp, Alacritty, etc.)
4. If running via LaunchAgent, also add Python (`/usr/bin/python3` or your Python path)

Without this permission, daylog can only see app names, not window titles or browser URLs.

## Output Files

```
~/Desktop/daylog/
├── 2026-03-28.md      # Human-readable report (optimized for LLMs)
├── 2026-03-28.jsonl   # Raw event stream
├── 2026-03-29.md
├── 2026-03-29.jsonl
└── ...
```

## FAQ

**Q: daylog can't see window titles / all titles are blank**
A: Grant Accessibility permission (see Permissions above).

**Q: Browser URLs aren't being tracked**
A: Make sure `track_urls: true` in config. Firefox has limited support.

**Q: It uses too much CPU**
A: Increase `poll_interval` to 5 or 10 seconds in config.

**Q: Can I track on Linux/Windows?**
A: Not yet. daylog uses macOS-specific APIs (AppleScript, ioreg).

**Q: Is the JSONL file getting huge?**
A: At 2-second polls, expect ~2MB per 8-hour day. That's ~60MB/month.

## Contributing

PRs welcome. Keep it simple — no external dependencies for core functionality.

```bash
git clone https://github.com/anithp/remem-daylog-mac.git
cd remem-daylog-mac
pip3 install -e .
daylog start  # test it
```

## License

MIT. See [LICENSE](LICENSE).
