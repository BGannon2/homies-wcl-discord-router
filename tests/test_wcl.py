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


SENTINEL = "SENTINEL-SECRET-xyz"


def _bad_json_resp():
    r = _resp(200)
    r.json.side_effect = ValueError("no json")
    r.text = f"<html>{SENTINEL}</html>"
    return r


def _call_token(resp=None, exc=None):
    with patch("src.wcl.requests") as req:
        req.RequestException = requests.RequestException
        if exc:
            req.post.side_effect = exc
        else:
            req.post.return_value = resp
        return wcl.get_token("id", SENTINEL)


def _call_fetch(resp=None, exc=None):
    with patch("src.wcl.requests") as req:
        req.RequestException = requests.RequestException
        if exc:
            req.post.side_effect = exc
        else:
            req.post.return_value = resp
        return wcl.fetch_reports(SENTINEL, 1)


TOKEN_BAD = [
    _bad_json_resp(),
    _resp(200, []),
    _resp(200, {}),
    _resp(200, {"access_token": None}),
    _resp(401, {"error": SENTINEL}),
]


@pytest.mark.parametrize("resp", TOKEN_BAD)
def test_get_token_malformed_raises_runtime_error(resp):
    with pytest.raises(RuntimeError) as exc:
        _call_token(resp)
    assert SENTINEL not in str(exc.value)


def test_get_token_request_exception():
    with pytest.raises(RuntimeError) as exc:
        _call_token(exc=requests.ConnectionError(SENTINEL))
    assert SENTINEL not in str(exc.value)


FETCH_BAD = [
    _bad_json_resp(),
    _resp(200, []),
    _resp(200, "str"),
    _resp(200, {}),
    _resp(200, {"data": None}),
    _resp(200, {"data": {"reportData": None}}),
    _resp(200, {"data": {"reportData": {"reports": None}}}),
    _resp(200, {"data": {"reportData": {"reports": {"data": None}}}}),
    _resp(200, {"data": {"reportData": {"reports": {}}}}),
    _resp(200, {"data": {"reportData": {"reports": {"data": [1]}}}}),
    _resp(200, {"errors": ["bad", None]}),
    _resp(200, {"errors": [{"message": {"x": SENTINEL}}]}),
    _resp(500, {"error": SENTINEL}),
]


@pytest.mark.parametrize("resp", FETCH_BAD)
def test_fetch_reports_malformed_raises_runtime_error(resp):
    resp.text = SENTINEL
    with pytest.raises(RuntimeError) as exc:
        _call_fetch(resp)
    assert SENTINEL not in str(exc.value)


def test_fetch_reports_request_exception():
    with pytest.raises(RuntimeError) as exc:
        _call_fetch(exc=requests.ConnectionError(SENTINEL))
    assert SENTINEL not in str(exc.value)


def test_fetch_reports_truncates_graphql_message():
    with pytest.raises(RuntimeError) as exc:
        _call_fetch(_resp(200, {"errors": [{"message": "m" * 1000}]}))
    assert len(str(exc.value)) < 400


# ---- _error_detail / diagnostic detail on non-2xx ----

def _err_resp(status=401, body=None, headers=None, json_exc=None):
    r = _resp(status, body)
    r.headers = headers or {}
    if json_exc:
        r.json.side_effect = json_exc
    r.text = f"RAW-{SENTINEL}"
    return r


def test_fetch_http_error_includes_json_error():
    with pytest.raises(RuntimeError) as exc:
        _call_fetch(_err_resp(401, {"error": "Unauthenticated."}))
    assert "HTTP 401" in str(exc.value)
    assert "Unauthenticated." in str(exc.value)


def test_token_http_error_includes_json_error_description():
    with patch("src.wcl.requests") as req:
        req.RequestException = requests.RequestException
        req.post.return_value = _err_resp(
            401, {"error": "invalid_client", "error_description": "Bad client"}
        )
        with pytest.raises(RuntimeError) as exc:
            wcl.get_token("cid-zz", "csecret-zz")
    assert "invalid_client; Bad client" in str(exc.value)


def test_error_detail_includes_www_authenticate():
    r = _err_resp(401, {}, headers={"WWW-Authenticate": 'Bearer error="invalid_token"'})
    assert wcl._error_detail(r) == ' (Bearer error="invalid_token")'


def test_error_detail_redacts_secrets():
    r = _err_resp(401, {"error": f"bad {SENTINEL} here"})
    out = wcl._error_detail(r, (SENTINEL, ""))
    assert SENTINEL not in out
    assert "***" in out


def test_http_error_redacts_sentinel_in_message():
    with pytest.raises(RuntimeError) as exc:
        _call_fetch(_err_resp(401, {"error": f"token {SENTINEL} expired"}))
    assert SENTINEL not in str(exc.value)
    assert "***" in str(exc.value)


def test_error_detail_html_body_adds_nothing():
    r = _err_resp(502, json_exc=ValueError("no json"))
    assert wcl._error_detail(r) == ""
    with pytest.raises(RuntimeError) as exc:
        _call_fetch(r)
    assert str(exc.value) == "WCL API request failed: HTTP 502"


def test_error_detail_truncates_to_200():
    r = _err_resp(401, {"error": "x" * 1000})
    out = wcl._error_detail(r)
    assert out == " (" + "x" * 200 + ")"


def test_error_detail_ignores_non_string_values_and_other_keys():
    r = _err_resp(401, {"error": {"a": 1}, "message": 5, "error_description": None, "other": "nope"})
    assert wcl._error_detail(r) == ""


def test_error_detail_collapses_whitespace():
    r = _err_resp(401, {"message": "a\n\n b\t c"})
    assert wcl._error_detail(r) == " (a b c)"


def test_error_detail_non_dict_json_adds_nothing():
    assert wcl._error_detail(_err_resp(401, ["error"])) == ""


def test_error_detail_never_raises():
    r = MagicMock()
    r.json.side_effect = ValueError("boom")
    r.headers = None
    assert wcl._error_detail(r) == ""
    r.json.side_effect = RuntimeError("weird")
    assert wcl._error_detail(r) == ""
