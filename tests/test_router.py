from src.router import route

TEAMS = [
    {"name": "BONK", "channel": "bonk"},
    {"name": "Bamboozled", "channel": "bamboozled"},
    {"name": "Life is Sweat", "channel": "life_is_sweat"},
]
CATCH_ALL = "unsorted"


def test_guild_tag_wins():
    report = {"title": "Bamboozled progression", "guildTag": {"name": "BONK"}}
    assert route(report, TEAMS, CATCH_ALL) == "bonk"


def test_tag_case_insensitive():
    report = {"title": "whatever", "guildTag": {"name": "bOnK"}}
    assert route(report, TEAMS, CATCH_ALL) == "bonk"


def test_title_match_when_no_tag():
    report = {"title": "BAMBOOZLED FIRST NIGHT LETS GO", "guildTag": None}
    assert route(report, TEAMS, CATCH_ALL) == "bamboozled"


def test_two_teams_in_title_first_in_config_wins():
    report = {"title": "Bamboozled and bonk joint run", "guildTag": None}
    assert route(report, TEAMS, CATCH_ALL) == "bonk"


def test_no_tag_no_title_match_goes_to_catch_all():
    report = {"title": "Random pug night", "guildTag": None}
    assert route(report, TEAMS, CATCH_ALL) == "unsorted"


def test_unknown_tag_falls_through_to_title_then_catch_all():
    report = {"title": "Life is Sweat clear", "guildTag": {"name": "Other"}}
    assert route(report, TEAMS, CATCH_ALL) == "life_is_sweat"
    report = {"title": "nothing", "guildTag": {"name": "Other"}}
    assert route(report, TEAMS, CATCH_ALL) == "unsorted"


def test_title_match_requires_word_boundary():
    report = {"title": "bonkers pug", "guildTag": None}
    assert route(report, TEAMS, CATCH_ALL) == "unsorted"


def test_title_match_word_boundary_case_insensitive():
    assert route({"title": "BONK clear", "guildTag": None}, TEAMS, CATCH_ALL) == "bonk"
    assert route({"title": "Life is Sweat night", "guildTag": None}, TEAMS, CATCH_ALL) == "life_is_sweat"
    assert route({"title": "night of bonk", "guildTag": None}, TEAMS, CATCH_ALL) == "bonk"


def test_title_match_team_name_regex_chars_escaped():
    teams = [{"name": "A.B", "channel": "ab"}]
    assert route({"title": "AxB run", "guildTag": None}, teams, CATCH_ALL) == "unsorted"
    assert route({"title": "A.B run", "guildTag": None}, teams, CATCH_ALL) == "ab"


def test_missing_fields_do_not_crash():
    assert route({}, TEAMS, CATCH_ALL) == "unsorted"
    assert route({"title": None, "guildTag": None}, TEAMS, CATCH_ALL) == "unsorted"
