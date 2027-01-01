"""Üç araştırma sorusunun istatistikleri. Yorumlar notebooks/02_analysis.ipynb içinde."""

from collections.abc import Callable
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

from saha_disi.clean import in_pandemic
from saha_disi.config import LEAGUE_NAMES, PANDEMIC_END, PANDEMIC_START, PROCESSED_DIR

ALL_LEAGUES = "Tüm ligler"
NORMAL, CLOSED, PARTIAL, UNKNOWN = "Normal dönem", "Seyircisiz", "Pandemi, seyircili", "Seyirci bilgisi yok"
OCCUPANCY_LABELS = [CLOSED, "%25'e kadar", "%25–50", "%50–75", "%75 ve üstü"]
METRICS = {
    "mean_age": "Ortalama yaş",
    "weighted_age": "Ağırlıklı ortalama yaş",
    "squad_size": "Kadro büyüklüğü",
    "foreign_share": "Yabancı oranı",
}
QUINTILE_METRICS = ["mean_age", "squad_size", "foreign_share"]
CLUSTER_LEVELS = {
    "takım-sezon": ["home_team_id", "season"],
    "takım": ["home_team_id"],
    "lig-sezon": ["league", "season"],
}


def load_tables(processed_dir: Path = PROCESSED_DIR) -> dict[str, pd.DataFrame]:
    tables = {
        "matches": pd.read_csv(processed_dir / "matches.csv", parse_dates=["date"]),
        "standings": pd.read_csv(processed_dir / "standings.csv"),
        "top_scorers": pd.read_csv(processed_dir / "top_scorers.csv"),
        "players": pd.read_csv(processed_dir / "players.csv"),
    }
    tables["players"]["is_foreign"] = tables["players"]["is_foreign"].astype("boolean")
    return tables


# --- Genel istatistik fonksiyonları


def mean_ci(values: pd.Series) -> tuple[float, float]:
    """Ortalama ve %95 güven aralığının yarı genişliği (normal yaklaşım).

    Gözlemlerin birbirinden bağımsız olduğunu varsayar.
    """
    values = pd.Series(values).dropna()
    return values.mean(), 1.96 * values.std(ddof=1) / np.sqrt(len(values))


def cluster_bootstrap_ci(
    sums: pd.DataFrame, stat: Callable[[pd.DataFrame], pd.Series], n_boot: int = 2000, seed: int = 0
) -> tuple[float, float]:
    """Küme bootstrap ile %95 yüzdelik güven aralığı.

    Gözlemler tek tek değil, kümeler halinde (örneğin takım-sezon) yerine konarak
    yeniden örneklenir; aynı kümedeki gözlemlerin birbirine benzemesi aralığa yansır.
    sums: küme başına toplamlar (satır = küme). stat: toplamlardan istatistiği hesaplar.
    """
    rng = np.random.default_rng(seed)
    weights = rng.multinomial(len(sums), np.full(len(sums), 1 / len(sums)), size=n_boot)
    totals = pd.DataFrame(weights @ sums.to_numpy(dtype=float), columns=sums.columns)
    low, high = np.percentile(stat(totals), [2.5, 97.5])
    return float(low), float(high)


def quintile(values: pd.Series, ties: str = "average") -> pd.Series:
    """1-5 arası dilim.

    ties="average": eşit değerler aynı dilime düşer.
    ties="first": eşitlikler satır sırasına göre bozulur (yalnızca karşılaştırma için).
    """
    return np.ceil(values.rank(method=ties) * 5 / values.count())


# --- Soru 1: ev sahibi avantajı


def add_home_advantage(matches: pd.DataFrame) -> pd.DataFrame:
    """Maç başına puan farkını, maçın dönemini ve doluluk oranını ekler."""
    matches = matches.copy()
    matches["home_adv"] = matches["result"].map({"H": 3, "D": 0, "A": -3})
    matches["home_win"] = matches["result"] == "H"
    pandemic = in_pandemic(matches["date"])
    attendance = matches["attendance"]
    matches["period"] = np.select(
        [~pandemic & attendance.notna(), attendance == 0, pandemic & (attendance > 0)],
        [NORMAL, CLOSED, PARTIAL],
        default=UNKNOWN,
    )
    # Seyirci, ev sahibinin pandemi dışındaki ortanca seyircisine oranlanır
    baseline = matches[matches["period"] == NORMAL].groupby("home_team_id")["attendance"].median()
    matches["occupancy"] = attendance / matches["home_team_id"].map(baseline)
    return matches


