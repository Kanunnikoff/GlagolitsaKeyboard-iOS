//
//  DoneIndicatorView.swift
//  GlagolitsaKeyboard
//

import SwiftUI

/// Показывает анимированное уведомление об успешном завершении действия.
struct DoneIndicatorView: View {

    /// Содержит длительности этапов анимации уведомления.
    private enum Constants {

        static let initialPauseNanoseconds: UInt64 = 2_000_000_000
        static let messageDisplayNanoseconds: UInt64 = 4_000_000_000
        static let finalPauseNanoseconds: UInt64 = 1_000_000_000
    }

    let message: LocalizedStringKey
    let startImageName: String
    let endImageName: String

    @State private var isImageVisible = false
    @State private var isMessageVisible = false
    @State private var imageName: String

    @ScaledMetric private var indicatorHeight = 80.0

    /// Создаёт анимированное уведомление с сообщением и двумя состояниями значка.
    ///
    /// - Parameters:
    ///   - message: Текст уведомления.
    ///   - startImageName: Имя системного значка в начале анимации.
    ///   - endImageName: Имя системного значка в конце анимации.
    init(
        message: LocalizedStringKey,
        startImageName: String = "arrow.down.circle",
        endImageName: String = "checkmark.circle"
    ) {
        self.message = message
        self.startImageName = startImageName
        self.endImageName = endImageName
        _imageName = State(initialValue: startImageName)
    }

    var body: some View {
        HStack(spacing: 0) {
            if isImageVisible {
                Image(systemName: imageName)
                    .foregroundStyle(
                        .linearGradient(
                            colors: [.pink, .red],
                            startPoint: .top,
                            endPoint: .bottom
                        )
                    )
                    .font(.title)
                    .padding(.vertical, 8)
                    .padding(.horizontal, 16)
                    .transition(.scale(scale: 0.25).combined(with: .opacity))
            }

            if isMessageVisible {
                Text(message)
                    .foregroundStyle(.secondary)
                    .font(.callout)
                    .fixedSize(horizontal: false, vertical: true)
                    .padding(.trailing, 26)
                    .transition(.scale(scale: 0.5).combined(with: .opacity))
            }
        }
        .background(
            .regularMaterial.shadow(
                .drop(
                    color: .black.opacity(0.15),
                    radius: 20,
                    y: 10
                )
            ),
            in: Capsule()
        )
        .padding()
        .frame(height: indicatorHeight)
        .task {
            await animateIndicator()
        }
    }

    /// Последовательно показывает значок, сообщение и итоговое состояние.
    private func animateIndicator() async {
        withAnimation(.spring(response: 0.5, dampingFraction: 0.7)) {
            isImageVisible = true
        }

        try? await Task.sleep(nanoseconds: Constants.initialPauseNanoseconds)

        guard !Task.isCancelled else {
            return
        }

        withAnimation {
            isMessageVisible = true
        }

        try? await Task.sleep(nanoseconds: Constants.messageDisplayNanoseconds)

        guard !Task.isCancelled else {
            return
        }

        withAnimation {
            imageName = endImageName
            isMessageVisible = false
        }

        try? await Task.sleep(nanoseconds: Constants.finalPauseNanoseconds)

        guard !Task.isCancelled else {
            return
        }

        withAnimation {
            isImageVisible = false
        }
    }
}

/// Предоставляет предварительный просмотр анимированного уведомления.
struct DoneIndicatorView_Previews: PreviewProvider {

    static var previews: some View {
        DoneIndicatorView(message: "Thank you very much for your support!")
    }
}
