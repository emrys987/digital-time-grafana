import AppKit
import SwiftUI

struct NotchPalette {
    static let emerald = Color(red: 0.18, green: 0.84, blue: 0.45)
    static let sky = Color(red: 0.38, green: 0.65, blue: 1.0)
    static let amber = Color(red: 1.0, green: 0.65, blue: 0.15)
    static let cardFill = Color.white.opacity(0.075)
    static let cardStroke = Color.white.opacity(0.13)
    static let ghLevels: [Color] = [
        Color(red: 0.11, green: 0.14, blue: 0.18),
        Color(red: 0.05, green: 0.27, blue: 0.16),
        Color(red: 0.00, green: 0.43, blue: 0.20),
        Color(red: 0.15, green: 0.65, blue: 0.25),
        Color(red: 0.22, green: 0.83, blue: 0.33)
    ]
}

struct HudVisualEffect: NSViewRepresentable {
    func makeNSView(context: Context) -> NSVisualEffectView {
        let view = NSVisualEffectView()
        view.material = .hudWindow
        view.blendingMode = .behindWindow
        view.state = .active
        return view
    }

    func updateNSView(_ nsView: NSVisualEffectView, context: Context) {}
}

struct GlassCard<Content: View>: View {
    let content: Content

    init(@ViewBuilder content: () -> Content) {
        self.content = content()
    }

    var body: some View {
        content
            .padding(11)
            .frame(maxWidth: .infinity, alignment: .leading)
            .background(
                RoundedRectangle(cornerRadius: 12, style: .continuous)
                    .fill(NotchPalette.cardFill)
            )
            .overlay(
                RoundedRectangle(cornerRadius: 12, style: .continuous)
                    .stroke(NotchPalette.cardStroke, lineWidth: 1)
            )
    }
}

struct MenuDashboardView: View {
    @ObservedObject var client: SummaryClient

