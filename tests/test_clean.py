import pandas as pd
import pytest

from saha_disi import clean


def raw_matches(rows):
    defaults = {
        "league": "eng.1", "season": 2019, "season_type": 1, "date": "2019-10-01T14:00Z",
        "completed": True, "home_team_id": "1", "home_team": "A", "away_team_id": "2",
        "away_team": "B", "home_goals": "1", "away_goals": "0", "attendance": 20000,
    }  # fmt: skip
    return pd.DataFrame([{**defaults, "match_id": str(i), **row} for i, row in enumerate(rows)])


@pytest.mark.parametrize(
    ("date", "attendance", "expected"),
    [
        ("2020-02-29T23:00Z", 0, None),  # pandemi öncesi 0: eksik veri
        ("2020-03-01T00:00Z", 0, 0),  # pencerenin ilk anı: seyircisiz
        ("2022-05-31T23:00Z", 0, 0),
        ("2022-06-01T00:00Z", 0, None),
        ("2019-10-01T14:00Z", 146_013, None),  # fiziksel olarak imkânsız
        ("2019-10-01T14:00Z", 99_000, 99_000),
    ],
)
def test_attendance_rules(date, attendance, expected):
    value = clean.clean_matches(raw_matches([{"date": date, "attendance": attendance}]))["attendance"][0]
    assert (None if pd.isna(value) else value) == expected


def test_clean_matches_drops_playoffs_unfinished_and_out_of_scope():
    rows = [{}, {}, {"season_type": 2}, {"completed": False}, {"season": 2014}, {"season": 2026}]
    assert clean.clean_matches(raw_matches(rows))["match_id"].tolist() == [0, 1]


def test_result_compares_numbers_not_text():
    rows = [
        {"home_goals": "10", "away_goals": "2"},
        {"home_goals": "1", "away_goals": "1"},
        {"home_goals": "0", "away_goals": "3"},
    ]
    assert clean.clean_matches(raw_matches(rows))["result"].tolist() == ["H", "D", "A"]


def test_uk_nationalities_are_domestic_only_in_english_leagues():
    players = pd.DataFrame(
        [
            ("eng.1", "Wales", False),
            ("eng.2", "Republic of Ireland", True),
            ("esp.1", "Wales", True),
            ("esp.1", "Spain", False),
            ("esp.1", None, pd.NA),
        ],
        columns=["league", "citizenship", "expected"],
    )
    assert clean.is_foreign(players).tolist() == players["expected"].tolist()


def test_age_uses_mid_season_date():
    players = pd.DataFrame(
        {"league": ["eng.1", "bra.1"], "season": [2019, 2019], "date_of_birth": ["2000-01-01", "2000-07-01"]}
    )
    assert clean.mid_season_age(players).round(1).tolist() == [20.0, 19.0]


def test_clean_players_blanks_impossible_ages_and_flags_incomplete_teams():
    base = {"league": "eng.1", "season": 2019, "citizenship": "England", "position": "Forward"}
    players = pd.DataFrame(
        [
            base | {"team_id": 1, "team": "A", "player_id": 1, "player": "a", "appearances": 418.0,
                    "date_of_birth": "1995-01-01"},
            base | {"team_id": 2, "team": "B", "player_id": 2, "player": "b", "appearances": None,
                    "date_of_birth": "2010-01-01"},
        ]
    )  # fmt: skip
    standings = pd.DataFrame({"league": "eng.1", "season": 2019, "team_id": [1, 2], "played": 38})
    result = clean.clean_players(players, standings)
    assert result["team_complete"].tolist() == [True, False]
    assert result["appearances"].tolist() == [418, 0]
    assert result["age"].isna().tolist() == [False, True]


def goal(player_id, **overrides):
    event = {"league": "eng.1", "season": 2019, "match_id": "1", "team_id": "1", "player_id": player_id,
             "player": f"p{player_id}", "own_goal": False, "shootout": False}  # fmt: skip
    return event | overrides


def test_goal_counting_ignores_own_goals_shootouts_and_other_matches():
    events = pd.DataFrame(
        [goal("7"), goal("7"), goal("7", own_goal=True), goal("7", shootout=True), goal("7", match_id="99")]
    )
    matches = pd.DataFrame({"match_id": [1]})
    assert clean.count_goals(clean.clean_goal_events(events, matches))["goals"].tolist() == [2]


def test_top_scorers_keep_ties_and_fill_seasons_without_a_list():
    espn = pd.DataFrame(
        [("eng.1", 2018, str(i), f"p{i}", "1", "A", g, "30") for i, g in [(1, 20), (2, 20), (3, 19)]],
        columns=["league", "season", "player_id", "player", "team_id", "team", "goals", "matches"],
    )
    events = pd.DataFrame([goal("7"), goal("7"), goal("8"), goal("9", season=2018)])
    matches = pd.DataFrame({"match_id": [1]})
    standings = pd.DataFrame({"league": "eng.1", "season": [2018, 2019], "team_id": 1, "team": "A"})
    top = clean.build_top_scorers(espn, events, matches, standings)
    assert top[["season", "player_id", "source"]].values.tolist() == [
        [2018, 1, "espn_list"],
        [2018, 2, "espn_list"],
        [2019, 7, "match_details"],
    ]
