import Foundation

/// AppKit notifications are registered on .main. With pre-5.9 compilers,
/// enqueue UI work on the main actor instead of casting away its isolation.
public func onAppKitMain(_ work: @escaping @MainActor () -> Void) {
    #if compiler(>=5.9)
    MainActor.assumeIsolated { work() }
    #else
    Task { @MainActor in work() }
    #endif
}
