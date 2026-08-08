#!/usr/bin/env python3
"""Загружает подготовленные снимки в черновик App Store Connect 2.0.0."""

from __future__ import annotations

import argparse
import base64
import json
import mimetypes
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature


ROOT = Path(__file__).resolve().parents[1]
SCREENSHOTS_ROOT = ROOT / "screenshots"
API_ROOT = "https://api.appstoreconnect.apple.com/v1"
VERSION_ID = "0e0c57c6-aca6-41c3-aceb-d719719bd72c"
SCREENSHOT_LOCALES = {
    "ru": "ru",
    "en-US": "en-US",
    "uk": "uk",
    "hr": "hr",
    "cs": "cs",
    "sk": "sk",
    # В каталоге строк Xcode использует краткий код `sl`, а метаданные
    # App Store Connect принимают словенскую локализацию только как `sl-SI`.
    "sl-SI": "sl",
}
DISPLAY_TYPES = {
    "iphone-6.5": "APP_IPHONE_65",
    # App Store Connect использует историческое имя набора 12,9 дюйма и для
    # обязательных вертикальных снимков 13-дюймового iPad размером 2064×2752.
    "ipad-13": "APP_IPAD_PRO_3GEN_129",
}
UPLOAD_TIMEOUT_SECONDS = 180
POLL_INTERVAL_SECONDS = 3
RETRY_COUNT = 5
API_REQUEST_TIMEOUT_SECONDS = 60


class AppStoreConnectError(RuntimeError):
    """Ошибка запроса к App Store Connect с безопасным текстом ответа."""


@dataclass(frozen=True)
class Credentials:
    issuer_id: str
    key_id: str
    private_key_path: Path


def base64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def create_token(credentials: Credentials) -> str:
    issued_at = int(time.time())
    header = {"alg": "ES256", "kid": credentials.key_id, "typ": "JWT"}
    payload = {
        "iss": credentials.issuer_id,
        "iat": issued_at,
        "exp": issued_at + 19 * 60,
        "aud": "appstoreconnect-v1",
    }
    encoded_header = base64url(json.dumps(header, separators=(",", ":")).encode())
    encoded_payload = base64url(json.dumps(payload, separators=(",", ":")).encode())
    signing_input = f"{encoded_header}.{encoded_payload}".encode("ascii")

    private_key = serialization.load_pem_private_key(
        credentials.private_key_path.read_bytes(),
        password=None,
    )
    der_signature = private_key.sign(signing_input, ec.ECDSA(hashes.SHA256()))
    first, second = decode_dss_signature(der_signature)
    raw_signature = first.to_bytes(32, "big") + second.to_bytes(32, "big")
    return f"{encoded_header}.{encoded_payload}.{base64url(raw_signature)}"


