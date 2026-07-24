//
//  Util.swift
//  GlagolitsaKeyboard
//
//  Created by Дмитрiй Канунниковъ on 13.09.2022.
//

#if os(iOS)
import UIKit
#elseif os(macOS)
import AppKit
#endif

/// Предоставляет вспомогательные операции, общие для поддерживаемых платформ.
struct Util {

    /// Запрещает создание экземпляров пространства вспомогательных операций.
    private init() {
    }

    /// Копирует текст в системный буфер обмена.
    ///
    /// - Parameter text: Текст для копирования.
    static func copyToClipboard(text: String) {
#if os(iOS)
        UIPasteboard.general.string = text
#elseif os(macOS)
        let pasteboard = NSPasteboard.general
        pasteboard.clearContents()
        pasteboard.setString(text, forType: .string)
#endif
    }

    /// Возвращает внутреннее имя приложения из его информационного файла.
    ///
    /// - Returns: Имя приложения или `nil`, если оно не задано.
    static func getAppName() -> String? {
        Bundle.main.infoDictionary?["CFBundleName"] as? String
    }

    /// Возвращает отображаемое имя приложения.
    ///
    /// - Returns: Отображаемое имя, внутреннее имя или запасное значение.
    static func getAppDisplayName() -> String {
        Bundle.main.infoDictionary?["CFBundleDisplayName"] as? String ?? getAppName() ?? "App Display Name"
    }

    /// Возвращает пользовательский номер версии приложения.
    ///
    /// - Returns: Значение `CFBundleShortVersionString` или пустую строку.
    static func getAppVersion() -> String {
        Bundle.main.object(forInfoDictionaryKey: "CFBundleShortVersionString") as? String ?? ""
    }

    /// Возвращает номер сборки приложения.
    ///
    /// - Returns: Значение `CFBundleVersion` или пустую строку.
    static func getAppBuild() -> String {
        let infoDictionaryKey = kCFBundleVersionKey as String
        return Bundle.main.object(forInfoDictionaryKey: infoDictionaryKey) as? String ?? ""
    }

    /// Находит имя основного файла значка в указанном пакете.
    ///
    /// - Parameter bundle: Пакет, информационный файл которого требуется прочитать.
    /// - Returns: Имя файла значка или `nil`, если значок не описан.
    static func getAppIconName(in bundle: Bundle = .main) -> String? {
        guard let icons = bundle.object(forInfoDictionaryKey: "CFBundleIcons") as? [String: Any],
              let primaryIcon = icons["CFBundlePrimaryIcon"] as? [String: Any],
              let iconFiles = primaryIcon["CFBundleIconFiles"] as? [String],
              let iconFileName = iconFiles.last else {
            return nil
        }

        return iconFileName
    }
}
