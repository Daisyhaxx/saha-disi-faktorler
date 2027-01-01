"""Ham veri arşivini GitHub Release'ten indirip data/raw/espn/ altına açar.

Kullanım: python -m saha_disi.download_data
"""

import hashlib
import logging
import tarfile
import tempfile
from pathlib import Path

import requests

from saha_disi.config import RAW_DIR

logger = logging.getLogger(__name__)

DATA_URL = "https://github.com/Daisyhaxx/saha-disi-faktorler/releases/download/v1.0-data/espn-raw-v1.tar.gz"
DATA_SHA256 = "adee57a711179a03accdb30ee35bbae2813e53fd47c28ff0bf432833631e3659"


def download(url: str, path: Path) -> str:
    """Dosyayı indirir ve SHA-256 özetini döndürür."""
    digest = hashlib.sha256()
    with requests.get(url, stream=True, timeout=60) as response, path.open("wb") as f:
        response.raise_for_status()
        for chunk in response.iter_content(chunk_size=1 << 20):
            f.write(chunk)
            digest.update(chunk)
    return digest.hexdigest()


def install_raw_data(raw_dir: Path = RAW_DIR, url: str = DATA_URL, sha256: str = DATA_SHA256) -> bool:
    """Arşivi kurar. Klasör doluysa hiçbir şeye dokunmaz ve False döndürür."""
    if raw_dir.exists() and any(raw_dir.iterdir()):
        return False
    raw_dir.parent.mkdir(parents=True, exist_ok=True)
    # Aynı diskte geçici klasör: yarıda kesilen bir kurulum tamamlanmış sayılmaz
    with tempfile.TemporaryDirectory(dir=raw_dir.parent) as tmp:
        archive = Path(tmp) / "raw.tar.gz"
        actual = download(url, archive)
        if actual != sha256:
            raise ValueError(f"İndirilen arşivin SHA-256 özeti tutmuyor: {actual}")
        with tarfile.open(archive) as tar:
            tar.extractall(tmp, filter="data")
        if raw_dir.exists():
            raw_dir.rmdir()
        (Path(tmp) / "espn").rename(raw_dir)
    return True


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    logger.info("Ham veri indiriliyor (56 MB)...")
    if install_raw_data():
        logger.info("Ham veri hazır: %s", RAW_DIR)
    else:
        logger.info("%s zaten dolu, dokunulmadı", RAW_DIR)


if __name__ == "__main__":
    main()