class AppStoreConnectClient:
    def __init__(self, credentials: Credentials) -> None:
        self.credentials = credentials
        self.token = create_token(credentials)
        self.token_created_at = time.monotonic()

    def refresh_token_if_needed(self) -> None:
        if time.monotonic() - self.token_created_at > 15 * 60:
            self.token = create_token(self.credentials)
            self.token_created_at = time.monotonic()

    def request(
        self,
        method: str,
        path: str,
        payload: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        self.refresh_token_if_needed()
        data = None if payload is None else json.dumps(payload).encode("utf-8")
        headers = {
            "Authorization": f"Bearer {self.token}",
            "Accept": "application/json",
        }
        if data is not None:
            headers["Content-Type"] = "application/json"

        url = path if path.startswith("https://") else f"{API_ROOT}{path}"

        for attempt in range(RETRY_COUNT):
            request = urllib.request.Request(url, data=data, headers=headers, method=method)
            try:
                with urllib.request.urlopen(
                    request,
                    timeout=API_REQUEST_TIMEOUT_SECONDS,
                ) as response:
                    body = response.read()
                    return {} if not body else json.loads(body)
            except urllib.error.HTTPError as error:
                body = error.read().decode("utf-8", errors="replace")
                if error.code == 429 or 500 <= error.code < 600:
                    if attempt + 1 < RETRY_COUNT:
                        retry_after = int(error.headers.get("Retry-After", "0") or 0)
                        time.sleep(max(retry_after, 2 ** attempt))
                        continue
                try:
                    details = json.loads(body)
                    messages = [
                        item.get("detail") or item.get("title") or str(item)
                        for item in details.get("errors", [])
                    ]
                    safe_body = "; ".join(messages) or body
                except json.JSONDecodeError:
                    safe_body = body
                raise AppStoreConnectError(
                    f"App Store Connect вернул HTTP {error.code}: {safe_body}"
                ) from error
            except urllib.error.URLError as error:
                if attempt + 1 < RETRY_COUNT:
                    time.sleep(2 ** attempt)
                    continue
                raise AppStoreConnectError(f"Сетевая ошибка: {error.reason}") from error

        raise AppStoreConnectError("Не удалось выполнить запрос после повторных попыток")

    def upload_operation(self, operation: dict[str, Any], file_path: Path) -> None:
        offset = int(operation["offset"])
        length = int(operation["length"])
        with file_path.open("rb") as stream:
            stream.seek(offset)
            data = stream.read(length)
        assert len(data) == length, f"Не удалось прочитать часть файла {file_path}"

        headers = {
            header["name"]: header["value"]
            for header in operation.get("requestHeaders", [])
        }
        headers.setdefault("Content-Type", mimetypes.guess_type(file_path.name)[0] or "image/png")
        request = urllib.request.Request(
            operation["url"],
            data=data,
            headers=headers,
            method=operation.get("method", "PUT"),
        )
        try:
            with urllib.request.urlopen(request, timeout=120) as response:
                response.read()
        except urllib.error.HTTPError as error:
            body = error.read().decode("utf-8", errors="replace")
            raise AppStoreConnectError(
                f"Хранилище снимков вернуло HTTP {error.code}: {body[:500]}"
            ) from error


def collect_all_pages(
    client: AppStoreConnectClient,
    path: str,
) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    next_path: str | None = path

    while next_path:
        response = client.request("GET", next_path)
        items.extend(response.get("data", []))
        next_path = response.get("links", {}).get("next")

    return items


def version_localizations(client: AppStoreConnectClient) -> dict[str, str]:
    resources = collect_all_pages(
        client,
        f"/appStoreVersions/{VERSION_ID}/appStoreVersionLocalizations?limit=200",
    )
    return {
        resource["attributes"]["locale"]: resource["id"]
        for resource in resources
    }


def screenshot_sets(
    client: AppStoreConnectClient,
    localization_id: str,
) -> list[dict[str, Any]]:
    return collect_all_pages(
        client,
        f"/appStoreVersionLocalizations/{localization_id}/appScreenshotSets?limit=200",
    )


def screenshots(
    client: AppStoreConnectClient,
    screenshot_set_id: str,
) -> list[dict[str, Any]]:
    return collect_all_pages(
        client,
        f"/appScreenshotSets/{screenshot_set_id}/appScreenshots?limit=200",
    )


def create_screenshot_set(
    client: AppStoreConnectClient,
    localization_id: str,
    display_type: str,
) -> str:
    payload = {
        "data": {
            "type": "appScreenshotSets",
            "attributes": {"screenshotDisplayType": display_type},
            "relationships": {
                "appStoreVersionLocalization": {
                    "data": {
                        "type": "appStoreVersionLocalizations",
                        "id": localization_id,
                    }
                }
            },
        }
    }
    return client.request("POST", "/appScreenshotSets", payload)["data"]["id"]


def reserve_screenshot(
    client: AppStoreConnectClient,
    screenshot_set_id: str,
    file_path: Path,
) -> dict[str, Any]:
    payload = {
        "data": {
            "type": "appScreenshots",
            "attributes": {
                "fileName": file_path.name,
                "fileSize": file_path.stat().st_size,
            },
            "relationships": {
                "appScreenshotSet": {
                    "data": {
                        "type": "appScreenshotSets",
                        "id": screenshot_set_id,
                    }
                }
            },
        }
    }
    return client.request("POST", "/appScreenshots", payload)["data"]


def wait_for_processing(
    client: AppStoreConnectClient,
    screenshot_id: str,
    file_name: str,
) -> None:
    deadline = time.monotonic() + UPLOAD_TIMEOUT_SECONDS

    while time.monotonic() < deadline:
        resource = client.request("GET", f"/appScreenshots/{screenshot_id}")["data"]
        state = resource.get("attributes", {}).get("assetDeliveryState", {})
        status = state.get("state")
        if status in {"COMPLETE", "UPLOAD_COMPLETE"}:
            return
        if status in {"FAILED", "ERROR"}:
            errors = state.get("errors") or []
            raise AppStoreConnectError(f"Обработка {file_name} завершилась ошибкой: {errors}")
        time.sleep(POLL_INTERVAL_SECONDS)

    raise AppStoreConnectError(f"Истекло время ожидания обработки {file_name}")


def upload_file(
    client: AppStoreConnectClient,
    screenshot_set_id: str,
    file_path: Path,
) -> None:
    reserved = reserve_screenshot(client, screenshot_set_id, file_path)
    screenshot_id = reserved["id"]
    operations = reserved.get("attributes", {}).get("uploadOperations", [])
    if not operations:
        raise AppStoreConnectError(f"Для {file_path.name} не получены операции загрузки")

    for operation in operations:
        client.upload_operation(operation, file_path)

    client.request(
        "PATCH",
        f"/appScreenshots/{screenshot_id}",
        {
            "data": {
                "type": "appScreenshots",
                "id": screenshot_id,
                "attributes": {"uploaded": True},
            }
        },
    )
    wait_for_processing(client, screenshot_id, file_path.name)


def print_status(client: AppStoreConnectClient) -> None:
    localizations = version_localizations(client)
    for locale in sorted(localizations):
        sets = screenshot_sets(client, localizations[locale])
        descriptions = []
        for item in sets:
            display_type = item.get("attributes", {}).get("screenshotDisplayType", "?")
            descriptions.append(f"{display_type}: {len(screenshots(client, item['id']))}")
        print(f"{locale}: {', '.join(descriptions) if descriptions else 'нет снимков'}")


def upload_all(
    client: AppStoreConnectClient,
    replace: bool,
    clear_other_sizes: bool,
    locale: str | None,
) -> None:
    localizations = version_localizations(client)
    selected_locales = (
        {locale: SCREENSHOT_LOCALES[locale]}
        if locale is not None
        else SCREENSHOT_LOCALES
    )
    missing = set(selected_locales) - set(localizations)
    if missing:
        raise AppStoreConnectError(f"Нет локализаций версии: {', '.join(sorted(missing))}")

    for locale, source_locale in selected_locales.items():
        localization_id = localizations[locale]
        existing_sets = screenshot_sets(client, localization_id)
        target_display_types = set(DISPLAY_TYPES.values())

        for device_directory, display_type in DISPLAY_TYPES.items():
            matching_sets = [
                item
                for item in existing_sets
                if item.get("attributes", {}).get("screenshotDisplayType") == display_type
            ]
            if matching_sets:
                screenshot_set_id = matching_sets[0]["id"]
            else:
                screenshot_set_id = create_screenshot_set(
                    client,
                    localization_id,
                    display_type,
                )

            existing_screenshots = screenshots(client, screenshot_set_id)
            if existing_screenshots and not replace:
                raise AppStoreConnectError(
                    f"В наборе {locale}/{device_directory} уже есть снимки; "
                    "для замены нужен параметр --replace"
                )
            source_directory = SCREENSHOTS_ROOT / source_locale / device_directory
            for file_path in sorted(source_directory.glob("*.png")):
                print(f"Загрузка {locale}/{device_directory}/{file_path.name}", flush=True)
                upload_file(client, screenshot_set_id, file_path)

            # Старые материалы удаляются только после успешной обработки нового
            # комплекта, чтобы сетевой сбой не оставил локаль без снимков.
            if replace:
                for screenshot in existing_screenshots:
                    client.request("DELETE", f"/appScreenshots/{screenshot['id']}")

        if replace and clear_other_sizes:
            for screenshot_set in existing_sets:
                display_type = screenshot_set.get("attributes", {}).get(
                    "screenshotDisplayType"
                )
                if display_type in target_display_types:
                    continue
                for screenshot in screenshots(client, screenshot_set["id"]):
                    print(f"Удаление прежнего набора {locale}/{display_type}", flush=True)
                    client.request("DELETE", f"/appScreenshots/{screenshot['id']}")


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--issuer-id", required=True)
    parser.add_argument("--key-id", required=True)
    parser.add_argument("--private-key-path", type=Path, required=True)
    parser.add_argument("--list", action="store_true", dest="list_only")
    parser.add_argument("--upload", action="store_true")
    parser.add_argument("--replace", action="store_true")
    parser.add_argument("--clear-other-sizes", action="store_true")
    parser.add_argument("--locale", choices=tuple(SCREENSHOT_LOCALES))
    parser.add_argument("--confirm-upload", choices=("UPLOAD",))
    return parser.parse_args()


def main() -> None:
    arguments = parse_arguments()
    credentials = Credentials(
        issuer_id=arguments.issuer_id,
        key_id=arguments.key_id,
        private_key_path=arguments.private_key_path.expanduser().resolve(),
    )
    client = AppStoreConnectClient(credentials)

    if arguments.list_only:
        print_status(client)
        return

    if arguments.upload:
        if arguments.confirm_upload != "UPLOAD":
            raise SystemExit("Для загрузки требуется --confirm-upload UPLOAD")
        upload_all(
            client,
            replace=arguments.replace,
            clear_other_sizes=arguments.clear_other_sizes,
            locale=arguments.locale,
        )
        print_status(client)
        return

    raise SystemExit("Укажите --list или --upload")


if __name__ == "__main__":
    main()
