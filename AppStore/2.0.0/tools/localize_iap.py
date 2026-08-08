#!/usr/bin/env python3
"""Добавляет локализации расходуемой покупки в App Store Connect."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

import upload_screenshots
from upload_screenshots import (
    AppStoreConnectClient,
    AppStoreConnectError,
    Credentials,
    collect_all_pages,
)


APP_ID = "6444811224"
API_V2_ROOT = "https://api.appstoreconnect.apple.com/v2"
PRODUCT_ID = "software.kanunnikoff.GlagolitsaKeyboard.Products.Tip"
PURCHASE_TYPE = "CONSUMABLE"
EDITABLE_VERSION_STATE = "PREPARE_FOR_SUBMISSION"
IAP_REQUEST_TIMEOUT_SECONDS = 12
IAP_RETRY_COUNT = 2
TARGET_LOCALIZATIONS = {
    "cs": {
        "name": "Spropitné",
        "description": "Podpora vývoje aplikace",
    },
    "hr": {
        "name": "Napojnica",
        "description": "Podrška razvoju aplikacije",
    },
    "sk": {
        "name": "Prepitné",
        "description": "Podpora vývoja aplikácie",
    },
    "sl-SI": {
        "name": "Napitnina",
        "description": "Podpora razvoja aplikacije",
    },
    "uk": {
        "name": "Чайові",
        "description": "Підтримка розробки застосунку",
    },
}


def list_purchases(client: AppStoreConnectClient) -> list[dict[str, Any]]:
    """Возвращает покупки приложения из нового раздела API."""
    return collect_all_pages(
        client,
        f"/apps/{APP_ID}/inAppPurchasesV2?limit=200",
    )


def list_versions(
    client: AppStoreConnectClient,
    purchase_id: str,
) -> list[dict[str, Any]]:
    return collect_all_pages(
        client,
        f"{API_V2_ROOT}/inAppPurchases/{purchase_id}/versions?limit=200",
    )


def list_version_localizations(
    client: AppStoreConnectClient,
    version_id: str,
) -> list[dict[str, Any]]:
    return collect_all_pages(
        client,
        f"/inAppPurchaseVersions/{version_id}/localizations?limit=200",
    )


def editable_purchase_version(client: AppStoreConnectClient) -> dict[str, Any]:
    matching_purchases = []
    for purchase in list_purchases(client):
        attributes = purchase.get("attributes", {})
        if (
            attributes.get("productId") == PRODUCT_ID
            and attributes.get("inAppPurchaseType") == PURCHASE_TYPE
        ):
            matching_purchases.append(purchase)

    if len(matching_purchases) != 1:
        raise AppStoreConnectError(
            f"Ожидалась одна расходуемая покупка {PRODUCT_ID}, "
            f"найдено: {len(matching_purchases)}"
        )

    versions = list_versions(client, matching_purchases[0]["id"])
    editable_versions = [
        version
        for version in versions
        if version.get("attributes", {}).get("state") == EDITABLE_VERSION_STATE
    ]
    if len(editable_versions) != 1:
        raise AppStoreConnectError(
            "Ожидалась одна редактируемая версия покупки, "
            f"найдено: {len(editable_versions)}"
        )

    return editable_versions[0]


def localizations_by_locale(
    client: AppStoreConnectClient,
    version_id: str,
) -> dict[str, dict[str, Any]]:
    return {
        localization.get("attributes", {}).get("locale", ""): localization
        for localization in list_version_localizations(client, version_id)
    }


def print_status(client: AppStoreConnectClient) -> None:
    version = editable_purchase_version(client)
    localizations = localizations_by_locale(client, version["id"])
    print(f"Версия покупки: {version.get('attributes', {}).get('version')}")
    for locale in sorted(localizations):
        attributes = localizations[locale].get("attributes", {})
        print(
            f"{locale}: {attributes.get('name')} — {attributes.get('description')}"
        )


def create_localization(
    client: AppStoreConnectClient,
    version_id: str,
    locale: str,
    name: str,
    description: str,
) -> None:
    payload = {
        "data": {
            "type": "inAppPurchaseLocalizations",
            "attributes": {
                "locale": locale,
                "name": name,
                "description": description,
            },
            "relationships": {
                "version": {
                    "data": {
                        "type": "inAppPurchaseVersions",
                        "id": version_id,
                    }
                }
            },
        }
    }
    client.request(
        "POST",
        f"{API_V2_ROOT}/inAppPurchaseLocalizations",
        payload,
    )


def save_missing_localizations(client: AppStoreConnectClient) -> None:
    version = editable_purchase_version(client)
    existing = localizations_by_locale(client, version["id"])

    for locale, translation in TARGET_LOCALIZATIONS.items():
        if locale in existing:
            print(f"{locale}: уже существует, пропускаю")
            continue

        print(f"{locale}: добавление", flush=True)
        create_localization(
            client=client,
            version_id=version["id"],
            locale=locale,
            name=translation["name"],
            description=translation["description"],
        )


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--issuer-id", required=True)
    parser.add_argument("--key-id", required=True)
    parser.add_argument("--private-key-path", type=Path, required=True)
    parser.add_argument("--list", action="store_true", dest="list_only")
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--confirm-save", choices=("SAVE",))
    return parser.parse_args()


def main() -> None:
    arguments = parse_arguments()
    # Для небольших запросов к карточке покупки не нужны долгие сетевые
    # ожидания: при недоступности Apple лучше быстро и безопасно повторить их.
    upload_screenshots.API_REQUEST_TIMEOUT_SECONDS = IAP_REQUEST_TIMEOUT_SECONDS
    upload_screenshots.RETRY_COUNT = IAP_RETRY_COUNT
    credentials = Credentials(
        issuer_id=arguments.issuer_id,
        key_id=arguments.key_id,
        private_key_path=arguments.private_key_path.expanduser().resolve(),
    )
    client = AppStoreConnectClient(credentials)

    try:
        if arguments.list_only:
            print_status(client)
            return

        if arguments.apply:
            if arguments.confirm_save != "SAVE":
                raise SystemExit("Для сохранения требуется --confirm-save SAVE")
            save_missing_localizations(client)
            print_status(client)
            return

        raise SystemExit("Укажите --list или --apply")
    except AppStoreConnectError as error:
        raise SystemExit(str(error)) from error


if __name__ == "__main__":
    main()
