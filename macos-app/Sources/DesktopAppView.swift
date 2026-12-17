import SwiftUI

struct DesktopAppView: View {
    @ObservedObject var client: SummaryClient

    var body: some View {
        TabView(selection: $client.desktopSection) {
            RhythmDetailView(client: client)
                .tabItem { Label("Haftanın ritmi", systemImage: "chart.bar.xaxis") }
                .tag("rhythm")

            ScrollView {
                MenuDashboardView(client: client)
                    .padding(18)
            }
            .tabItem { Label("Özet", systemImage: "square.grid.2x2") }
            .tag("overview")
        }
        .frame(minWidth: 700, minHeight: 520)
        .task {
            if client.summary == nil { await client.refresh() }
        }
        .onOpenURL(perform: handleWidgetURL)
    }

    private func handleWidgetURL(_ url: URL) {
        guard url.scheme == "digitaltime", url.host == "rhythm" else { return }
        let params = URLComponents(url: url, resolvingAgainstBaseURL: false)?.queryItems ?? []
        let values = Dictionary(params.map { ($0.name, $0.value ?? "") }, uniquingKeysWith: { _, last in last })
        if let dataset = values["dataset"], ["personal", "synthetic"].contains(dataset) {
            Task { await client.setDatasetKind(dataset) }
        }
        if let rawMetric = values["metric"], let metric = RhythmMetric(rawValue: rawMetric) {
            client.selectRhythmMetric(metric)
        }
        client.desktopSection = "rhythm"
    }
}
