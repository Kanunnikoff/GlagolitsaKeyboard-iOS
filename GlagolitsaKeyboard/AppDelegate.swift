//
//  AppDelegate.swift
//  GlagolitsaKeyboard
//

import FirebaseCore
import UIKit

/// Настраивает службы приложения при его запуске.
final class AppDelegate: NSObject, UIApplicationDelegate {

    /// Завершает начальную настройку приложения и подключает Firebase.
    ///
    /// - Parameters:
    ///   - application: Запускаемое приложение.
    ///   - launchOptions: Сведения о причине запуска приложения.
    /// - Returns: `true`, если запуск приложения следует продолжить.
    func application(
        _ application: UIApplication,
        didFinishLaunchingWithOptions launchOptions: [UIApplication.LaunchOptionsKey: Any]? = nil
    ) -> Bool {
        FirebaseApp.configure()

        return true
    }
}
