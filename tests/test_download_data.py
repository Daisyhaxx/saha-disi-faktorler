import hashlib
import io
import tarfile

import pytest

from saha_disi import download_data


@pytest.fixture
def archive(monkeypatch):
    """Ağ yerine bellekteki küçük bir arşivi sunar ve özetini döndürür."""
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as tar:
        info = tarfile.TarInfo("espn/eng.1/matches/2019.json.gz")
        info.size = 4
        tar.addfile(info, io.BytesIO(b"veri"))
    data = buffer.getvalue()

    def fake_download(url, path):
        path.write_bytes(data)
        return hashlib.sha256(data).hexdigest()

    monkeypatch.setattr(download_data, "download", fake_download)
    return hashlib.sha256(data).hexdigest()


def test_installs_archive_and_leaves_no_temp_files(tmp_path, archive):
    raw = tmp_path / "raw" / "espn"
    assert download_data.install_raw_data(raw, sha256=archive)
    assert (raw / "eng.1" / "matches" / "2019.json.gz").read_bytes() == b"veri"
    assert [p.name for p in raw.parent.iterdir()] == ["espn"]


def test_rejects_archive_with_wrong_checksum(tmp_path, archive):
    raw = tmp_path / "raw" / "espn"
    with pytest.raises(ValueError, match="SHA-256"):
        download_data.install_raw_data(raw, sha256="0" * 64)
    assert list(raw.parent.iterdir()) == []


def test_existing_data_is_not_touched(tmp_path, archive):
    raw = tmp_path / "raw" / "espn"
    raw.mkdir(parents=True)
    (raw / "benim.txt").write_text("x")
    assert not download_data.install_raw_data(raw, sha256=archive)
    assert [p.name for p in raw.iterdir()] == ["benim.txt"]
