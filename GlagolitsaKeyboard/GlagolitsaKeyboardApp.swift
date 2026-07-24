//
//  GlagolitsaKeyboardApp.swift
//  GlagolitsaKeyboard
//
//  Created by Дмитрiй Канунниковъ on 09.07.2022.
//

import SwiftUI

/// Описывает точку входа и корневую сцену основного приложения.
@main
struct GlagolitsaKeyboardApp: App {

    @UIApplicationDelegateAdaptor(AppDelegate.self)
    private var appDelegate

    var body: some Scene {
        WindowGroup {
            ContentView()
                .shop()
        }
    }
}
