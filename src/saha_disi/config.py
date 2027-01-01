"""Projenin ortak sabitleri: ligler, sezonlar, klasörler ve pandemi penceresi."""

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = ROOT / "data" / "raw" / "espn"
PROCESSED_DIR = ROOT / "data" / "processed"
FIGURES_DIR = ROOT / "figures"

# ESPN lig kodu -> lig bilgisi. calendar_year: sezon tek takvim yılında oynanıyor
LEAGUES = {
    "eng.1": {"name": "Premier League", "country": "England"},
    "eng.2": {"name": "Championship", "country": "England"},
    "ger.1": {"name": "Bundesliga", "country": "Germany"},
    "esp.1": {"name": "La Liga", "country": "Spain"},
    "ita.1": {"name": "Serie A", "country": "Italy"},
    "fra.1": {"name": "Ligue 1", "country": "France"},
    "ned.1": {"name": "Eredivisie", "country": "Netherlands"},
    "por.1": {"name": "Primeira Liga", "country": "Portugal"},
    "bra.1": {"name": "Brasileirão Série A", "country": "Brazil", "calendar_year": True},
}
LEAGUE_NAMES = {slug: info["name"] for slug, info in LEAGUES.items()}
SEASONS = list(range(2015, 2026))  # sezon başlangıç yılı

# Bu aralıkta seyirci sayısı 0 olan maçlar seyircisiz, dışındaki 0'lar eksik veri sayılıyor
PANDEMIC_START = pd.Timestamp("2020-03-01", tz="UTC")
PANDEMIC_END = pd.Timestamp("2022-06-01", tz="UTC")  # Mayıs 2022 dahil
