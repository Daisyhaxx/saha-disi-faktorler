"""Ham API yanıtlarını gzip'li JSON olarak okuma ve yazma."""

import gzip
import json
from pathlib import Path
from typing import Any


def save_json(data: Any, path: Path) -> None:
    # Önce geçici dosyaya yazılır, yarıda kesilen bir yazma "indirilmiş" sayılmaması için
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with gzip.open(tmp, "wt", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    tmp.replace(path)


def load_json(path: Path) -> Any:
    with gzip.open(path, "rt", encoding="utf-8") as f:
        return json.load(f)
