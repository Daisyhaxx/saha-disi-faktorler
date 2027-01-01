"""Depodaki temiz CSV'lerin bütünlüğü ve README'de yazan ana rakamlar."""

import pytest

from saha_disi import analysis
from saha_disi.config import LEAGUES, PROCESSED_DIR, SEASONS

pytestmark = pytest.mark.skipif(
    not (PROCESSED_DIR / "matches.csv").exists(), reason="data/processed yok; önce python -m saha_disi.clean"
)


@pytest.fixture(scope="module")
def tables():
    return analysis.load_tables()


def test_keys_are_unique_and_every_league_season_is_present(tables):
    expected = {(slug, season) for slug in LEAGUES for season in SEASONS}
    for name, key in [
        ("matches", ["match_id"]),
        ("standings", ["league", "season", "team_id"]),
        ("top_scorers", ["league", "season", "player_id"]),
        ("players", ["league", "season", "team_id", "player_id"]),
    ]:
        table = tables[name]
        assert not table.duplicated(key).any(), name
        assert set(zip(table["league"], table["season"], strict=True)) == expected, name


def test_standings_and_matches_list_the_same_teams(tables):
    matches, standings = tables["matches"], tables["standings"]
    in_matches = set(zip(matches["league"], matches["season"], matches["home_team_id"], strict=True))
    assert in_matches == set(zip(standings["league"], standings["season"], standings["team_id"], strict=True))


def test_question_1_numbers(tables):
    matches = analysis.add_home_advantage(tables["matches"])
    change = analysis.home_advantage_change(analysis.home_advantage_by_league(matches))
    overall = change.loc[analysis.ALL_LEAGUES]
    assert overall[analysis.NORMAL] == pytest.approx(0.46, abs=0.005)
    assert overall[analysis.CLOSED] == pytest.approx(0.21, abs=0.005)
    assert (change["değişim"] < 0).all()
    assert (matches["period"] == analysis.CLOSED).sum() == 4100


def test_question_2_numbers(tables):
    team = analysis.squad_table(tables["players"], tables["standings"])
    overall = analysis.correlation_table(analysis.squad_correlations(team)).loc[analysis.ALL_LEAGUES]
    assert len(team) == 1730
    assert overall["Yabancı oranı"] == pytest.approx(0.19, abs=0.005)
    assert overall["Kadro büyüklüğü"] == pytest.approx(-0.18, abs=0.005)


def test_question_3_numbers(tables):
    standings = analysis.add_top_scorer_flag(tables["standings"], tables["top_scorers"])
    summary = analysis.paired_summary(standings)
    assert summary.loc["sıra", "takım"] == 55
    assert summary.loc["sıra", "fark"] == pytest.approx(-2.1, abs=0.05)
    assert (summary["wilcoxon_p"] < 0.001).all()
