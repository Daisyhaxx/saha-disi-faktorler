import numpy as np
import pandas as pd
import pytest

from saha_disi import analysis


def test_quintile_splits_evenly_without_ties():
    counts = analysis.quintile(pd.Series(range(20))).value_counts()
    assert counts.sort_index().to_dict() == {1: 4, 2: 4, 3: 4, 4: 4, 5: 4}


def test_quintile_keeps_ties_together_regardless_of_order():
    values = pd.Series([1, 2, 2, 2, 3, 4, 5, 6, 7, 8])
    result = analysis.quintile(values)
    assert result[values == 2].nunique() == 1
    shuffled = values.sample(frac=1, random_state=1)
    pd.testing.assert_series_equal(analysis.quintile(shuffled).sort_index(), result)
    assert analysis.quintile(values, ties="first")[values == 2].nunique() > 1


def test_mean_ci_ignores_missing_values():
    mean, half = analysis.mean_ci(pd.Series([1.0, 2.0, 3.0, np.nan]))
    assert mean == 2 and half == pytest.approx(1.96 / np.sqrt(3))


def cluster_sums(values, clusters):
    return pd.Series(values).groupby(clusters).agg(total="sum", n="size")


def ratio(t):
    return t["total"] / t["n"]


def test_cluster_bootstrap_is_reproducible():
    sums = cluster_sums(np.arange(40.0), np.repeat(range(10), 4))
    assert analysis.cluster_bootstrap_ci(sums, ratio) == analysis.cluster_bootstrap_ci(sums, ratio)
    assert analysis.cluster_bootstrap_ci(sums, ratio) != analysis.cluster_bootstrap_ci(sums, ratio, seed=1)


def test_cluster_bootstrap_matches_normal_ci_for_independent_data():
    values = np.random.default_rng(0).normal(size=2000)
    low, high = analysis.cluster_bootstrap_ci(cluster_sums(values, np.arange(2000)), ratio)
    assert (high - low) / 2 == pytest.approx(analysis.mean_ci(values)[1], rel=0.1)


def test_cluster_bootstrap_is_wider_when_clusters_are_alike():
    clusters = np.repeat(np.arange(50), 20)
    values = np.random.default_rng(0).normal(size=50)[clusters]
    low, high = analysis.cluster_bootstrap_ci(cluster_sums(values, clusters), ratio)
    assert (high - low) / 2 > 3 * analysis.mean_ci(values)[1]


def match_table(rows):
    frame = pd.DataFrame(rows, columns=["league", "date", "home_team_id", "attendance", "result"])
    frame["date"] = pd.to_datetime(frame["date"], utc=True)
    return frame


def test_home_advantage_periods_and_occupancy():
    matches = analysis.add_home_advantage(
        match_table(
            [
                ("eng.1", "2019-01-01", 1, 1000, "H"),
                ("eng.1", "2020-10-01", 1, 0, "D"),
                ("eng.1", "2021-08-01", 1, 250, "A"),
                ("eng.1", "2019-02-01", 1, None, "H"),
            ]
        )
    )
    assert matches["home_adv"].tolist() == [3, 0, -3, 3]
    assert matches["period"].tolist() == [
        analysis.NORMAL,
        analysis.CLOSED,
        analysis.PARTIAL,
        analysis.UNKNOWN,
    ]
    assert matches["occupancy"].tolist()[:3] == [1, 0, 0.25]
    assert analysis.add_occupancy_band(matches)["doluluk"].tolist() == [analysis.CLOSED, "%25'e kadar"]


def test_within_league_gap_is_not_fooled_by_league_mix():
    # İki ligde de seyircisiz maçların farkı 0; yalnızca liglerin dönemlerdeki ağırlığı farklı
    rows = []
    for league, team, result, normal, closed in [("eng.1", 1, "H", 90, 10), ("esp.1", 2, "D", 10, 90)]:
        rows += [(league, "2019-01-01", team, 1000, result)] * normal
        rows += [(league, "2020-10-01", team, 0, result)] * closed
    # Küme sayısı yeterli olsun diye her lige aynı özellikte takımlar eklenir
    rows = [(lg, d, team + 10 * k, a, r) for k in range(10) for lg, d, team, a, r in rows]
    effects = analysis.closed_door_effects(analysis.add_home_advantage(match_table(rows)))
    effects = effects.loc["Normal dönemin tamamı", "fark"]
    assert effects["ham fark"] == pytest.approx(-2.4)
    assert effects["lig içi"] == pytest.approx(0)


def test_rank_percentile_is_comparable_across_league_sizes():
    standings = pd.concat(
        pd.DataFrame({"league": lg, "season": 2019, "team_id": range(n), "rank": range(1, n + 1)})
        for lg, n in [("ger.1", 18), ("eng.2", 24)]
    )
    top = pd.DataFrame({"league": ["ger.1"], "season": [2019], "team_id": [0]})
    result = analysis.add_top_scorer_flag(standings, top)
    assert result.groupby("league")["rank_pct"].agg(["min", "max"]).values.tolist() == [[0, 100], [0, 100]]
    assert result.loc[result["has_top_scorer"], ["league", "team_id"]].values.tolist() == [["ger.1", 0]]


def test_paired_ranks_use_only_teams_seen_in_both_states():
    standings = pd.DataFrame(
        [
            ("eng.1", 2018, 1, "A", 1, True),
            ("eng.1", 2019, 1, "A", 5, False),
            ("eng.1", 2020, 1, "A", 7, False),
            ("eng.1", 2018, 2, "B", 2, False),
        ],
        columns=["league", "season", "team_id", "team", "rank", "has_top_scorer"],
    )
    paired = analysis.paired_ranks(standings)
    assert paired["takım"].tolist() == ["A (Premier League)"]
    assert paired["fark"].tolist() == [-5]
