"""Ham tabloları temizler ve data/processed/ altına CSV olarak yazar.

Kararların gerekçeleri notebooks/01_cleaning.ipynb içinde. Kullanım: python -m saha_disi.clean
"""

import logging
from pathlib import Path

import numpy as np
import pandas as pd

from saha_disi import parse
from saha_disi.config import LEAGUES, PANDEMIC_END, PANDEMIC_START, PROCESSED_DIR, RAW_DIR, SEASONS

logger = logging.getLogger(__name__)

MAX_ATTENDANCE = 100_000  # bu liglerdeki en büyük stadyum yaklaşık 99 bin kişilik
MIN_AGE, MAX_AGE = 16, 50
UK = {"England", "Wales", "Scotland", "Northern Ireland"}

MATCH_COLS = [
    "league", "season", "match_id", "date", "home_team_id", "home_team",
    "away_team_id", "away_team", "home_goals", "away_goals", "result", "attendance",
]  # fmt: skip
STAT_COLS = [
    "rank", "played", "wins", "draws", "losses", "goals_for",
    "goals_against", "goal_diff", "deductions", "points",
]  # fmt: skip
TOP_COLS = ["league", "season", "player_id", "player", "team_id", "team", "goals", "source"]
PLAYER_COLS = [
    "league", "season", "team_id", "team", "player_id", "player", "date_of_birth", "age",
    "citizenship", "is_foreign", "position", "appearances", "team_complete",
]  # fmt: skip
TEAM_KEY = ["league", "season", "team_id"]


def in_pandemic(dates: pd.Series) -> pd.Series:
    return (dates >= PANDEMIC_START) & (dates < PANDEMIC_END)


# --- Maçlar


def convert_match_types(raw: pd.DataFrame) -> pd.DataFrame:
    matches = raw.copy()
    matches["date"] = pd.to_datetime(matches["date"], utc=True)
    for col in ["match_id", "home_team_id", "away_team_id", "home_goals", "away_goals"]:
        matches[col] = pd.to_numeric(matches[col])
    return matches


def is_regular_season(matches: pd.DataFrame) -> pd.Series:
    """Her lig-sezonda en çok maçı olan sezon tipi normal sezon sayılır."""
    by_season = matches.groupby(["league", "season"])["season_type"]
    return matches["season_type"] == by_season.transform(lambda s: s.value_counts().idxmax())


def clean_attendance(matches: pd.DataFrame) -> pd.Series:
    """Pandemi dışındaki 0'ları ve fiziksel olarak imkânsız değerleri eksik veri yapar."""
    attendance = matches["attendance"].astype("Int64")
    missing = (attendance == 0) & ~in_pandemic(matches["date"])
    return attendance.mask(missing | (attendance > MAX_ATTENDANCE))


def match_result(matches: pd.DataFrame) -> np.ndarray:
    diff = matches["home_goals"] - matches["away_goals"]
    return np.select([diff > 0, diff < 0], ["H", "A"], default="D")


def clean_matches(raw: pd.DataFrame) -> pd.DataFrame:
    matches = convert_match_types(raw)
    matches = matches[matches["season"].isin(SEASONS)]
    matches = matches[is_regular_season(matches) & matches["completed"]].copy()
    matches["attendance"] = clean_attendance(matches)
    matches["result"] = match_result(matches)
    return matches[MATCH_COLS].sort_values(["league", "date"]).reset_index(drop=True)


# --- Puan tabloları


def convert_standings_types(raw: pd.DataFrame) -> pd.DataFrame:
    standings = raw.copy()
    standings["team_id"] = pd.to_numeric(standings["team_id"])
    standings[STAT_COLS] = standings[STAT_COLS].astype(int)
    return standings


def clean_standings(raw: pd.DataFrame) -> pd.DataFrame:
    # ESPN'in deductions alanı gerçek puan silme cezalarını göstermiyor; points resmi puan
    standings = convert_standings_types(raw).drop(columns="deductions")
    return standings.sort_values(["league", "season", "rank"]).reset_index(drop=True)


# --- Gol krallığı


def convert_scorer_types(raw: pd.DataFrame) -> pd.DataFrame:
    scorers = raw.copy()
    for col in ["player_id", "team_id", "goals", "matches"]:
        scorers[col] = pd.to_numeric(scorers[col])
    return scorers


def missing_scorer_lists(scorers: pd.DataFrame) -> list[tuple[str, int]]:
    """ESPN'in gol krallığı listesi vermediği lig-sezonlar."""
    listed = set(zip(scorers["league"], scorers["season"], strict=True))
    return sorted((slug, s) for slug in LEAGUES for s in SEASONS if (slug, s) not in listed)


def clean_goal_events(raw: pd.DataFrame, matches: pd.DataFrame) -> pd.DataFrame:
    """Temizlenmiş maçlardaki gol olayları; seri penaltı atışları gol sayılmaz."""
    events = raw.copy()
    for col in ["match_id", "team_id", "player_id"]:
        events[col] = pd.to_numeric(events[col])
    return events[events["match_id"].isin(matches["match_id"]) & ~events["shootout"].astype(bool)]


