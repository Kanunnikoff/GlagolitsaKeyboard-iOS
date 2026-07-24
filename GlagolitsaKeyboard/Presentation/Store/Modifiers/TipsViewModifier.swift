//
//  TipsViewModifier.swift
//  GlagolitsaKeyboard
//

import SwiftUI

/// Показывает результат покупки чаевых поверх текущего представления.
struct TipsViewModifier: ViewModifier {

    @ObservedObject var purchaseController: TipPurchaseController

    /// Добавляет уведомления об успешной и неудачной покупке.
    ///
    /// - Parameter content: Представление, к которому применяется модификатор.
    /// - Returns: Представление с индикатором успеха и сообщением об ошибке.
    func body(content: Content) -> some View {
        content
            .overlay(alignment: .bottom) {
                if purchaseController.isSuccessIndicatorVisible {
                    DoneIndicatorView(
                        message: "Thank you very much for your support!",
                        startImageName: "dollarsign",
                        endImageName: "heart.fill"
                    )
                }
            }
            .alert(
                "Error",
                isPresented: $purchaseController.isErrorAlertVisible,
                actions: {
                    Button("OK", role: .cancel) {
                    }
                },
                message: {
                    Text("I truly appreciate your wish to support the project, but the purchase could not be completed. Please try again later.")
                }
            )
    }
}

extension View {

    /// Подключает отображение результата покупки чаевых.
    ///
    /// - Parameter purchaseController: Контроллер, предоставляющий состояние покупки.
    /// - Returns: Представление с уведомлениями о результате покупки.
    func tips(purchaseController: TipPurchaseController) -> some View {
        modifier(TipsViewModifier(purchaseController: purchaseController))
    }
}