def period_summary(matches: pd.DataFrame) -> pd.DataFrame:
    return matches.groupby("period").agg(
        maç=("home_adv", "size"), ev_galibiyeti=("home_win", "mean"), puan_farkı=("home_adv", "mean")
    )


def home_advantage_by_league(matches: pd.DataFrame) -> pd.DataFrame:
    """Her lig ve dönem için ortalama ev sahibi avantajı ve güven aralığı."""
    compare = matches[matches["period"].isin([NORMAL, CLOSED])]
    groups = [(ALL_LEAGUES, compare)] + [(LEAGUE_NAMES[s], g) for s, g in compare.groupby("league")]
    rows = []
    for name, group in groups:
        for period, sub in group.groupby("period"):
            mean, ci = mean_ci(sub["home_adv"])
            rows.append({"lig": name, "dönem": period, "maç": len(sub), "puan_farkı": mean, "ci": ci})
    return pd.DataFrame(rows)


def home_advantage_change(by_league: pd.DataFrame) -> pd.DataFrame:
    table = by_league.pivot(index="lig", columns="dönem", values="puan_farkı")
    table["değişim"] = table[CLOSED] - table[NORMAL]
    leagues = table.drop(ALL_LEAGUES).sort_values("değişim").index.tolist()
    return table.loc[[ALL_LEAGUES, *leagues]]


def add_occupancy_band(matches: pd.DataFrame) -> pd.DataFrame:
    """Pandemi dönemindeki maçlar, doluluk dilimiyle birlikte."""
    pandemic = matches[in_pandemic(matches["date"]) & matches["occupancy"].notna()].copy()
    bins = [-np.inf, 0, 0.25, 0.5, 0.75, np.inf]
    pandemic["doluluk"] = pd.cut(pandemic["occupancy"], bins=bins, labels=OCCUPANCY_LABELS)
    return pandemic


def home_advantage_by_occupancy(matches: pd.DataFrame) -> pd.DataFrame:
    groups = add_occupancy_band(matches).groupby("doluluk", observed=True)["home_adv"]
    table = groups.agg(maç="size", puan_farkı="mean")
    table["ci"] = groups.apply(lambda s: mean_ci(s)[1])
    return table


def home_advantage_by_season(matches: pd.DataFrame, min_matches: int = 30) -> pd.DataFrame:
    """Çok az maçlı sezon-dönem noktaları gürültülü olduğu için atılır."""
    compare = matches[matches["period"].isin([NORMAL, CLOSED])]
    trend = compare.groupby(["season", "period"])["home_adv"].agg(["mean", "size"]).reset_index()
    return trend[trend["size"] >= min_matches]


def _period_sums(
    matches: pd.DataFrame, reference: pd.Series, closed: pd.Series, clusters: list[str]
) -> pd.DataFrame:
    """Küme başına, karşılaştırma dönemi ve seyircisiz maçlar için puan farkı toplamı ve maç sayısı."""
    return (
        matches.assign(
            adv_ref=matches["home_adv"].where(reference, 0),
            n_ref=reference,
            adv_closed=matches["home_adv"].where(closed, 0),
            n_closed=closed,
        )
        .groupby(clusters)[["adv_ref", "n_ref", "adv_closed", "n_closed"]]
        .sum()
    )


def _reference_mean(t: pd.DataFrame) -> pd.Series:
    return t["adv_ref"] / t["n_ref"]


def _closed_mean(t: pd.DataFrame) -> pd.Series:
    return t["adv_closed"] / t["n_closed"]


def _drop_percent(t: pd.DataFrame) -> pd.Series:
    return 100 * (1 - _closed_mean(t) / _reference_mean(t))


