from unittest.mock import MagicMock, patch

import requests

from src.notify import build_embed, post

REPORT = {
    "code": "abc123",
    "title": "Karazhan Clear",
    "startTime": 1700000123456,
    "endTime": 1700003723456,
    "owner": {"name": "Raidlead"},
    "zone": {"name": "Karazhan"},
    "guildTag": {"name": "Team A"},
}


def _fields(embed):
    return {f["name"]: f["value"] for f in embed["fields"]}


def test_build_embed_url_and_fields():
    embed = build_embed(REPORT)
    assert embed["title"] == "Karazhan Clear"
    assert embed["url"] == "https://forever.warcraftlogs.com/reports/abc123"
    fields = _fields(embed)
    assert fields["Uploader"] == "Raidlead"
    assert fields["Zone"] == "Karazhan"
    assert fields["Started"] == "<t:1700000123:f>"


def test_build_embed_handles_null_zone_and_owner():
    report = dict(REPORT, owner=None, zone=None)
    fields = _fields(build_embed(report))
    assert fields["Uploader"] == "Unknown"
    assert fields["Zone"] == "Unknown"


def test_build_embed_title_fallback_and_truncation():
    assert build_embed(dict(REPORT, title=None))["title"] == "abc123"
    assert len(build_embed(dict(REPORT, title="x" * 400))["title"]) <= 256


def test_post_true_on_204():
    with patch("src.notify.requests") as req:
        req.RequestException = requests.RequestException
        req.post.return_value = MagicMock(status_code=204)
        assert post("https://example.invalid/hook", {"title": "t"}) is True
        assert req.post.call_args.kwargs["timeout"]


def test_post_false_on_429():
    with patch("src.notify.requests") as req:
        req.RequestException = requests.RequestException
        req.post.return_value = MagicMock(status_code=429)
        assert post("https://example.invalid/hook", {"title": "t"}) is False


def test_post_false_on_500():
    with patch("src.notify.requests") as req:
        req.RequestException = requests.RequestException
        req.post.return_value = MagicMock(status_code=500)
        assert post("https://example.invalid/hook", {"title": "t"}) is False


def test_post_false_on_connection_error():
    with patch("src.notify.requests") as req:
        req.RequestException = requests.RequestException
        req.post.side_effect = requests.ConnectionError("secret-url-here")
        assert post("https://example.invalid/hook", {"title": "t"}) is False