def count_goals(events: pd.DataFrame) -> pd.DataFrame:
    """Oyuncu başına gol sayısı; kendi kalesine goller oyuncuya yazılmaz."""
    scored = events[~events["own_goal"].astype(bool)]
    return (
        scored.groupby(["league", "season", "player_id"])
        .agg(
            player=("player", "first"),
            goals=("match_id", "size"),
            # sezon içinde ligde takım değiştirdiyse en çok gol attığı takım
            team_id=("team_id", lambda t: t.value_counts().idxmax()),
        )
        .reset_index()
    )


def top_of(scorers: pd.DataFrame) -> pd.DataFrame:
    """Her lig-sezonda en çok gol atan oyuncu(lar); eşitlikte hepsi."""
    return scorers[scorers["goals"] == scorers.groupby(["league", "season"])["goals"].transform("max")]


def build_top_scorers(
    scorers_raw: pd.DataFrame, goals_raw: pd.DataFrame, matches: pd.DataFrame, standings: pd.DataFrame
) -> pd.DataFrame:
    """ESPN listesi olan sezonlarda listeyi, olmayanlarda maç detaylarındaki golleri kullanır."""
    scorers = convert_scorer_types(scorers_raw)
    missing = missing_scorer_lists(scorers)
    detail_top = top_of(count_goals(clean_goal_events(goals_raw, matches)))
    filled = detail_top[[k in missing for k in zip(detail_top["league"], detail_top["season"], strict=True)]]
    top = pd.concat([top_of(scorers).assign(source="espn_list"), filled.assign(source="match_details")])
    team_names = standings.set_index(TEAM_KEY)["team"]
    top["team"] = top.set_index(TEAM_KEY).index.map(team_names)
    return top[TOP_COLS].sort_values(["league", "season"]).reset_index(drop=True)


# --- Oyuncular


def roster_coverage(players: pd.DataFrame, standings: pd.DataFrame) -> pd.DataFrame:
    """Takım-sezonda maç sayısı verisi tam mı? Her maçta en az 11 oyuncu sahada olmalı."""
    coverage = (
        players.groupby(TEAM_KEY)["appearances"]
        .sum()
        .to_frame("player_apps")
        .join(standings.set_index(TEAM_KEY)["played"])
    )
    coverage["complete"] = coverage["player_apps"] >= 11 * coverage["played"]
    return coverage


def mid_season_age(players: pd.DataFrame) -> pd.Series:
    """Sezon ortasındaki yaş: Avrupa'da ikinci yılın 1 Ocak'ı, Brasileirão'da 1 Temmuz."""
    calendar = players["league"].map(lambda slug: LEAGUES[slug].get("calendar_year", False)).astype(bool)
    year = players["season"] + (~calendar).astype(int)
    mid_season = pd.to_datetime(year.astype(str) + calendar.map({True: "-07-01", False: "-01-01"}), utc=True)
    return (mid_season - pd.to_datetime(players["date_of_birth"], utc=True)).dt.days / 365.25


def domestic_countries(slug: str) -> set[str]:
    return UK if slug.startswith("eng.") else {LEAGUES[slug]["country"]}


def is_foreign(players: pd.DataFrame) -> pd.Series:
    """Uyruk lig ülkesinden farklı mı? Uyruğu bilinmeyen oyuncu için NA."""
    values = [
        pd.NA if pd.isna(c) else c not in domestic_countries(slug)
        for slug, c in zip(players["league"], players["citizenship"], strict=True)
    ]
    return pd.Series(pd.array(values, dtype="boolean"), index=players.index)


def clean_players(raw: pd.DataFrame, standings: pd.DataFrame) -> pd.DataFrame:
    players = raw.copy()
    players["appearances"] = players["appearances"].fillna(0).astype(int)
    complete = roster_coverage(players, standings)["complete"].rename("team_complete")
    players = players.join(complete, on=TEAM_KEY)
    age = mid_season_age(players)
    players["age"] = age.where(age.between(MIN_AGE, MAX_AGE)).round(2)
    players["date_of_birth"] = pd.to_datetime(players["date_of_birth"], utc=True).dt.date
    players["is_foreign"] = is_foreign(players)
    return players[PLAYER_COLS].sort_values([*TEAM_KEY, "player"]).reset_index(drop=True)


# --- Hepsi birlikte


def build_tables(raw_dir: Path = RAW_DIR) -> dict[str, pd.DataFrame]:
    matches = clean_matches(parse.matches(raw_dir))
    standings = clean_standings(parse.standings(raw_dir))
    return {
        "matches": matches,
        "standings": standings,
        "top_scorers": build_top_scorers(parse.scorers(raw_dir), parse.goals(raw_dir), matches, standings),
        "players": clean_players(parse.players(raw_dir), standings),
    }


def save_tables(tables: dict[str, pd.DataFrame], out_dir: Path = PROCESSED_DIR) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, table in tables.items():
        table.to_csv(out_dir / f"{name}.csv", index=False, lineterminator="\n")
        logger.info("%s.csv: %s satır, %s sütun", name, *table.shape)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    if not any(RAW_DIR.glob("*/matches/*.json.gz")):
        raise SystemExit("Ham veri yok. Önce: python -m saha_disi.download_data")
    save_tables(build_tables())


if __name__ == "__main__":
    main()