def home_advantage_cluster_check(matches: pd.DataFrame) -> pd.DataFrame:
    """Bağımsızlık varsayan aralıkları üç farklı küme düzeyindeki bootstrap aralıklarıyla karşılaştırır."""
    compare = matches[matches["period"].isin([NORMAL, CLOSED])]
    is_normal, is_closed = compare["period"] == NORMAL, compare["period"] == CLOSED
    estimates = {
        NORMAL: (_reference_mean, mean_ci(compare.loc[is_normal, "home_adv"])[1]),
        CLOSED: (_closed_mean, mean_ci(compare.loc[is_closed, "home_adv"])[1]),
        "Azalma (%)": (_drop_percent, np.nan),
    }
    rows = []
    for name, (stat, naive) in estimates.items():
        row = {"ölçü": name}
        for level, clusters in CLUSTER_LEVELS.items():
            sums = _period_sums(compare, is_normal, is_closed, clusters)
            value = stat(sums.sum())
            row |= {"değer": value, "bağımsız_alt": value - naive, "bağımsız_üst": value + naive}
            row[f"{level}_alt"], row[f"{level}_üst"] = cluster_bootstrap_ci(sums, stat)
        rows.append(row)
    for label, group in add_occupancy_band(matches).groupby("doluluk", observed=True):
        value, naive = mean_ci(group["home_adv"])
        row = {"ölçü": f"Doluluk: {label}", "değer": value}
        row |= {"bağımsız_alt": value - naive, "bağımsız_üst": value + naive}
        for level, clusters in CLUSTER_LEVELS.items():
            sums = group.groupby(clusters)["home_adv"].agg(adv="sum", n="size")
            row[f"{level}_alt"], row[f"{level}_üst"] = cluster_bootstrap_ci(sums, lambda t: t["adv"] / t["n"])
        rows.append(row)
    return pd.DataFrame(rows).set_index("ölçü")


def _league_weighted_gap(t: pd.DataFrame) -> pd.Series:
    """Lig içi farkların, seyircisiz maç sayısıyla ağırlıklı ortalaması."""
    gaps, weights = [], []
    for league in t.columns.get_level_values("league").unique():
        cells = t.xs(league, axis=1, level="league")
        gaps.append((_closed_mean(cells) - _reference_mean(cells)) * cells["n_closed"])
        weights.append(cells["n_closed"])
    return sum(gaps) / sum(weights)


def closed_door_effects(matches: pd.DataFrame) -> pd.DataFrame:
    """Seyircisiz maçlardaki farkı farklı karşılaştırma dönemleriyle hesaplar.

    "lig içi" satırlarda her lig yalnızca kendisiyle karşılaştırılır; böylece liglerin
    dönemlerdeki ağırlığının farklı olması sonucu etkilemez. Aralıklar takım kümeli.

    Takım sabit etkisi bilerek kullanılmıyor: ölçü ev sahibinin gücüne de bağlı ve ligde
    kalan takımların gücü yıllar içinde değişiyor. Lig-sezon içinde güçler dengeleniyor.
    """
    closed = matches["period"] == CLOSED
    normal = matches["period"] == NORMAL
    references = {
        "Normal dönemin tamamı": normal,
        "Pandemi öncesi": normal & (matches["date"] < PANDEMIC_START),
        "Pandemi sonrası": normal & (matches["date"] >= PANDEMIC_END),
    }
    rows = []
    for name, reference in references.items():
        sample = matches[reference | closed]
        sums = _period_sums(sample, reference[sample.index], closed[sample.index], ["league", "home_team_id"])
        by_league = sums.unstack("league", fill_value=0)
        # unstack takım id'sini satırda birleştirir; aynı kulübün iki ligdeki maçları tek küme olur
        estimates = {
            "ham fark": (sums, lambda t: _closed_mean(t) - _reference_mean(t)),
            "lig içi": (by_league, _league_weighted_gap),
        }
        for method, (data, stat) in estimates.items():
            total = data.sum().to_frame().T
            low, high = cluster_bootstrap_ci(data, stat)
            rows.append(
                {
                    "karşılaştırma": name,
                    "yöntem": method,
                    "maç": int(reference.sum()),
                    "avantaj": matches.loc[reference, "home_adv"].mean(),
                    "fark": stat(total).iloc[0],
                    "alt": low,
                    "üst": high,
                }
            )
    return pd.DataFrame(rows).set_index(["karşılaştırma", "yöntem"])


# --- Soru 2: kadro yapısı


def squad_table(players: pd.DataFrame, standings: pd.DataFrame) -> pd.DataFrame:
    """Takım-sezon başına kadro ölçüleri ve maç başına puan (ppg)."""
    squad = players[players["team_complete"] & (players["appearances"] >= 1)].copy()
    squad["age_x_apps"] = squad["age"] * squad["appearances"]
    squad["apps_with_age"] = squad["appearances"].where(squad["age"].notna())
    key = ["league", "season", "team_id"]
    team = squad.groupby(key).agg(
        squad_size=("player_id", "size"),
        mean_age=("age", "mean"),
        age_x_apps=("age_x_apps", "sum"),
        apps_with_age=("apps_with_age", "sum"),
        foreign_share=("is_foreign", "mean"),
    )
    team["weighted_age"] = team.pop("age_x_apps") / team.pop("apps_with_age")
    team = team.join(standings.set_index(key)[["team", "points", "played", "rank"]])
    team["ppg"] = team["points"] / team["played"]
    return team


