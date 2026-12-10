from unittest.mock import patch

import pytest

from src.main import run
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
        n = run(config, path, env)
    return n, p, gt, fr


def test_first_run_seeds_without_posting(tmp_path):
    path = str(tmp_path / "state.json")
    n, p, gt, fr = go(CONFIG, path, ENV, [rep("b"), rep("a")])
    assert n == 0
    p.assert_not_called()
    gt.assert_called_once_with("id", "secret")
    fr.assert_called_once_with("tok", 1)
    assert load_state(path) == {"posted": ["b", "a"], "seeded": True}


def test_posts_new_report_to_routed_channel(tmp_path):
    path = seeded(tmp_path, ["old"])
    r = rep("new", "BONK raid")
    n, p, _, _ = go(CONFIG, path, ENV, [r, rep("old")])
    assert n == 1
    p.assert_called_once_with("https://hook/bonk", {"embed": "new"})
    assert load_state(path)["posted"] == ["old", "new"]


def test_does_not_repost_known_code(tmp_path):
    path = seeded(tmp_path, ["a"])
    n, p, _, _ = go(CONFIG, path, ENV, [rep("a")])
    assert n == 0
    p.assert_not_called()
    assert load_state(path)["posted"] == ["a"]


def test_failed_post_not_marked_and_others_continue(tmp_path):
    path = seeded(tmp_path, [])
    reports = [rep("c"), rep("b"), rep("a")]  # newest first
    with patch("src.main.get_token", return_value="tok"), \
         patch("src.main.fetch_reports", return_value=reports), \
         patch("src.main.build_embed", side_effect=embed_for), \
         patch("src.main.post", side_effect=[True, False, True]) as p:
        n = run(CONFIG, path, ENV)
    assert n == 2
    assert p.call_count == 3
    assert load_state(path)["posted"] == ["a", "c"]


def test_missing_webhook_env_does_not_crash(tmp_path, caplog):
    path = seeded(tmp_path, [])
    env = {k: v for k, v in ENV.items() if k != "WEBHOOK_BONK"}
    n, p, _, _ = go(CONFIG, path, env, [rep("x", "BONK raid"), rep("y", "Bamboozled run")])
    assert n == 1
    p.assert_called_once_with("https://hook/bamboozled", {"embed": "y"})
    assert load_state(path)["posted"] == ["y"]
    assert "bonk" in caplog.text
    assert "https://hook" not in caplog.text


def test_posts_oldest_first(tmp_path):
    path = seeded(tmp_path, [])
    n, p, _, _ = go(CONFIG, path, ENV, [rep("3"), rep("2"), rep("1")])
    assert n == 3
    assert [c.args[1] for c in p.call_args_list] == [
        {"embed": "1"}, {"embed": "2"}, {"embed": "3"},
    ]
    assert load_state(path)["posted"] == ["1", "2", "3"]


def test_unrouted_report_goes_to_catch_all_webhook(tmp_path):
    path = seeded(tmp_path, [])
    n, p, _, _ = go(CONFIG, path, ENV, [rep("z", "Random pug")])
    assert n == 1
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
