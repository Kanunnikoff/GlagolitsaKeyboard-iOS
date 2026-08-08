#!/usr/bin/env python3
"""Проверяет комплект снимков перед загрузкой в App Store Connect."""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path

from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
MANIFEST_PATH = ROOT / "screenshots-manifest.json"
EXPECTED_LOCALES = {"be", "bg", "cs", "en-US", "hr", "mk", "ru", "sk", "sl", "uk"}
EXPECTED_SIZES = {
    "iphone-6.5": (1242, 2688),
    "ipad-13": (2064, 2752),
}
EXPECTED_SCREENSHOT_COUNT = len(EXPECTED_LOCALES) * len(EXPECTED_SIZES) * 2
MAX_FILE_SIZE_BYTES = 10 * 1024 * 1024


def sha256(path: Path) -> str:
    digest = hashlib.sha256(path.read_bytes())
    return digest.hexdigest()


def main() -> None:
    entries = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    assert len(entries) == EXPECTED_SCREENSHOT_COUNT, (
        f"Ожидалось {EXPECTED_SCREENSHOT_COUNT} снимков, найдено {len(entries)}"
    )

    locale_counts: Counter[str] = Counter()
    checksums: set[str] = set()

    for entry in entries:
        locale = entry["locale"]
        device = entry["device"]
        path = ROOT / entry["file"]
        expected_size = EXPECTED_SIZES[device]

        assert locale in EXPECTED_LOCALES, f"Неизвестная локаль: {locale}"
        assert path.is_file(), f"Нет файла: {path}"
        assert path.stat().st_size <= MAX_FILE_SIZE_BYTES, f"Файл больше 10 МБ: {path}"

        with Image.open(path) as image:
            assert image.format == "PNG", f"Неверный формат: {path}"
            assert image.mode == "RGB", f"Неверный цветовой режим: {path}"
            assert image.size == expected_size, f"Неверный размер {image.size}: {path}"

        checksum = sha256(path)
        assert checksum == entry["sha256"], f"Изменилась контрольная сумма: {path}"
        assert checksum not in checksums, f"Повторяющийся снимок: {path}"
        checksums.add(checksum)
        locale_counts[locale] += 1

    assert set(locale_counts) == EXPECTED_LOCALES, "Неполный набор локалей"
    assert set(locale_counts.values()) == {4}, "Для каждой локали должно быть четыре снимка"

    print(
        f"Проверено: {len(entries)} снимков, {len(locale_counts)} локалей, "
        f"размеры {', '.join(f'{w}×{h}' for w, h in EXPECTED_SIZES.values())}."
    )


if __name__ == "__main__":
    main()
