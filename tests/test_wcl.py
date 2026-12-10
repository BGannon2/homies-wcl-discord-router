from unittest.mock import MagicMock, patch

import pytest
import requests

from src import wcl


def _resp(status=200, body=None):
    r = MagicMock()
    r.status_code = status
    r.ok = 200 <= status < 300
    r.json.return_value = body if body is not None else {}
    return r


def test_get_token_returns_access_token():
    with patch("src.wcl.requests") as req:
        req.RequestException = requests.RequestException
        req.post.return_value = _resp(200, {"access_token": "tok"})
        assert wcl.get_token("id", "sec") == "tok"
        kwargs = req.post.call_args.kwargs
        assert kwargs["timeout"]
        assert kwargs["auth"] == ("id", "sec")


def test_get_token_error_does_not_leak_secret():
    with patch("src.wcl.requests") as req:
        req.RequestException = requests.RequestException
        req.post.return_value = _resp(401)
        with pytest.raises(RuntimeError) as exc:
            wcl.get_token("id", "topsecret")
        assert "topsecret" not in str(exc.value)


def test_fetch_reports_parses_response():
    reports = [
        {"code": "old", "startTime": 100},
        {"code": "new", "startTime": 300},
        {"code": "mid", "startTime": 200},
    ]
    body = {"data": {"reportData": {"reports": {"data": reports}}}}
    with patch("src.wcl.requests") as req:
        req.RequestException = requests.RequestException
        req.post.return_value = _resp(200, body)
        result = wcl.fetch_reports("tok", 833961, limit=5)
        kwargs = req.post.call_args.kwargs
        assert kwargs["timeout"]
        assert kwargs["json"]["variables"] == {"guildID": 833961, "limit": 5}
        assert kwargs["headers"]["Authorization"] == "Bearer tok"
    assert [r["code"] for r in result] == ["new", "mid", "old"]


def test_fetch_reports_raises_on_graphql_errors_without_token():
    with patch("src.wcl.requests") as req:
        req.RequestException = requests.RequestException
        req.post.return_value = _resp(200, {"errors": [{"message": "bad"}]})
        with pytest.raises(RuntimeError) as exc:
            wcl.fetch_reports("tok-secret", 1)
        assert "tok-secret" not in str(exc.value)


def test_fetch_reports_raises_on_http_error():
    with patch("src.wcl.requests") as req:
        req.RequestException = requests.RequestException
        req.post.return_value = _resp(500)
        with pytest.raises(RuntimeError) as exc:
            wcl.fetch_reports("tok-secret", 1)
        assert "tok-secret" not in str(exc.value)
