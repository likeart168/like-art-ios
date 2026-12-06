import Foundation

/// Each explicit tap is a new request, even when the destination URL is unchanged.
struct TabNavigationRequest: Equatable {
    let url: URL
    let id = UUID()
}

/// Session-owned, so view recreation and server tab reordering retain each route.
/// Never persist account routes to disk or accept URLs outside the existing policy.
@MainActor
final class TabNavigationHistory {
    private var lastVisitedURL: [String: URL] = [:]
    private var handledDestination: [String: TabNavigationRequest] = [:]

    func record(_ url: URL?, for tabKey: String) {
        guard let url, AppSession.allowed(url) else { return }
        lastVisitedURL[tabKey] = url
    }

    func restore(for tabKey: String, canonicalURL: URL) -> URL {
        lastVisitedURL[tabKey] ?? canonicalURL
    }

    func destination(for tabKey: String) -> TabNavigationRequest? { handledDestination[tabKey] }

    func handled(_ request: TabNavigationRequest, for tabKey: String) {
        guard AppSession.allowed(request.url) else { return }
        handledDestination[tabKey] = request
    }

    func reset() {
        lastVisitedURL.removeAll()
        handledDestination.removeAll()
    }
}