    var body: some View {
        ZStack {
            HudVisualEffect()
            Color.black.opacity(0.76)

            VStack(spacing: 11) {
                headerBar

                if let error = client.errorMessage {
                    GlassCard {
                        HStack(spacing: 9) {
                            Image(systemName: "exclamationmark.triangle.fill")
                                .foregroundStyle(NotchPalette.amber)
                            VStack(alignment: .leading, spacing: 2) {
                                Text(error)
                                    .font(.system(size: 12, weight: .semibold))
                                    .foregroundStyle(.white)
                                Text("Terminalde `docker compose up -d` çalıştığından emin ol.")
                                    .font(.system(size: 10.5))
                                    .foregroundStyle(.white.opacity(0.65))
                            }
                        }
                    }
                }

                Group {
                    switch client.activeTab {
                    case .overview:
                        overviewSection
                    case .screenAndSchedule:
                        screenAndScheduleSection
                    case .githubAndMusic:
                        githubAndMusicSection
                    }
                }

                footerBar
            }
            .padding(14)
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .clipShape(RoundedRectangle(cornerRadius: 18, style: .continuous))
        .overlay(
            RoundedRectangle(cornerRadius: 18, style: .continuous)
                .stroke(Color.white.opacity(0.14), lineWidth: 1)
        )
        .task {
            if client.summary == nil {
                await client.refresh()
            }
        }
    }

    private var headerBar: some View {
        VStack(spacing: 9) {
            HStack(spacing: 8) {
                ZStack {
                    Circle()
                        .fill(NotchPalette.emerald.opacity(0.2))
                        .frame(width: 28, height: 28)
                    Image(systemName: "waveform.path.ecg")
                        .font(.system(size: 13, weight: .semibold))
                        .foregroundStyle(NotchPalette.emerald)
                }

                VStack(alignment: .leading, spacing: 1) {
                    Text("Digital Time")
                        .font(.system(size: 13.5, weight: .semibold))
                        .foregroundStyle(.white)
                    Text("Son 7 gün · Europe/Istanbul")
                        .font(.system(size: 10))
                        .foregroundStyle(.white.opacity(0.55))
                }

                Spacer()

                Button {
                    Task { await client.toggleDataset() }
                } label: {
                    Text(client.datasetKind == "personal" ? "Kişisel" : "Sentetik")
                        .font(.system(size: 10.5, weight: .semibold))
                        .foregroundStyle(client.datasetKind == "personal" ? NotchPalette.emerald : NotchPalette.amber)
                        .padding(.horizontal, 9)
                        .padding(.vertical, 4)
                        .background(
                            Capsule(style: .continuous)
                                .fill(Color.white.opacity(0.09))
                        )
                        .overlay(
                            Capsule(style: .continuous)
                                .stroke(Color.white.opacity(0.15), lineWidth: 1)
                        )
                }
                .buttonStyle(.plain)
            }

            HStack(spacing: 6) {
                ForEach(BarSection.allCases) { tab in
                    let selected = client.activeTab == tab
                    Button {
                        withAnimation(.spring(response: 0.28, dampingFraction: 0.82)) {
                            client.activeTab = tab
                        }
                    } label: {
                        HStack(spacing: 5) {
                            Image(systemName: tab.symbol)
                                .font(.system(size: 11, weight: .semibold))
                            Text(tab.title)
                                .font(.system(size: 11, weight: .medium))
                        }
                        .foregroundStyle(selected ? .black : .white.opacity(0.78))
                        .frame(maxWidth: .infinity)
                        .padding(.vertical, 6)
                        .background(
                            Capsule(style: .continuous)
                                .fill(selected ? Color.white : Color.white.opacity(0.07))
                        )
                    }
                    .buttonStyle(.plain)
                }
            }
        }
    }

    private var overviewSection: some View {
        let s = client.summary
        let weather = Formatters.weatherVisual(code: s?.weatherNow?.weatherCode)
        let latestMood = s?.mood.entries.first?.score

        return VStack(spacing: 9) {
            HStack(spacing: 9) {
                GlassCard {
                    HStack(spacing: 9) {
                        Image(systemName: weather.symbol)
                            .font(.system(size: 22))
                            .foregroundStyle(weather.tint)
                        VStack(alignment: .leading, spacing: 2) {
                            Text(s?.weatherNow?.locationLabel ?? "İstanbul")
                                .font(.system(size: 10, weight: .medium))
                                .foregroundStyle(.white.opacity(0.6))
                            if let temp = s?.weatherNow?.temperatureC {
                                Text(String(format: "%.1f°C", temp))
                                    .font(.system(size: 16, weight: .bold, design: .rounded))
                                    .foregroundStyle(.white)
                            } else {
                                Text("—°C")
                                    .font(.system(size: 16, weight: .bold, design: .rounded))
                                    .foregroundStyle(.white.opacity(0.6))
                            }
                            Text(weather.label)
                                .font(.system(size: 10.5))
                                .foregroundStyle(.white.opacity(0.75))
                                .lineLimit(1)
                        }
                    }
                }

                GlassCard {
                    VStack(alignment: .leading, spacing: 6) {
                        HStack {
                            Text("RUH HALİ")
                                .font(.system(size: 9.5, weight: .semibold))
                                .foregroundStyle(.white.opacity(0.55))
                            Spacer()
                            if let m = latestMood {
                                Text("\(m)/5 · \(Formatters.moodWord(m))")
                                    .font(.system(size: 10, weight: .semibold))
                                    .foregroundStyle(NotchPalette.emerald)
                            }
                        }

                        HStack(spacing: 4) {
                            ForEach(1...5, id: \.self) { score in
                                let active = latestMood == score
                                Button {
                                    Task { await client.submitMood(score: score) }
                                } label: {
                                    Text("\(score)")
                                        .font(.system(size: 11, weight: .bold, design: .rounded))
                                        .foregroundStyle(active ? .black : .white)
                                        .frame(width: 24, height: 24)
                                        .background(
                                            Circle()
                                                .fill(active ? NotchPalette.emerald : Color.white.opacity(0.1))
                                        )
                                }
                                .buttonStyle(.plain)
                            }
                        }

                        if let msg = client.moodFeedback {
                            Text(msg)
                                .font(.system(size: 9.5))
                                .foregroundStyle(NotchPalette.emerald)
                                .lineLimit(1)
                        }
                    }
                }
            }

            HStack(spacing: 9) {
                metricTile(
                    label: "EKRAN SÜRESİ",
                    value: Formatters.durationText(s?.screenTime.totalSeconds ?? 0),
                    sub: "Günlük ort. \(Formatters.durationText(s?.screenTime.dailyAverageSeconds ?? 0))",
                    accent: NotchPalette.sky,
                    icon: "macwindow"
                )
                metricTile(
                    label: "SPOTIFY",
                    value: Formatters.durationText(s?.spotify.totalSeconds ?? 0),
                    sub: s?.spotify.topGenres.first.map { "Tür: \($0)" } ?? "\(s?.spotify.playCount ?? 0) dinleme",
                    accent: NotchPalette.emerald,
                    icon: "headphones"
                )
            }

            HStack(spacing: 9) {
                metricTile(
                    label: "GITHUB (1 YIL)",
                    value: "\(s?.github.totalYearContributions ?? 0) katkı",
                    sub: "Yıllık katkı takvimi",
                    accent: NotchPalette.emerald,
                    icon: "chevron.left.forwardslash.chevron.right"
                )
                let nextCourse = s?.schedule.upcoming.first
                let parsed = nextCourse.map { Formatters.splitCourse($0.courseLabel) }
                metricTile(
                    label: "SIRADAKİ DERS",
                    value: parsed?.code ?? "Ders yok",
                    sub: nextCourse.map { Formatters.courseWindow(startUtc: $0.startUtc, endUtc: $0.endUtc) } ?? "7 gün boş",
                    accent: NotchPalette.amber,
                    icon: "calendar"
                )
            }

            dailyScreenChart(bars: s?.screenTime.dailyBars ?? [])
        }
    }

    private func metricTile(label: String, value: String, sub: String, accent: Color, icon: String) -> some View {
        GlassCard {
            VStack(alignment: .leading, spacing: 4) {
                HStack(spacing: 5) {
                    Image(systemName: icon)
                        .font(.system(size: 10, weight: .semibold))
                        .foregroundStyle(accent)
                    Text(label)
                        .font(.system(size: 9.5, weight: .semibold))
                        .foregroundStyle(.white.opacity(0.55))
                }
                Text(value)
                    .font(.system(size: 15.5, weight: .bold, design: .rounded))
                    .foregroundStyle(.white)
                    .lineLimit(1)
                Text(sub)
                    .font(.system(size: 10))
                    .foregroundStyle(.white.opacity(0.65))
                    .lineLimit(1)
            }
        }
    }

    private func dailyScreenChart(bars: [DailyScreenBar]) -> some View {
        let maxSec = max(1, bars.map(\.seconds).max() ?? 1)
        return GlassCard {
            VStack(alignment: .leading, spacing: 8) {
                HStack {
                    Text("GÜNLÜK EKRAN RİTMİ")
                        .font(.system(size: 9.5, weight: .semibold))
                        .foregroundStyle(.white.opacity(0.55))
                    Spacer()
                    Text(bars.isEmpty ? "Henüz veri yok" : "\(bars.count) gün")
                        .font(.system(size: 10))
                        .foregroundStyle(.white.opacity(0.5))
                }

                if bars.isEmpty {
                    Text("macOS Ekran Süresi aktarıldığında günlük çubuklar burada görünür.")
                        .font(.system(size: 10.5))
                        .foregroundStyle(.white.opacity(0.6))
                } else {
                    HStack(alignment: .bottom, spacing: 8) {
                        ForEach(bars.suffix(7)) { bar in
                            let ratio = CGFloat(bar.seconds) / CGFloat(maxSec)
                            VStack(spacing: 4) {
                                Text(Formatters.durationText(bar.seconds))
                                    .font(.system(size: 8.5, weight: .medium, design: .rounded))
                                    .foregroundStyle(.white.opacity(0.65))
                                    .lineLimit(1)
                                RoundedRectangle(cornerRadius: 4, style: .continuous)
                                    .fill(
                                        LinearGradient(
                                            colors: [NotchPalette.sky, NotchPalette.sky.opacity(0.45)],
                                            startPoint: .top,
                                            endPoint: .bottom
                                        )
                                    )
                                    .frame(height: max(6, 44 * ratio))
                                Text(Formatters.shortDayLabel(bar.date))
                                    .font(.system(size: 9.5, weight: .medium))
                                    .foregroundStyle(.white.opacity(0.6))
                            }
                            .frame(maxWidth: .infinity)
                        }
                    }
                    .frame(height: 76, alignment: .bottom)
                }
            }
        }
    }

    private var screenAndScheduleSection: some View {
        let items = client.summary?.screenTime.topItems ?? []
        let maxItemSec = max(1, items.map(\.seconds).max() ?? 1)
        let courses = client.summary?.schedule.upcoming ?? []

        return VStack(spacing: 9) {
            GlassCard {
                VStack(alignment: .leading, spacing: 7) {
                    HStack {
                        Text("EN ÇOK KULLANILAN UYGULAMA & SİTELER")
                            .font(.system(size: 9.5, weight: .semibold))
                            .foregroundStyle(.white.opacity(0.55))
                        Spacer()
                        Text("Son 7 gün")
                            .font(.system(size: 9.5))
                            .foregroundStyle(.white.opacity(0.45))
                    }

                    if items.isEmpty {
                        Text("Henüz ekran süresi kaydı yok. Terminalde `make sync-macos-screentime` komutuyla macOS Ekran Süresi verisini aktarabilirsin.")
                            .font(.system(size: 10.5))
                            .foregroundStyle(.white.opacity(0.65))
                    } else {
                        ForEach(items.prefix(5)) { item in
                            VStack(alignment: .leading, spacing: 3) {
                                HStack(spacing: 6) {
                                    Image(systemName: item.kind == "website" ? "globe" : "app.fill")
                                        .font(.system(size: 10))
                                        .foregroundStyle(item.kind == "website" ? NotchPalette.emerald : NotchPalette.sky)
                                    Text(item.name)
                                        .font(.system(size: 11.5, weight: .medium))
                                        .foregroundStyle(.white)
                                        .lineLimit(1)
                                    Spacer()
                                    Text(Formatters.durationText(item.seconds))
                                        .font(.system(size: 11, weight: .semibold, design: .rounded))
                                        .foregroundStyle(.white.opacity(0.82))
                                }

                                GeometryReader { geo in
                                    let width = max(6, geo.size.width * CGFloat(item.seconds) / CGFloat(maxItemSec))
                                    ZStack(alignment: .leading) {
                                        Capsule().fill(Color.white.opacity(0.08))
                                        Capsule()
                                            .fill(item.kind == "website" ? NotchPalette.emerald : NotchPalette.sky)
                                            .frame(width: width)
                                    }
                                }
                                .frame(height: 5)
                            }
                        }
                    }
                }
            }

            GlassCard {
                VStack(alignment: .leading, spacing: 7) {
                    HStack {
                        Text("YAKLAŞAN DERS PROGRAMI")
                            .font(.system(size: 9.5, weight: .semibold))
                            .foregroundStyle(.white.opacity(0.55))
                        Spacer()
                        Text("Europe/Istanbul")
                            .font(.system(size: 9.5))
                            .foregroundStyle(NotchPalette.amber)
                    }

                    if courses.isEmpty {
                        Text("Önümüzdeki 7 gün için takvimde ders aralığı görünmüyor.")
                            .font(.system(size: 10.5))
                            .foregroundStyle(.white.opacity(0.65))
                    } else {
                        ForEach(courses.prefix(4)) { slot in
                            let parsed = Formatters.splitCourse(slot.courseLabel)
                            HStack(spacing: 8) {
                                RoundedRectangle(cornerRadius: 2)
                                    .fill(NotchPalette.amber)
                                    .frame(width: 3, height: 26)
                                VStack(alignment: .leading, spacing: 1) {
                                    Text(parsed.code)
                                        .font(.system(size: 11.5, weight: .bold))
                                        .foregroundStyle(.white)
                                    if !parsed.title.isEmpty {
                                        Text(parsed.title)
                                            .font(.system(size: 10))
                                            .foregroundStyle(.white.opacity(0.62))
                                            .lineLimit(1)
                                    }
                                }
                                Spacer()
                                Text(Formatters.courseWindow(startUtc: slot.startUtc, endUtc: slot.endUtc))
                                    .font(.system(size: 10, weight: .medium, design: .rounded))
                                    .foregroundStyle(.white.opacity(0.8))
                            }
                        }
                    }
                }
            }
        }
    }

    private var githubAndMusicSection: some View {
        let ghDays = client.summary?.github.recentDays ?? []
        let maxGh = max(1, ghDays.map(\.count).max() ?? 1)
        let sp = client.summary?.spotify

        return VStack(spacing: 9) {
            GlassCard {
                VStack(alignment: .leading, spacing: 8) {
                    HStack {
                        Text("GITHUB KATKI ISI HARİTASI")
                            .font(.system(size: 9.5, weight: .semibold))
                            .foregroundStyle(.white.opacity(0.55))
                        Spacer()
                        Text("Son 1 yılda \(client.summary?.github.totalYearContributions ?? 0) katkı")
                            .font(.system(size: 10.5, weight: .semibold))
                            .foregroundStyle(NotchPalette.emerald)
                    }

                    githubMatrix(days: ghDays, maxCount: maxGh)

                    HStack(spacing: 4) {
                        Spacer()
                        Text("Less")
                            .font(.system(size: 9))
                            .foregroundStyle(.white.opacity(0.5))
                        ForEach(0..<NotchPalette.ghLevels.count, id: \.self) { idx in
                            RoundedRectangle(cornerRadius: 2)
                                .fill(NotchPalette.ghLevels[idx])
                                .frame(width: 9, height: 9)
                        }
                        Text("More")
                            .font(.system(size: 9))
                            .foregroundStyle(.white.opacity(0.5))
                    }
                }
            }

            GlassCard {
                VStack(alignment: .leading, spacing: 8) {
                    HStack {
                        Text("SPOTIFY & EN ÇOK ÇALAN TÜRLER")
                            .font(.system(size: 9.5, weight: .semibold))
                            .foregroundStyle(.white.opacity(0.55))
                        Spacer()
                        Text("\(Formatters.durationText(sp?.totalSeconds ?? 0)) · \(sp?.playCount ?? 0) parça")
                            .font(.system(size: 10.5, weight: .semibold))
                            .foregroundStyle(NotchPalette.emerald)
                    }

                    if let genres = sp?.topGenres, !genres.isEmpty {
                        HStack(spacing: 5) {
                            ForEach(genres.prefix(4), id: \.self) { genre in
                                Text(genre)
                                    .font(.system(size: 10, weight: .semibold))
                                    .foregroundStyle(NotchPalette.emerald)
                                    .padding(.horizontal, 8)
                                    .padding(.vertical, 3)
                                    .background(
                                        Capsule(style: .continuous)
                                            .fill(NotchPalette.emerald.opacity(0.16))
                                    )
                            }
                        }
                    } else {
                        Text("Tür bilgisi senkronize edildiğinde burada listelenir.")
                            .font(.system(size: 10))
                            .foregroundStyle(.white.opacity(0.55))
                    }

                    if let tracks = sp?.recentTracks, !tracks.isEmpty {
                        Divider().overlay(Color.white.opacity(0.1))
                        ForEach(tracks.prefix(3)) { track in
                            HStack(spacing: 7) {
                                Image(systemName: "music.note")
                                    .font(.system(size: 10))
                                    .foregroundStyle(NotchPalette.emerald)
                                Text(track.trackName)
                                    .font(.system(size: 11, weight: .medium))
                                    .foregroundStyle(.white)
                                    .lineLimit(1)
                                Spacer()
                                Text(track.artistName)
                                    .font(.system(size: 10))
                                    .foregroundStyle(.white.opacity(0.6))
                                    .lineLimit(1)
                            }
                        }
                    }
                }
            }
        }
    }

    private func githubMatrix(days: [GitHubDay], maxCount: Int) -> some View {
        let padded = days.suffix(112)
        let columns = stride(from: 0, to: padded.count, by: 7).map { idx -> [GitHubDay] in
            let start = padded.index(padded.startIndex, offsetBy: idx)
            let end = padded.index(start, offsetBy: min(7, padded.count - idx))
            return Array(padded[start..<end])
        }

        return HStack(spacing: 4) {
            ForEach(0..<columns.count, id: \.self) { cIdx in
                VStack(spacing: 4) {
                    ForEach(columns[cIdx]) { cell in
                        RoundedRectangle(cornerRadius: 2.5, style: .continuous)
                            .fill(ghColor(count: cell.count, maxCount: maxCount))
                            .frame(width: 12, height: 12)
                            .help("\(cell.date): \(cell.count) katkı")
                    }
                }
            }
        }
        .frame(maxWidth: .infinity, alignment: .center)
    }

    private func ghColor(count: Int, maxCount: Int) -> Color {
        if count <= 0 { return NotchPalette.ghLevels[0] }
        if maxCount <= 1 { return NotchPalette.ghLevels[4] }
        let ratio = Double(count) / Double(maxCount)
        if ratio <= 0.25 { return NotchPalette.ghLevels[1] }
        if ratio <= 0.50 { return NotchPalette.ghLevels[2] }
        if ratio <= 0.75 { return NotchPalette.ghLevels[3] }
        return NotchPalette.ghLevels[4]
    }

    private var footerBar: some View {
        HStack(spacing: 8) {
            Text("Deniz Karasakal & Tunahan Taçkın")
                .font(.system(size: 9.5, weight: .medium))
                .foregroundStyle(.white.opacity(0.45))
                .lineLimit(1)

            Spacer()

            Button {
                Task { await client.refresh() }
            } label: {
                Label(client.isLoading ? "..." : "Yenile", systemImage: "arrow.clockwise")
                    .font(.system(size: 10.5, weight: .medium))
                    .foregroundStyle(.white.opacity(0.85))
            }
            .buttonStyle(.plain)

            Button {
                if let url = URL(string: "http://localhost:3000") {
                    NSWorkspace.shared.open(url)
                }
            } label: {
                Label("Grafana", systemImage: "arrow.up.right.square")
                    .font(.system(size: 10.5, weight: .medium))
                    .foregroundStyle(NotchPalette.sky)
            }
            .buttonStyle(.plain)

            Button {
                NSApplication.shared.terminate(nil)
            } label: {
                Image(systemName: "power")
                    .font(.system(size: 10.5, weight: .semibold))
                    .foregroundStyle(.white.opacity(0.55))
            }
            .buttonStyle(.plain)
            .help("Uygulamadan çık")
        }
        .padding(.top, 2)
    }
}
