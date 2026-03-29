"""Activity categorization engine.

Categorizes each activity snapshot into: productive, communication,
distraction, or neutral. Uses configurable rules based on app name,
URL domain, and window title keywords.
"""

from typing import Optional

from .collectors.browser_url import extract_domain


class Categorizer:
    """Categorize activities based on config rules.

    Categories: productive, communication, distraction, neutral.
    Matching priority: URL > window title keyword > app name.
    """

    def __init__(self, categories_config: dict):
        self._app_map: dict[str, str] = {}
        self._url_map: dict[str, str] = {}
        self._keywords: list[tuple[str, str]] = []

        for category, rules in categories_config.items():
            for app in rules.get("apps", []):
                self._app_map[app.lower()] = category
            for url in rules.get("urls", []):
                self._url_map[url.lower()] = category
            for kw in rules.get("window_title_keywords", []):
                self._keywords.append((kw.lower(), category))

    def categorize(self, app_name: str, url: str = "",
                   window_title: str = "") -> str:
        """Categorize an activity.

        Args:
            app_name: Name of the active application
            url: URL if in a browser (empty string otherwise)
            window_title: Window title text

        Returns:
            One of: "productive", "communication", "distraction", "neutral"
        """
        # Priority 1: URL domain match
        if url:
            domain = extract_domain(url)
            if domain:
                for url_pattern, category in self._url_map.items():
                    if url_pattern in domain:
                        return category

        # Priority 2: Window title keyword match
        if window_title:
            title_lower = window_title.lower()
            for keyword, category in self._keywords:
                if keyword in title_lower:
                    return category

        # Priority 3: App name match
        if app_name:
            app_lower = app_name.lower()
            for known_app, category in self._app_map.items():
                if known_app == app_lower:
                    return category

        return "neutral"
