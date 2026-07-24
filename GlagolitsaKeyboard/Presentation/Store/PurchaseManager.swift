//
//  PurchaseManager.swift
//  GlagolitsaKeyboard
//

import FirebaseAnalytics
import Foundation
import OSLog
import StoreKit

/// Описывает результат попытки купить расходуемый товар.
enum ConsumablePurchaseResult: Equatable {

    case purchased
    case pending
    case cancelled
}

/// Описывает ошибки загрузки, покупки и проверки товара.
enum PurchaseManagerError: LocalizedError {

    case productNotFound
    case unverifiedTransaction
    case unknownPurchaseResult

    var errorDescription: String? {
        switch self {
            case .productNotFound:
                return String(localized: "The product is temporarily unavailable. Please try again later.")

            case .unverifiedTransaction:
                return String(localized: "The purchase could not be verified.")

            case .unknownPurchaseResult:
                return String(localized: "The purchase result could not be determined.")
        }
    }
}

/// Последовательно обрабатывает покупки и обновления транзакций StoreKit.
actor PurchaseManager {

    static let shared = PurchaseManager()

    private let logger = Logger(
        subsystem: Bundle.main.bundleIdentifier ?? Util.getAppDisplayName(),
        category: "PurchaseManager"
    )

    private var transactionUpdatesTask: Task<Void, Never>?
    private var purchaseIntentsTask: Task<Void, Never>?
    private var loggedTransactionIdentifiers: Set<UInt64> = []

    /// Создаёт единственный экземпляр обработчика покупок.
    private init() {
    }

    /// Запускает наблюдение за обновлениями транзакций и намерениями покупки.
    func startObservingTransactions() {
        guard transactionUpdatesTask == nil else {
            return
        }

        transactionUpdatesTask = Task { [weak self] in
            for await verificationResult in Transaction.updates {
                guard let self else {
                    return
                }

                await self.process(verificationResult: verificationResult)
            }
        }

        if #available(iOS 16.4, *) {
            purchaseIntentsTask = Task { [weak self] in
                for await purchaseIntent in PurchaseIntent.intents {
                    guard let self else {
                        return
                    }

                    await self.process(purchaseIntent: purchaseIntent)
                }
            }
        }
    }

    /// Проверяет и завершает транзакции, оставшиеся незавершёнными.
    func processUnfinishedTransactions() async {
        for await verificationResult in Transaction.unfinished {
            await process(verificationResult: verificationResult)
        }
    }

    /// Покупает расходуемый товар с указанным обозначением.
    ///
    /// - Parameter productIdentifier: Обозначение товара в App Store Connect.
    /// - Returns: Результат попытки покупки.
    /// - Throws: Ошибку загрузки товара, проверки или обработки покупки.
    func purchaseConsumable(productIdentifier: String) async throws -> ConsumablePurchaseResult {
        guard let product = try await Product.products(for: [productIdentifier]).first else {
            throw PurchaseManagerError.productNotFound
        }

        return try await process(purchaseResult: product.purchase())
    }

    /// Обрабатывает намерение покупки, созданное системой вне приложения.
    ///
    /// - Parameter purchaseIntent: Системное намерение покупки.
    @available(iOS 16.4, *)
    private func process(purchaseIntent: PurchaseIntent) async {
        do {
            _ = try await process(purchaseResult: purchaseIntent.product.purchase())
        } catch {
            logger.error("Failed to process purchase intent: \(error.localizedDescription, privacy: .public)")
        }
    }

    /// Преобразует результат StoreKit в результат покупки расходуемого товара.
    ///
    /// - Parameter purchaseResult: Результат, полученный от StoreKit.
    /// - Returns: Результат покупки в терминах приложения.
    /// - Throws: Ошибку проверки транзакции или неизвестного результата.
    private func process(
        purchaseResult: Product.PurchaseResult
    ) async throws -> ConsumablePurchaseResult {
        switch purchaseResult {
            case .success(let verificationResult):
                let transaction = try verifiedTransaction(from: verificationResult)

                logTransactionIfNeeded(transaction)

                // Чаевые не открывают содержимое, поэтому после проверки
                // транзакция сразу завершается и не остаётся в очереди StoreKit.
                await transaction.finish()

                return .purchased

            case .pending:
                return .pending

            case .userCancelled:
                return .cancelled

            @unknown default:
                throw PurchaseManagerError.unknownPurchaseResult
        }
    }

    /// Проверяет и завершает транзакцию из последовательности StoreKit.
    ///
    /// - Parameter verificationResult: Подписанный результат проверки транзакции.
    private func process(
        verificationResult: VerificationResult<Transaction>
    ) async {
        do {
            let transaction = try verifiedTransaction(from: verificationResult)

            logTransactionIfNeeded(transaction)

            // Отложенное одобрение может прийти после закрытия окна покупки
            // или с другого устройства. Завершаем только проверенную транзакцию.
            await transaction.finish()
        } catch {
            logger.error("StoreKit returned an unverified transaction: \(error.localizedDescription, privacy: .public)")
        }
    }

    /// Извлекает транзакцию, прошедшую криптографическую проверку StoreKit.
    ///
    /// - Parameter verificationResult: Подписанный результат проверки транзакции.
    /// - Returns: Проверенную транзакцию.
    /// - Throws: `PurchaseManagerError.unverifiedTransaction`, если проверка не пройдена.
    private func verifiedTransaction(
        from verificationResult: VerificationResult<Transaction>
    ) throws -> Transaction {
        switch verificationResult {
            case .verified(let transaction):
                return transaction

            case .unverified:
                throw PurchaseManagerError.unverifiedTransaction
        }
    }

    /// Один раз за запуск передаёт действующую транзакцию в аналитику.
    ///
    /// - Parameter transaction: Проверенная транзакция для регистрации.
    private func logTransactionIfNeeded(_ transaction: Transaction) {
        guard transaction.revocationDate == nil,
              transaction.revocationReason == nil,
              loggedTransactionIdentifiers.insert(transaction.id).inserted else {
            return
        }

        // Один и тот же результат может прийти напрямую из product.purchase()
        // и повторно через Transaction.updates. В аналитику передаём только
        // проверенную транзакцию и не создаём повторное событие в рамках запуска.
        Analytics.logTransaction(transaction)
    }
}
