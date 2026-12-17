import SwiftUI

@main
struct DigitalTimeBarApp: App {
    @StateObject private var client = SummaryClient()

    var body: some Scene {
        WindowGroup {
            DesktopAppView(client: client)
        }
        .defaultSize(width: 820, height: 620)
    }
}
