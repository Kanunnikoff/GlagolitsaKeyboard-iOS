//
//  ShopViewModifier.swift
//  GlagolitsaKeyboard
//

import SwiftUI

/// Подключает наблюдение за транзакциями StoreKit к жизненному циклу представления.
struct ShopViewModifier: ViewModifier {

    /// Запускает обработку новых и незавершённых транзакций.
    ///
    /// - Parameter content: Представление, к которому применяется модификатор.
    /// - Returns: Представление с задачей наблюдения за транзакциями.
    func body(content: Content) -> some View {
        content
            .task {
                await PurchaseManager.shared.startObservingTransactions()
                await PurchaseManager.shared.processUnfinishedTransactions()
            }
    }
}

extension View {

    /// Подключает обработку транзакций StoreKit.
    ///
    /// - Returns: Представление с настроенным наблюдением за покупками.
    func shop() -> some View {
        modifier(ShopViewModifier())
    }
}