def standardize_within_season(team: pd.DataFrame) -> pd.DataFrame:
    """Ölçülerin ve ppg'nin lig-sezon içindeki z-puanları."""
    cols = [*METRICS, "ppg"]
    by_season = team.groupby(["league", "season"])[cols]
    return (team[cols] - by_season.transform("mean")) / by_season.transform("std")


def squad_correlations(team: pd.DataFrame) -> pd.DataFrame:
    z = standardize_within_season(team)
    groups = [(ALL_LEAGUES, z)] + [(LEAGUE_NAMES[s], g) for s, g in z.groupby("league")]
    rows = []
    for name, group in groups:
        for metric, label in METRICS.items():
            pair = group[[metric, "ppg"]].dropna()
            r = pair[metric].corr(pair["ppg"])
            half = 1.96 / np.sqrt(len(pair) - 3)  # Fisher dönüşümüyle %95 güven aralığı
            low, high = np.tanh(np.arctanh(r) - half), np.tanh(np.arctanh(r) + half)
            rows.append({"lig": name, "ölçü": label, "r": r, "n": len(pair), "alt": low, "üst": high})
    return pd.DataFrame(rows)


def correlation_table(correlations: pd.DataFrame) -> pd.DataFrame:
    table = correlations.pivot(index="lig", columns="ölçü", values="r")[list(METRICS.values())]
    return table.loc[[ALL_LEAGUES, *LEAGUE_NAMES.values()]]


def within_team_correlations(team: pd.DataFrame) -> pd.DataFrame:
    """Takımlar arası ve takım içi korelasyon (takım sabit etkisi), takım kümeli aralıklarla.

    Takım içi satırda her takım kendi sezonlarının ortalamasıyla karşılaştırılır; kulübün
    kalıcı özellikleri (bütçe, altyapı, şehir) ayıklanmış olur.
    """
    z = standardize_within_season(team)
    clusters = ["league", "team_id"]
    rows = []
    for metric in QUINTILE_METRICS:
        pair = z[[metric, "ppg"]].dropna()
        for method, data in [("ham", pair), ("takım içi", pair - pair.groupby(clusters).transform("mean"))]:
            x, y = data[metric], data["ppg"]
            sums = pd.DataFrame({"xy": x * y, "xx": x**2, "yy": y**2}).groupby(clusters).sum()

            def corr(t: pd.DataFrame) -> pd.Series:
                return t["xy"] / np.sqrt(t["xx"] * t["yy"])

            low, high = cluster_bootstrap_ci(sums, corr)
            rows.append(
                {"ölçü": METRICS[metric], "yöntem": method, "r": corr(sums.sum()), "alt": low, "üst": high}
            )
    return pd.DataFrame(rows).set_index(["ölçü", "yöntem"])


def _season_quintiles(team: pd.DataFrame, metric: str, ties: str = "average") -> pd.Series:
    return team.groupby(["league", "season"])[metric].transform(quintile, ties=ties)


