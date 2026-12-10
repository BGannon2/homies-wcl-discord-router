import logging
import os
from unittest.mock import patch

import pytest

import src.main
from src.main import RunResult, main, run
from src.state import load_state, save_state

CONFIG = {
    "guild_id": 1,
    "teams": [
        {"name": "BONK", "channel": "bonk"},
        {"name": "Bamboozled", "channel": "bamboozled"},
    ],
    "catch_all_channel": "unsorted",
}
ENV = {
    "WCL_CLIENT_ID": "id",
    "WCL_CLIENT_SECRET": "secret",
    "WEBHOOK_BONK": "https://hook/bonk",
    "WEBHOOK_BAMBOOZLED": "https://hook/bamboozled",
    "WEBHOOK_UNSORTED": "https://hook/unsorted",
}


def rep(code, title="BONK raid"):
    return {"code": code, "title": title}


def embed_for(report):
    return {"embed": report["code"]}


def seeded(tmp_path, posted):
    path = str(tmp_path / "state.json")
    save_state(path, {"posted": posted, "seeded": True})
    return path


def go(config, path, env, reports, post_results=True):
    with patch("src.main.get_token", return_value="tok") as gt, \
         patch("src.main.fetch_reports", return_value=reports) as fr, \
         patch("src.main.build_embed", side_effect=embed_for), \
         patch("src.main.post", return_value=post_results) as p:
        result = run(config, path, env)
    return result, p, gt, fr


def test_first_run_seeds_without_posting(tmp_path):
    path = str(tmp_path / "state.json")
    result, p, gt, fr = go(CONFIG, path, ENV, [rep("b"), rep("a")])
    assert result == RunResult(posted=0, failed=[])
    p.assert_not_called()
    gt.assert_called_once_with("id", "secret")
    fr.assert_called_once_with("tok", 1)
    assert load_state(path) == {"posted": ["b", "a"], "seeded": True}


def test_posts_new_report_to_routed_channel(tmp_path):
    path = seeded(tmp_path, ["old"])
    r = rep("new", "BONK raid")
    result, p, _, _ = go(CONFIG, path, ENV, [r, rep("old")])
    assert result == RunResult(posted=1, failed=[])
    p.assert_called_once_with("https://hook/bonk", {"embed": "new"})
    assert load_state(path)["posted"] == ["old", "new"]


def test_does_not_repost_known_code(tmp_path):
    path = seeded(tmp_path, ["a"])
    result, p, _, _ = go(CONFIG, path, ENV, [rep("a")])
    assert result == RunResult(posted=0, failed=[])
    p.assert_not_called()
    assert load_state(path)["posted"] == ["a"]


def test_failed_post_not_marked_and_others_continue(tmp_path):
    path = seeded(tmp_path, [])
    reports = [rep("c"), rep("b"), rep("a")]  # newest first
    with patch("src.main.get_token", return_value="tok"), \
         patch("src.main.fetch_reports", return_value=reports), \
         patch("src.main.build_embed", side_effect=embed_for), \
         patch("src.main.post", side_effect=[True, False, True]) as p:
        result = run(CONFIG, path, ENV)
    assert result.posted == 2
    assert result.failed == [("b", "bonk")]
    assert p.call_count == 3
    assert load_state(path)["posted"] == ["a", "c"]


def test_all_posts_failed_reports_failure_and_leaves_state_unchanged(tmp_path):
    path = seeded(tmp_path, ["old"])
    before = (tmp_path / "state.json").read_text(encoding="utf-8")
    result, p, _, _ = go(CONFIG, path, ENV, [rep("b"), rep("a"), rep("old")], post_results=False)
    assert result.posted == 0
    assert result.failed == [("a", "bonk"), ("b", "bonk")]
    assert p.call_count == 2
    assert (tmp_path / "state.json").read_text(encoding="utf-8") == before


def test_missing_webhook_env_is_reported_as_failure(tmp_path, caplog):
    path = seeded(tmp_path, [])
    env = {k: v for k, v in ENV.items() if k != "WEBHOOK_BONK"}
    result, p, _, _ = go(CONFIG, path, env, [rep("x", "BONK raid"), rep("y", "Bamboozled run")])
    assert result.posted == 1
    assert result.failed == [("x", "bonk")]
    p.assert_called_once_with("https://hook/bamboozled", {"embed": "y"})
    assert load_state(path)["posted"] == ["y"]
    assert "bonk" in caplog.text
    assert "https://hook" not in caplog.text


def test_empty_webhook_value_is_reported_as_failure(tmp_path):
    path = seeded(tmp_path, [])
    env = dict(ENV, WEBHOOK_BONK="")
    result, p, _, _ = go(CONFIG, path, env, [rep("x", "BONK raid")])
    assert result == RunResult(posted=0, failed=[("x", "bonk")])
    p.assert_not_called()
    assert load_state(path)["posted"] == []


def test_report_without_code_is_skipped(tmp_path):
    path = seeded(tmp_path, [])
    reports = [{"title": "BONK raid"}, {"code": "", "title": "BONK raid"}, rep("a")]
    result, p, _, _ = go(CONFIG, path, ENV, reports)
    assert result == RunResult(posted=1, failed=[])
    p.assert_called_once_with("https://hook/bonk", {"embed": "a"})
    assert load_state(path)["posted"] == ["a"]


