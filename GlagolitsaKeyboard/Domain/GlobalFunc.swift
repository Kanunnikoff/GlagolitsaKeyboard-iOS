//
//  GlobalFunc.swift
//  GlagolitsaKeyboard
//
//  Created by Дмитрiй Канунниковъ on 05.10.2022.
//

import Foundation

/// Асинхронно выполняет блок в общей очереди с фоновым приоритетом.
///
/// - Parameter block: Блок, который требуется выполнить.
func BG(_ block: @escaping () -> Void) {
    DispatchQueue.global(qos: .background).async(execute: block)
}

/// Асинхронно выполняет блок в главной очереди.
///
/// - Parameter block: Блок, который требуется выполнить.
func UI(_ block: @escaping () -> Void) {
    DispatchQueue.main.async(execute: block)
}
