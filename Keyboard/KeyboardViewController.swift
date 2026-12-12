//
//  KeyboardViewController.swift
//  Keyboard
//
//  Created by Дмитрiй Канунниковъ on 09.07.2022.
//

import KeyboardKit

/// Управляет жизненным циклом расширения и настройкой KeyboardKit.
final class KeyboardViewController: KeyboardInputViewController {

    /// Обновляет язык и правила регистра перед каждым появлением клавиатуры.
    ///
    /// - Parameter animated: Признак анимированного появления представления.
    override func viewWillAppear(_ animated: Bool) {
        super.viewWillAppear(animated)

        applyKeyboardLanguageSetting()
        applyAutocapitalizationSetting()
    }

    /// Отмечает успешное открытие расширения после появления клавиатуры.
    ///
    /// - Parameter animated: Признак анимированного появления представления.
    override func viewDidAppear(_ animated: Bool) {
        super.viewDidAppear(animated)

        // Основное приложение не может узнать состояние системного переключателя
        // сторонней клавиатуры. Эта метка подтверждает, что расширение хотя бы раз
        // действительно было открыто пользователем.
        UserDefaults(suiteName: Config.APP_GROUP_NAME)?.set(
            true,
            forKey: KeyboardSettingsKey.hasBeenUsed
        )
    }

    /// Настраивает KeyboardKit и устанавливает пользовательский обработчик действий.
    override func viewWillSetupKeyboardKit() {
        setupKeyboardKit(for: .glagolitic) { [weak self] result in
            guard let self else {
                return
            }

            // KeyboardKit во время настройки заменяет стандартные службы, поэтому
            // пользовательский обработчик устанавливается только после завершения.
            self.applyKeyboardLanguageSetting()
            self.applyAutocapitalizationSetting()

            let actionHandler = MyKeyboardActionHandler(controller: self)
            actionHandler.isAutocapitalizationEnabled = self.isAutocapitalizationEnabled
            self.services.actionHandler = actionHandler

            if case .failure(let error) = result {
                // Необязательная настройка библиотеки не должна оставлять пользователя
                // без клавиатуры: раскладка и обработчик уже установлены явно.
                NSLog("Не удалось полностью настроить KeyboardKit: \(error)")
            }
        }
    }

    /// Выбирает начальный регистр с учётом настройки автоматических заглавных букв.
    override func viewWillSetupInitialKeyboardCase() {
        guard isAutocapitalizationEnabled else {
            setKeyboardCase(.lowercased)
            return
        }

        super.viewWillSetupInitialKeyboardCase()
    }

    /// Создаёт корневое SwiftUI-представление клавиатуры.
    override func viewWillSetupKeyboardView() {
        setupKeyboardView { controller in
            KeyboardView(
                services: controller.services,
                state: controller.state
            )
        }
    }
}

private extension KeyboardViewController {

    var selectedKeyboardLanguage: KeyboardLanguage {
        let userDefaults = UserDefaults(suiteName: Config.APP_GROUP_NAME)
        userDefaults?.synchronize()

        guard let identifier = userDefaults?.string(forKey: KeyboardSettingsKey.language) else {
            return .deviceDefault
        }

        return KeyboardLanguage(rawValue: identifier) ?? .deviceDefault
    }

    var isAutocapitalizationEnabled: Bool {
        let userDefaults = UserDefaults(suiteName: Config.APP_GROUP_NAME)

        // Настройку меняет основное приложение в другом процессе. Перед чтением
        // обновляем общий домен, чтобы расширение не использовало прежнее значение.
        userDefaults?.synchronize()

        return userDefaults?.object(
            forKey: KeyboardSettingsKey.isAutocapitalizationEnabled
        ) as? Bool ?? true
    }

    /// Применяет сохранённую настройку автоматических заглавных букв.
    func applyAutocapitalizationSetting() {
        let isEnabled = isAutocapitalizationEnabled

        // При каждом показе клавиатуры переносим значение из общей группы в
        // KeyboardKit и сразу пересчитываем регистр уже отображённой раскладки.
        state.keyboardContext.settings.isAutocapitalizationEnabled = isEnabled

        (services.actionHandler as? MyKeyboardActionHandler)?
            .isAutocapitalizationEnabled = isEnabled

        setKeyboardCase(
            isEnabled
                ? preferredKeyboardCase(for: textDocumentProxy, locale: state.keyboardContext.locale)
                : .lowercased
        )
    }

    /// Применяет сохранённый язык раскладки к состоянию KeyboardKit.
    func applyKeyboardLanguageSetting() {
        // Локаль нужна библиотеке для системных служебных клавиш, направления
        // ввода и правил регистра. Сами буквенные ряды строятся отдельно по той
        // же сохранённой настройке в MyKeyboard.
        state.keyboardContext.locale = selectedKeyboardLanguage.locale
    }
}

private extension KeyboardApp {

    static let glagolitic = KeyboardApp(
        name: "Glagolitic",
        appGroupId: Config.APP_GROUP_NAME,
        locales: KeyboardLanguage.allCases.map(\.locale)
    )
}
