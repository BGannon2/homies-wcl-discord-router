from unittest.mock import patch

from scripts import probe

ENV = {"WCL_CLIENT_ID": "id", "WCL_CLIENT_SECRET": "secret"}


def test_uses_src_wcl_and_prints_only_code_title_tag(monkeypatch, capsys):
    for k, v in ENV.items():
        monkeypatch.setenv(k, v)
    reports = [
        {"code": "abc", "title": "BONK raid", "guildTag": {"name": "BONK"},
         "owner": {"name": "SomeOwner"}, "zone": {"name": "SomeZone"}},
        {"code": "def", "title": "pug", "guildTag": None},
    ]
    with patch("scripts.probe.get_token", return_value="tok-xyz") as gt, \
         patch("scripts.probe.fetch_reports", return_value=reports) as fr:
        assert probe.main() == 0
    gt.assert_called_once_with("id", "secret")
    assert fr.call_args.args[0] == "tok-xyz"
    assert fr.call_args.args[1] == 833961  # guild_id from config.yaml
    out = capsys.readouterr().out
    assert "abc" in out and "'BONK raid'" in out and "guildTag='BONK'" in out
    assert "def" in out and "guildTag=None" in out
    assert "SomeOwner" not in out and "SomeZone" not in out
    assert "tok-xyz" not in out and "secret" not in out
    assert "2 report(s)" in out


def test_runtimeerror_prints_message_without_traceback(monkeypatch, capsys):
    for k, v in ENV.items():
        monkeypatch.setenv(k, v)
    with patch("scripts.probe.get_token", side_effect=RuntimeError("WCL token request failed: HTTP 401")):
        assert probe.main() == 1
    captured = capsys.readouterr()
    assert "WCL token request failed: HTTP 401" in captured.err
    assert "Traceback" not in captured.err + captured.out


def test_missing_credentials_exit_2(monkeypatch, capsys):
    monkeypatch.delenv("WCL_CLIENT_ID", raising=False)
    monkeypatch.delenv("WCL_CLIENT_SECRET", raising=False)
    with patch("scripts.probe.get_token") as gt:
        assert probe.main() == 2
    gt.assert_not_called()
    assert "WCL_CLIENT_ID" in capsys.readouterr().err
