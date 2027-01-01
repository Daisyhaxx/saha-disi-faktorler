import pytest

from saha_disi import parse
from saha_disi.storage import save_json


def match_event(**overrides):
    event = {
        "id": "10",
        "date": "2019-08-10T14:00Z",
        "season": {"year": 2019, "type": 1, "slug": "regular"},
        "status": {"type": {"name": "STATUS_FULL_TIME", "completed": True}},
        "competitions": [
            {
                # Deplasman bilerek önce: sıra değil homeAway alanı belirleyici
                "competitors": [
                    {"homeAway": "away", "team": {"id": "2", "displayName": "B"}, "score": "1"},
                    {"homeAway": "home", "team": {"id": "1", "displayName": "A"}, "score": "2"},
                ],
                "attendance": 5000,
                "details": [
                    {"scoringPlay": False},
                    {
                        "scoringPlay": True,
                        "team": {"id": "1"},
                        "athletesInvolved": [{"id": "7", "displayName": "Golcü"}, {"id": "8"}],
                        "clock": {"displayValue": "12'"},
                        "ownGoal": False,
                        "penaltyKick": False,
                        "shootout": False,
                    },
                    {"scoringPlay": True},
                ],
            }
        ],
    }
    return event | overrides


def test_matches_use_home_away_field(tmp_path):
    save_json({"events": [match_event()]}, tmp_path / "eng.1" / "matches" / "2019.json.gz")
    row = parse.matches(tmp_path).iloc[0]
    assert (row["home_team"], row["home_goals"]) == ("A", "2")
    assert (row["away_team"], row["away_goals"]) == ("B", "1")
    assert row["league"] == "eng.1" and row["attendance"] == 5000


def test_goals_keep_scoring_plays_and_first_athlete(tmp_path):
    save_json({"events": [match_event()]}, tmp_path / "eng.1" / "matches" / "2019.json.gz")
    goals = parse.goals(tmp_path)
    assert len(goals) == 2
    assert goals.loc[0, "player"] == "Golcü"
    assert goals.loc[1, "player_id"] is None  # oyuncu bilgisi olmayan gol kaybolmaz


@pytest.mark.parametrize("parser", [parse.matches, parse.goals])
def test_missing_field_error_names_file_and_field(tmp_path, parser):
    save_json({"leagues": []}, tmp_path / "eng.1" / "matches" / "2019.json.gz")
    with pytest.raises(ValueError, match=r"eng\.1/matches/2019\.json\.gz.*events"):
        parser(tmp_path)


def test_standings_take_season_from_file_name(tmp_path):
    entry = {
        "team": {"id": "1", "displayName": "A"},
        "stats": [{"name": "rank", "value": 1}, {"name": "ties", "value": 4}],
    }
    data = {"children": [{"standings": {"entries": [entry]}}]}
    save_json(data, tmp_path / "eng.1" / "standings" / "2019.json.gz")
    row = parse.standings(tmp_path).iloc[0]
    assert (row["season"], row["rank"], row["draws"]) == (2019, 1, 4)


def test_scorers_read_goals_leaders_only(tmp_path):
    leader = {
        "athlete": {"id": "7", "displayName": "Golcü", "team": {"id": "1", "displayName": "A"}},
        "value": 20,
        "displayValue": "Matches: 30, Goals: 20",
    }
    data = {
        "stats": [{"name": "assistsLeaders", "leaders": []}, {"name": "goalsLeaders", "leaders": [leader]}]
    }
    save_json(data, tmp_path / "eng.1" / "scorers" / "2019.json.gz")
    save_json({}, tmp_path / "eng.1" / "scorers" / "2020.json.gz")  # liste olmayan sezon
    scorers = parse.scorers(tmp_path)
    assert scorers[["season", "goals", "matches"]].values.tolist() == [[2019, 20, "30"]]


def test_players_read_appearances_when_available(tmp_path):
    stats = {"splits": {"categories": [{"stats": [{"name": "appearances", "value": 12}]}]}}
    athletes = [
        {"id": "1", "displayName": "Oynayan", "statistics": stats},
        {"id": "2", "displayName": "Oynamayan"},
    ]
    data = {"team": {"displayName": "A"}, "athletes": athletes}
    save_json(data, tmp_path / "eng.1" / "rosters" / "2019" / "359.json.gz")
    players = parse.players(tmp_path)
    assert players["team_id"].tolist() == [359, 359]
    assert players.loc[0, "appearances"] == 12 and players["appearances"].isna().tolist() == [False, True]
