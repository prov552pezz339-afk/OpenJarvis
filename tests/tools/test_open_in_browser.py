"""Tests for the open_in_browser tool."""

from __future__ import annotations

import importlib
import webbrowser
from unittest import mock

import pytest

from openjarvis.core.registry import ToolRegistry
from openjarvis.security.capabilities import DEFAULT_TOOL_CAPABILITIES
from openjarvis.tools.open_in_browser import OpenInBrowserTool

_OPEN = "openjarvis.tools.open_in_browser.webbrowser.open"


@pytest.fixture()
def tool() -> OpenInBrowserTool:
    return OpenInBrowserTool()


def test_registered_with_matching_capabilities():
    import openjarvis.tools.open_in_browser as module

    # The test suite clears the registries between tests, so re-import first.
    module = importlib.reload(module)
    assert ToolRegistry.get("open_in_browser") is module.OpenInBrowserTool
    tool = module.OpenInBrowserTool()
    assert tool.spec.name == "open_in_browser"
    assert tool.spec.required_capabilities == ["network:fetch"]
    assert DEFAULT_TOOL_CAPABILITIES["open_in_browser"] == ["network:fetch"]


def test_opens_https_url(tool):
    url = "https://www.youtube.com/watch?v=abc123"
    with mock.patch(_OPEN, return_value=True) as opener:
        result = tool.execute(url=url)
    assert result.success
    opener.assert_called_once_with(url, new=2)
    assert url in result.content


def test_opens_http_url(tool):
    with mock.patch(_OPEN, return_value=True) as opener:
        result = tool.execute(url="http://example.com/page")
    assert result.success
    opener.assert_called_once()


def test_youtube_search_builds_encoded_url(tool):
    with mock.patch(_OPEN, return_value=True) as opener:
        result = tool.execute(query="lofi hip hop & chill", site="youtube")
    assert result.success
    opener.assert_called_once_with(
        "https://www.youtube.com/results?search_query=lofi+hip+hop+%26+chill",
        new=2,
    )


def test_search_defaults_to_google(tool):
    with mock.patch(_OPEN, return_value=True) as opener:
        result = tool.execute(query="weather tomorrow")
    assert result.success
    opener.assert_called_once_with(
        "https://www.google.com/search?q=weather+tomorrow", new=2
    )


def test_url_wins_over_query(tool):
    with mock.patch(_OPEN, return_value=True) as opener:
        tool.execute(url="https://example.com", query="ignored", site="youtube")
    opener.assert_called_once_with("https://example.com", new=2)


@pytest.mark.parametrize(
    "bad_url",
    [
        "file:///C:/Windows/System32/calc.exe",
        "javascript:alert(1)",
        "C:\\Windows\\System32\\calc.exe",
        "\\\\server\\share\\run.exe",
        "ftp://example.com/file",
        "youtube.com",
        "https://",
        "https://user:secret@example.com/",
        "https://example.com/a b",
        "https://example.com/\nsecond-line",
        "https://example.com/" + "a" * 3000,
    ],
)
def test_rejects_unsafe_or_malformed_urls(tool, bad_url):
    with mock.patch(_OPEN, return_value=True) as opener:
        result = tool.execute(url=bad_url)
    assert not result.success
    assert result.content.startswith("Error:")
    opener.assert_not_called()


def test_requires_url_or_query(tool):
    with mock.patch(_OPEN, return_value=True) as opener:
        result = tool.execute()
    assert not result.success
    opener.assert_not_called()


def test_rejects_unknown_search_site(tool):
    with mock.patch(_OPEN, return_value=True) as opener:
        result = tool.execute(query="cats", site="evil.example")
    assert not result.success
    opener.assert_not_called()


def test_reports_when_no_browser_available(tool):
    with mock.patch(_OPEN, return_value=False):
        result = tool.execute(url="https://example.com")
    assert not result.success
    assert "browser" in result.content.lower()


def test_reports_browser_error(tool):
    with mock.patch(_OPEN, side_effect=webbrowser.Error("no runnable browser")):
        result = tool.execute(url="https://example.com")
    assert not result.success
    assert "no runnable browser" in result.content
