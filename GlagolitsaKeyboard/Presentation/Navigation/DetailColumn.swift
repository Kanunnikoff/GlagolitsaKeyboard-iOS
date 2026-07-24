//
//  DetailColumn.swift
//  GlagolitsaKeyboard
//
//  Created by Дмитрiй Канунниковъ on 13.09.2022.
//

import SwiftUI

/// Отображает страницу, выбранную в боковой панели.
struct DetailColumn: View {

    @Binding var selection: SidebarItem?

    var body: some View {
        switch selection ?? .main {
            case .main:
                MainView()

            case .alphabet:
                AlphabetView()

            case .settings:
                SettingsView()

            case .about:
                AboutView()
        }
    }
}

/// Предоставляет предварительный просмотр столбца с выбранной страницей.
struct DetailColumn_Previews: PreviewProvider {

    /// Хранит изменяемое состояние выбора для предварительного просмотра.
    struct Preview: View {

        @State private var selection: SidebarItem? = .main

        var body: some View {
            DetailColumn(selection: $selection)
        }
    }

    static var previews: some View {
        Preview()
    }
}
