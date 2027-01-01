"""ESPN'den ham futbol verisini toplar ve data/raw/espn/ altına kaydeder.

Kullanım: python -m saha_disi.collect [--leagues eng.1 ...] [--seasons 2019 ...]
"""

import argparse
import json
import logging
import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from saha_disi.config import LEAGUES, RAW_DIR, SEASONS
from saha_disi.storage import load_json, save_json

logger = logging.getLogger(__name__)

SITE_API = "https://site.api.espn.com/apis/site/v2/sports/soccer"
STANDINGS_API = "https://site.api.espn.com/apis/v2/sports/soccer"
SLEEP_SECONDS = 1.0  # istekler arasında kısa bekleme
MATCH_LIMIT = 1000

# Yanıtı inceler; sorun varsa açıklamasını, yoksa None döndürür
Check = Callable[[dict[str, Any]], str | None]


class BadResponseError(Exception):
    """API yanıtı kontrolden geçmedi (örneğin istenenden farklı bir sezon döndü)."""


def make_session() -> requests.Session:
    session = requests.Session()
    session.headers["User-Agent"] = "Mozilla/5.0"
    # 429 ve 5xx yanıtlarında ve bağlantı hatalarında artan aralıklarla yeniden dener
    retry = Retry(total=3, backoff_factor=5, status_forcelist=[429, 500, 502, 503, 504])
    session.mount("https://", HTTPAdapter(max_retries=retry))
    return session


def standings_season(data: dict[str, Any]) -> int | None:
    children = data.get("children") or [{}]
    return children[0].get("standings", {}).get("season")


def roster_season(data: dict[str, Any]) -> int | None:
    return data.get("season", {}).get("year")


def season_check(season: int, returned_season: Callable[[dict[str, Any]], int | None]) -> Check:
    def check(data: dict[str, Any]) -> str | None:
        returned = returned_season(data)
        if returned != season:
            return f"ESPN {season} yerine {returned} sezonunu döndürdü"
        return None

    return check


def match_years(slug: str, seasons: list[int]) -> list[int]:
    """Verilen sezonların maçlarını kapsayan takvim yılları."""
    if LEAGUES[slug].get("calendar_year"):
        return sorted(set(seasons))
    return sorted({year for s in seasons for year in (s, s + 1)})