def test_unexpected_error_mid_loop_saves_already_posted(tmp_path):
    path = seeded(tmp_path, [])
    reports = [rep("3"), rep("2"), rep("1")]  # posted oldest first: 1, 2, 3

    def embed_or_boom(report):
        if report["code"] == "2":
            raise ValueError("boom")
        return embed_for(report)

    with patch("src.main.get_token", return_value="tok"), \
         patch("src.main.fetch_reports", return_value=reports), \
         patch("src.main.build_embed", side_effect=embed_or_boom), \
         patch("src.main.post", return_value=True) as p:
        with pytest.raises(ValueError, match="boom"):
            run(CONFIG, path, ENV)
    assert p.call_count == 1
    assert load_state(path)["posted"] == ["1"]


def test_unexpected_error_before_any_post_leaves_state_unchanged(tmp_path):
    path = seeded(tmp_path, ["old"])
    before = (tmp_path / "state.json").read_text(encoding="utf-8")
    with patch("src.main.get_token", return_value="tok"), \
         patch("src.main.fetch_reports", return_value=[rep("a")]), \
         patch("src.main.build_embed", side_effect=ValueError("boom")), \
         patch("src.main.post") as p:
        with pytest.raises(ValueError):
            run(CONFIG, path, ENV)
    p.assert_not_called()
    assert (tmp_path / "state.json").read_text(encoding="utf-8") == before


def test_gap_warning_when_no_fetched_code_is_known(tmp_path, caplog):
    path = seeded(tmp_path, ["old1", "old2"])
    with caplog.at_level(logging.WARNING, logger="src.main"):
        result, p, _, _ = go(CONFIG, path, ENV, [rep("b"), rep("a")])
    assert result.posted == 2
    assert any(r.levelno == logging.WARNING and "missed" in r.getMessage() for r in caplog.records)


def test_no_gap_warning_when_a_fetched_code_is_known(tmp_path, caplog):
    path = seeded(tmp_path, ["a"])
    with caplog.at_level(logging.WARNING, logger="src.main"):
        go(CONFIG, path, ENV, [rep("b"), rep("a")])
    assert not [r for r in caplog.records if r.levelno >= logging.WARNING]


def test_no_gap_warning_when_history_is_empty(tmp_path, caplog):
    path = seeded(tmp_path, [])  # seeded on a guild with no reports yet
    with caplog.at_level(logging.WARNING, logger="src.main"):
        go(CONFIG, path, ENV, [rep("a")])
    assert not [r for r in caplog.records if r.levelno >= logging.WARNING]


def test_no_gap_warning_when_fetch_returns_nothing(tmp_path, caplog):
    path = seeded(tmp_path, ["a"])
    with caplog.at_level(logging.WARNING, logger="src.main"):
        result, _, _, _ = go(CONFIG, path, ENV, [])
    assert result == RunResult(posted=0, failed=[])
    assert not [r for r in caplog.records if r.levelno >= logging.WARNING]


def test_posts_oldest_first(tmp_path):
    path = seeded(tmp_path, [])
    result, p, _, _ = go(CONFIG, path, ENV, [rep("3"), rep("2"), rep("1")])
    assert result.posted == 3
    assert [c.args[1] for c in p.call_args_list] == [
        {"embed": "1"}, {"embed": "2"}, {"embed": "3"},
    ]
    assert load_state(path)["posted"] == ["1", "2", "3"]


def test_unrouted_report_goes_to_catch_all_webhook(tmp_path):
    path = seeded(tmp_path, [])
    result, p, _, _ = go(CONFIG, path, ENV, [rep("z", "Random pug")])
    assert result.posted == 1
    p.assert_called_once_with("https://hook/unsorted", {"embed": "z"})


def test_missing_wcl_credentials_raises(tmp_path):
    path = str(tmp_path / "state.json")
    with patch("src.main.get_token") as gt:
        with pytest.raises(RuntimeError, match="Missing WCL credentials"):
            run(CONFIG, path, {"WCL_CLIENT_ID": "id"})
    gt.assert_not_called()


def test_fetch_runtimeerror_leaves_state_untouched(tmp_path):
    path = seeded(tmp_path, ["a"])
    before = (tmp_path / "state.json").read_text(encoding="utf-8")
    with patch("src.main.get_token", return_value="tok"), \
         patch("src.main.fetch_reports", side_effect=RuntimeError("boom")), \
         patch("src.main.post") as p:
        with pytest.raises(RuntimeError, match="boom"):
            run(CONFIG, path, ENV)
    p.assert_not_called()
    assert (tmp_path / "state.json").read_text(encoding="utf-8") == before


# --- main() ---

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(src.main.__file__)))


def test_main_exit_0_on_success(capsys):
    with patch("src.main.run", return_value=RunResult(posted=2, failed=[])):
        assert main() == 0
    assert "Posted 2 report(s)" in capsys.readouterr().out


def test_main_exit_1_on_failed_post_prints_only_codes_and_channels(capsys):
    with patch("src.main.run", return_value=RunResult(posted=1, failed=[("abc", "bonk")])):
        assert main() == 1
    out = capsys.readouterr()
    text = out.out + out.err
    assert "abc" in text and "bonk" in text
    assert "http" not in text


def test_main_exit_1_on_runtimeerror(capsys):
    with patch("src.main.run", side_effect=RuntimeError("state.json is corrupt")):
        assert main() == 1
    assert "state.json is corrupt" in capsys.readouterr().err


def test_main_state_path_is_repo_root_not_cwd(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    with patch("src.main.run", return_value=RunResult(posted=0, failed=[])) as r:
        assert main() == 0
    state_path = r.call_args.args[1]
    assert os.path.abspath(state_path) == os.path.join(REPO_ROOT, "state.json")
    assert not (tmp_path / "state.json").exists()