def squad_quintiles(team: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Her ölçü için lig-sezon içi dilimlerin ortalama ppg'si ve güven aralığı."""
    result = {}
    for metric in QUINTILE_METRICS:
        groups = team.groupby(_season_quintiles(team, metric))["ppg"]
        table = groups.agg(ortalama="mean", n="size")
        table["ci"] = groups.apply(lambda s: mean_ci(s)[1])
        table.index = table.index.astype(int).rename("dilim")
        result[METRICS[metric]] = table
    return result


def tie_check(team: pd.DataFrame) -> pd.DataFrame:
    """Eşitlikleri satır sırasına göre bozmak dilimleri ne kadar değiştirirdi?"""
    rows = {}
    for metric in QUINTILE_METRICS:
        together, by_order = _season_quintiles(team, metric), _season_quintiles(team, metric, ties="first")
        a, b = (team.groupby(bucket)["ppg"].mean() for bucket in (together, by_order))
        rows[METRICS[metric]] = {
            "dilimi değişen takım (%)": 100 * (together != by_order)[together.notna()].mean(),
            "en düşük dilim: eşitler birlikte": a.iloc[0],
            "en düşük dilim: sıraya göre": b.iloc[0],
            "en yüksek dilim: eşitler birlikte": a.iloc[-1],
            "en yüksek dilim: sıraya göre": b.iloc[-1],
        }
    return pd.DataFrame(rows).T


def quintile_gap_check(team: pd.DataFrame) -> pd.DataFrame:
    """En yüksek ve en düşük dilim arasındaki fark: bağımsız ve takım kümeli aralıklar."""
    rows = []
    for metric in QUINTILE_METRICS:
        bucket = _season_quintiles(team, metric)
        low_q, high_q = bucket == 1, bucket == 5
        sums = (
            team.assign(
                ppg_low=team["ppg"].where(low_q, 0),
                n_low=low_q,
                ppg_high=team["ppg"].where(high_q, 0),
                n_high=high_q,
            )
            .groupby(["league", "team_id"])[["ppg_low", "n_low", "ppg_high", "n_high"]]
            .sum()
        )

        def gap(t: pd.DataFrame) -> pd.Series:
            return t["ppg_high"] / t["n_high"] - t["ppg_low"] / t["n_low"]

        value = gap(sums.sum())
        # iki bağımsız ortalamanın farkı
        naive = np.hypot(mean_ci(team.loc[low_q, "ppg"])[1], mean_ci(team.loc[high_q, "ppg"])[1])
        low, high = cluster_bootstrap_ci(sums, gap)
        rows.append(
            {
                "ölçü": METRICS[metric],
                "fark": value,
                "bağımsız_alt": value - naive,
                "bağımsız_üst": value + naive,
                "küme_alt": low,
                "küme_üst": high,
            }
        )
    return pd.DataFrame(rows).set_index("ölçü")


# --- Soru 3: gol kralları


def add_top_scorer_flag(standings: pd.DataFrame, top_scorers: pd.DataFrame) -> pd.DataFrame:
    """Gol kralı çıkaran takım-sezonları işaretler ve lig boyutundan bağımsız sırayı ekler.

    rank_pct: 0 = şampiyon, 100 = sonuncu.
    """
    standings = standings.copy()
    key = ["league", "season", "team_id"]
    top = pd.MultiIndex.from_frame(top_scorers[key])
    standings["has_top_scorer"] = pd.MultiIndex.from_frame(standings[key]).isin(top)
    n_teams = standings.groupby(["league", "season"])["rank"].transform("size")
    standings["rank_pct"] = 100 * (standings["rank"] - 1) / (n_teams - 1)
    return standings


def paired_ranks(standings: pd.DataFrame, value: str = "rank") -> pd.DataFrame:
    """Aynı takımın gol kralı çıkardığı ve çıkarmadığı sezonların ortalama sırası."""
    key = ["league", "team_id"]
    paired = standings.groupby([*key, "has_top_scorer"])[value].mean().unstack().dropna()
    paired.columns = ["çıkarmadığı sezonlar", "çıkardığı sezonlar"]
    paired["fark"] = paired["çıkardığı sezonlar"] - paired["çıkarmadığı sezonlar"]
    names = standings.drop_duplicates(key, keep="last").set_index(key)["team"]
    paired["takım"] = [f"{names[k]} ({LEAGUE_NAMES[k[0]]})" for k in paired.index]
    return paired


def paired_summary(standings: pd.DataFrame) -> pd.DataFrame:
    """Ham ve lig boyutuna göre normalize sıra farkı: t aralığı ve Wilcoxon işaretli sıra testi."""
    rows = []
    for value, label in [("rank", "sıra"), ("rank_pct", "yüzdelik sıra (0–100)")]:
        paired = paired_ranks(standings, value)
        diff = paired["fark"]
        low, high = stats.t.interval(0.95, len(diff) - 1, loc=diff.mean(), scale=stats.sem(diff))
        rows.append(
            {
                "ölçü": label,
                "takım": len(diff),
                "çıkardığı": paired["çıkardığı sezonlar"].mean(),
                "çıkarmadığı": paired["çıkarmadığı sezonlar"].mean(),
                "fark": diff.mean(),
                "alt": low,
                "üst": high,
                "wilcoxon_p": stats.wilcoxon(diff).pvalue,
            }
        )
    return pd.DataFrame(rows).set_index("ölçü")
