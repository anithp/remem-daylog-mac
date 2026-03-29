"""Data collectors for macOS system information.

All collectors use native macOS commands (osascript, ioreg) — no external
dependencies required. Each collector has a timeout and graceful error handling.
"""
