"""Open-in-browser tool — open a link in the user's own web browser.

The ``browser_*`` tools drive a headless Playwright browser that the user never
sees.  This tool does the opposite: it hands a URL to the user's default
browser so that requests such as "play lofi on YouTube" or "open my calendar"
open a real, visible tab.

Only ``http``/``https`` links are accepted.  On Windows, ``webbrowser.open``
falls back to ``os.startfile``, which would happily launch a local program, so
any other scheme (``file:``, ``javascript:``, a bare path, ...) is refused.
"""

from __future__ import annotations

import webbrowser
from typing import Any, Optional
from urllib.parse import quote_plus, urlsplit

from openjarvis.core.registry import ToolRegistry
from openjarvis.core.types import ToolResult
from openjarvis.tools._stubs import BaseTool, ToolSpec

_TOOL_NAME = "open_in_browser"
_MAX_URL_LENGTH = 2048
_ALLOWED_SCHEMES = ("http", "https")

_SEARCH_URLS = {
    "youtube": "https://www.youtube.com/results?search_query={q}",
    "google": "https://www.google.com/search?q={q}",
}


def _validate_url(url: str) -> Optional[str]:
    """Return an error message if *url* is not safe to open, else ``None``."""
    if len(url) > _MAX_URL_LENGTH:
        return f"URL is too long (max {_MAX_URL_LENGTH} characters)."
    if any(ch.isspace() or ord(ch) < 32 for ch in url):
        return "URL must not contain spaces or control characters."
    try:
        parts = urlsplit(url)
    except ValueError:
        return "URL could not be parsed."
    if parts.scheme.lower() not in _ALLOWED_SCHEMES:
        return "Only full http:// or https:// links can be opened."
    if not parts.hostname:
        return "URL has no host name."
    if parts.username is not None or parts.password is not None:
        return "URLs with embedded credentials are not allowed."
    return None


def _build_search_url(site: str, query: str) -> str:
    return _SEARCH_URLS[site].format(q=quote_plus(query))


@ToolRegistry.register("open_in_browser")
class OpenInBrowserTool(BaseTool):
    """Open a link, or a YouTube/Google search, in the user's default browser."""

    tool_id = _TOOL_NAME

    @property
    def spec(self) -> ToolSpec:
        return ToolSpec(
            name=_TOOL_NAME,
            description=(
                "Open a web page in the user's own web browser so they can see"
                " it (for example to watch a video or read a page). Give either"
                " 'url' (a full link starting with https://) or 'query' with an"
                " optional 'site' ('youtube' or 'google') to open search"
                " results. This opens a visible browser tab; it does not read"
                " the page back."
            ),
            parameters={
                "type": "object",
                "properties": {
                    "url": {
                        "type": "string",
                        "description": (
                            "Full link to open, including https:// "
                            "(e.g. 'https://www.youtube.com/watch?v=abc')."
                        ),
                    },
                    "query": {
                        "type": "string",
                        "description": (
                            "Search text to open results for, used when no url is"
                            " given."
                        ),
                    },
                    "site": {
                        "type": "string",
                        "enum": sorted(_SEARCH_URLS),
                        "description": (
                            "Which site to search with 'query'. Defaults to google."
                        ),
                    },
                },
            },
            category="browser",
            required_capabilities=["network:fetch"],
        )

    def execute(self, **params: Any) -> ToolResult:
        url = (params.get("url") or "").strip()
        query = (params.get("query") or "").strip()

        if not url and not query:
            return self._error("Provide either 'url' or 'query'.")

        if not url:
            site = (params.get("site") or "google").strip().lower()
            if site not in _SEARCH_URLS:
                return self._error(
                    f"Unknown site '{site}'. Use one of: "
                    f"{', '.join(sorted(_SEARCH_URLS))}."
                )
            url = _build_search_url(site, query)

        problem = _validate_url(url)
        if problem:
            return self._error(problem)

        try:
            opened = webbrowser.open(url, new=2)
        except webbrowser.Error as exc:
            return self._error(f"Could not open a browser: {exc}")

        if not opened:
            return self._error(
                "No web browser could be opened on this machine"
                " (is a desktop browser available?)."
            )
        return ToolResult(
            tool_name=_TOOL_NAME,
            content=f"Opened in your browser: {url}",
            success=True,
        )

    @staticmethod
    def _error(message: str) -> ToolResult:
        return ToolResult(
            tool_name=_TOOL_NAME,
            content=f"Error: {message}",
            success=False,
        )


__all__ = ["OpenInBrowserTool"]