class EspnCollector:
    """İstekleri atar, yanıtları diske kaydeder, istek sayısını ve hataları tutar."""

    def __init__(
        self,
        raw_dir: Path = RAW_DIR,
        session: requests.Session | None = None,
        sleep_seconds: float = SLEEP_SECONDS,
    ) -> None:
        self.raw_dir = raw_dir
        self.session = session or make_session()
        self.sleep_seconds = sleep_seconds
        self.request_count = 0
        self.failures: list[str] = []

    def _fail(self, label: str, error: Exception) -> None:
        self.failures.append(f"{label}: {error}")
        logger.warning("%s: %s", label, error)

    def fetch_cached(
        self, path: Path, url: str, params: dict[str, Any], check: Check | None = None
    ) -> dict[str, Any]:
        """Dosya diskte varsa onu okur, yoksa API'den çeker.

        check'ten geçmeyen yeni yanıt diske yazılmaz, böylece sonraki
        çalıştırmalarda analize karışmaz.
        """
        fresh = not path.exists()
        if fresh:
            response = self.session.get(url, params=params, timeout=30)
            response.raise_for_status()
            data = response.json()
            self.request_count += 1
            time.sleep(self.sleep_seconds)
        else:
            data = load_json(path)
        problem = check(data) if check else None
        if problem:
            note = "yanıt kaydedilmedi" if fresh else "dosya önceden kaydedilmiş, silip yeniden çekin"
            raise BadResponseError(f"{path.relative_to(self.raw_dir).as_posix()}: {problem} ({note})")
        if fresh:
            save_json(data, path)
        return data

    def collect_standings(self, slug: str, season: int) -> list[str]:
        """Puan tablosunu kaydeder ve o sezonki takımların ESPN id'lerini döndürür."""
        path = self.raw_dir / slug / "standings" / f"{season}.json.gz"
        season_ok = season_check(season, standings_season)
        # Olmayan sezonda "children" hiç gelmiyor; bu durum aşağıda boş tablo olarak raporlanıyor
        data = self.fetch_cached(
            path,
            f"{STANDINGS_API}/{slug}/standings",
            {"season": season},
            check=lambda d: season_ok(d) if d.get("children") else None,
        )
        children = data.get("children", [])
        if not children:
            logger.warning("%s %s: puan tablosu boş", slug, season)
        return [e["team"]["id"] for child in children for e in child["standings"]["entries"]]

    def collect_scorers(self, slug: str, season: int) -> None:
        # Yanıt gol ve asist liderlerini birlikte içerir. Üst seviye "season" alanı
        # her zaman mevcut sezonu gösterir, sezon bilgisi dosya adından alınmalı.
        path = self.raw_dir / slug / "scorers" / f"{season}.json.gz"
        self.fetch_cached(path, f"{SITE_API}/{slug}/statistics", {"season": season})

    def collect_rosters(self, slug: str, season: int, team_ids: list[str]) -> int:
        """Kadroları kaydeder ve alınamayan kadro sayısını döndürür."""
        # Hata takım bazında yakalanır, tek bir takım sezonun geri kalanını engellemez
        missing = 0
        for team_id in team_ids:
            path = self.raw_dir / slug / "rosters" / str(season) / f"{team_id}.json.gz"
            url = f"{SITE_API}/{slug}/teams/{team_id}/roster"
            try:
                self.fetch_cached(path, url, {"season": season}, check=season_check(season, roster_season))
            except (requests.RequestException, BadResponseError) as e:
                missing += 1
                self._fail(f"{slug} {season} takım {team_id}", e)
        return missing

    def collect_matches(self, slug: str, year: int) -> None:
        path = self.raw_dir / slug / "matches" / f"{year}.json.gz"
        params = {"dates": year, "limit": MATCH_LIMIT}
        data = self.fetch_cached(path, f"{SITE_API}/{slug}/scoreboard", params)
        if len(data.get("events", [])) >= MATCH_LIMIT:
            logger.warning("%s %s: %s maç sınırına ulaşıldı, veri eksik olabilir", slug, year, MATCH_LIMIT)

    def collect_season(self, slug: str, season: int) -> None:
        try:
            team_ids = self.collect_standings(slug, season)
            self.collect_scorers(slug, season)
            missing = self.collect_rosters(slug, season, team_ids)
        except (requests.RequestException, BadResponseError, KeyError) as e:
            self._fail(f"{slug} {season}", e)
            return
        if missing:
            got = len(team_ids) - missing
            logger.warning("%s: kadrolar eksik (%s/%s alındı)", season, got, len(team_ids))
        else:
            logger.info("%s: puan tablosu, gol krallığı ve %s kadro tamam", season, len(team_ids))

    def collect_league(self, slug: str, seasons: list[int]) -> None:
        logger.info("== %s (%s)", LEAGUES[slug]["name"], slug)
        for season in seasons:
            self.collect_season(slug, season)
        years = match_years(slug, seasons)
        missing = 0
        for year in years:
            try:
                self.collect_matches(slug, year)
            except requests.RequestException as e:
                missing += 1
                self._fail(f"{slug} maçlar {year}", e)
        if missing:
            logger.warning("maçlar eksik (%s/%s takvim yılı alındı)", len(years) - missing, len(years))
        else:
            logger.info("maçlar tamam (%s takvim yılı)", len(years))

    def save_metadata(self, leagues: list[str], seasons: list[int]) -> None:
        meta = {
            "fetched_at_utc": datetime.now(UTC).isoformat(timespec="seconds"),
            "leagues": leagues,
            "seasons": seasons,
            "new_requests": self.request_count,
            "failures": self.failures,
        }
        text = json.dumps(meta, ensure_ascii=False, indent=2)
        (self.raw_dir / "_last_fetch.json").write_text(text, encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="ESPN'den ham futbol verisi toplar.")
    parser.add_argument("--leagues", nargs="+", default=list(LEAGUES), choices=list(LEAGUES))
    parser.add_argument("--seasons", nargs="+", type=int, default=SEASONS)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)-7s %(message)s")

    started = time.time()
    collector = EspnCollector()
    for slug in args.leagues:
        collector.collect_league(slug, args.seasons)
    # Çekim tarihi yalnızca yeni veri indiyse güncellenir
    if collector.request_count:
        collector.save_metadata(args.leagues, args.seasons)

    minutes = (time.time() - started) / 60
    logger.info(
        "Bitti: %s yeni istek, %.1f dk, %s hata", collector.request_count, minutes, len(collector.failures)
    )
    return 1 if collector.failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
