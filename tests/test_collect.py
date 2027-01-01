import json

import pytest
import requests

from saha_disi.collect import (
    BadResponseError,
    EspnCollector,
    make_session,
    match_years,
    season_check,
    standings_season,
)
from saha_disi.storage import load_json, save_json


class FakeResponse:
    def __init__(self, data, status=200):
        self.data, self.status = data, status

    def raise_for_status(self):
        if self.status >= 400:
            raise requests.HTTPError(f"HTTP {self.status}")

    def json(self):
        return self.data


class FakeSession:
    """İstekleri kaydeder ve sıradaki hazır yanıtı döndürür."""

    def __init__(self, *responses):
        self.responses = list(responses)
        self.calls = []

    def get(self, url, params=None, timeout=None):
        self.calls.append((url, params))
        return self.responses.pop(0)


def collector(tmp_path, *responses):
    return EspnCollector(raw_dir=tmp_path, session=FakeSession(*responses), sleep_seconds=0)


def standings(season, team_ids):
    entries = [{"team": {"id": i}} for i in team_ids]
    return {"children": [{"standings": {"season": season, "entries": entries}}]}


def roster(season):
    return {"season": {"year": season}, "athletes": []}


def test_match_years_cover_both_halves_of_european_seasons():
    assert match_years("eng.1", [2019, 2020]) == [2019, 2020, 2021]
    assert match_years("bra.1", [2020, 2019, 2019]) == [2019, 2020]


@pytest.mark.parametrize("data", [{}, {"children": []}, {"children": [{}]}])
def test_standings_season_is_none_when_fields_are_missing(data):
    assert standings_season(data) is None


def test_season_check_describes_the_mismatch():
    check = season_check(2019, standings_season)
    assert check(standings(2019, [])) is None
    assert "2019 yerine 2024" in check(standings(2024, []))


def test_save_json_round_trip_leaves_no_temp_file(tmp_path):
    path = tmp_path / "a" / "b.json.gz"
    save_json({"ad": "Şampiyon"}, path)
    assert load_json(path) == {"ad": "Şampiyon"}
    assert [p.name for p in path.parent.iterdir()] == ["b.json.gz"]


def test_second_fetch_reads_from_disk(tmp_path):
    c = collector(tmp_path, FakeResponse({"x": 1}))
    path = tmp_path / "x.json.gz"
    assert c.fetch_cached(path, "url", {}) == c.fetch_cached(path, "url", {}) == {"x": 1}
    assert c.request_count == len(c.session.calls) == 1


def test_http_error_is_not_cached(tmp_path):
    c = collector(tmp_path, FakeResponse({}, status=500))
    with pytest.raises(requests.HTTPError):
        c.fetch_cached(tmp_path / "x.json.gz", "url", {})
    assert not (tmp_path / "x.json.gz").exists()


def test_wrong_season_is_rejected_and_not_cached(tmp_path):
    c = collector(tmp_path, FakeResponse(standings(2024, ["1"])))
    with pytest.raises(BadResponseError, match="yanıt kaydedilmedi"):
        c.collect_standings("eng.1", 2019)
    assert not list(tmp_path.rglob("*.gz"))


def test_wrong_season_already_on_disk_is_reported(tmp_path):
    save_json(standings(2024, ["1"]), tmp_path / "eng.1" / "standings" / "2019.json.gz")
    with pytest.raises(BadResponseError, match="önceden kaydedilmiş"):
        collector(tmp_path).collect_standings("eng.1", 2019)


def test_empty_standings_give_no_teams(tmp_path):
    assert collector(tmp_path, FakeResponse({})).collect_standings("eng.1", 2019) == []


def test_one_failed_roster_does_not_stop_the_others(tmp_path, caplog):
    responses = [standings(2019, ["1", "2", "3"]), {}, roster(2019), roster(2024), roster(2019)]
    c = collector(tmp_path, *map(FakeResponse, responses))
    c.collect_season("eng.1", 2019)
    assert len(c.failures) == 1 and "takım 2" in c.failures[0]
    assert "kadrolar eksik (2/3 alındı)" in caplog.text


def test_malformed_standings_are_a_failure_not_a_crash(tmp_path):
    c = collector(tmp_path, FakeResponse({"children": [{"standings": {"season": 2019}}]}))
    c.collect_season("eng.1", 2019)
    assert len(c.failures) == 1


def test_collectors_do_not_share_state(tmp_path):
    first = collector(tmp_path, FakeResponse({"x": 1}))
    first.fetch_cached(tmp_path / "x.json.gz", "url", {})
    first.failures.append("hata")
    second = collector(tmp_path)
    assert second.request_count == 0 and second.failures == []


def test_metadata_records_the_run(tmp_path):
    c = collector(tmp_path)
    c.save_metadata(["eng.1"], [2019])
    meta = json.loads((tmp_path / "_last_fetch.json").read_text(encoding="utf-8"))
    assert meta["leagues"] == ["eng.1"] and meta["new_requests"] == 0


def test_session_retries_rate_limits_and_server_errors():
    retry = make_session().get_adapter("https://example.com").max_retries
    assert retry.total == 3 and {429, 503} <= set(retry.status_forcelist)
