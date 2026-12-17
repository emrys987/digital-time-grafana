import AppIntents
import SwiftUI
import WidgetKit

struct RhythmWidgetEntry: TimelineEntry {
    static let kind = "DigitalTimeRhythmWidget"
    static let metricPreferenceKey = "digitalTime.widget.rhythmMetric"
    static let actionErrorKey = "digitalTime.widget.actionError"

    let date: Date
    let configuration: MoodRhythmConfigurationIntent
    let summary: AppSummaryResponse?
    let metric: RhythmMetric
    let errorMessage: String?
    let isPreview: Bool

    static func preview(date: Date = Date()) -> RhythmWidgetEntry {
        return RhythmWidgetEntry(
            date: date,
            configuration: MoodRhythmConfigurationIntent(),
            summary: RhythmDemoData.summary(now: date),
            metric: .screen,
            errorMessage: nil,
            isPreview: true
        )
    }
}

struct RhythmWidgetProvider: AppIntentTimelineProvider {
    func placeholder(in context: Context) -> RhythmWidgetEntry {
        .preview()
    }

    func snapshot(for configuration: MoodRhythmConfigurationIntent, in context: Context) async -> RhythmWidgetEntry {
        if context.isPreview { return .preview() }
        return await makeEntry(configuration: configuration)
    }

    func timeline(for configuration: MoodRhythmConfigurationIntent, in context: Context) async -> Timeline<RhythmWidgetEntry> {
        let entry = await makeEntry(configuration: configuration)
        return Timeline(entries: [entry], policy: .after(Date().addingTimeInterval(15 * 60)))
    }

    private func makeEntry(configuration: MoodRhythmConfigurationIntent) async -> RhythmWidgetEntry {
        let metric = UserDefaults.standard.string(forKey: RhythmWidgetEntry.metricPreferenceKey)
            .flatMap(RhythmMetric.init(rawValue:)) ?? .screen
        do {
            let summary = try await DigitalTimeAPI.summary(datasetKind: configuration.dataset.rawValue)
            return RhythmWidgetEntry(
                date: Date(),
                configuration: configuration,
                summary: summary,
                metric: metric,
                errorMessage: UserDefaults.standard.string(forKey: RhythmWidgetEntry.actionErrorKey),
                isPreview: false
            )
        } catch {
            return RhythmWidgetEntry(
                date: Date(),
                configuration: configuration,
                summary: nil,
                metric: metric,
                errorMessage: error.localizedDescription,
                isPreview: false
            )
        }
    }
}

struct DigitalTimeWidgetView: View {
    let entry: RhythmWidgetEntry

    @Environment(\.widgetFamily) private var family

    private var moodState: MoodWidgetState {
        MoodWidgetState.resolve(summary: entry.summary, now: entry.date)
    }

    private var isMedium: Bool { family == .systemMedium }

    private var hasMood: Bool {
        if case .rhythm = moodState { return true }
        return false
    }

    var body: some View {
        VStack(alignment: .leading, spacing: isMedium ? 5 : 9) {
            header
            stateContent
            if case .unavailable = moodState {
                EmptyView()
            } else if let error = entry.errorMessage {
                Label(error, systemImage: "exclamationmark.triangle.fill")
                    .font(.system(size: isMedium ? 7 : 8, weight: .medium))
                    .foregroundStyle(Color.orange)
                    .lineLimit(1)
            }
            Spacer(minLength: 0)
            footer
        }
        .padding(isMedium ? 9 : 13)
        .containerBackground(.ultraThinMaterial, for: .widget)
        .widgetURL(detailURL)
    }

    private var header: some View {
        HStack(alignment: .top, spacing: 8) {
            VStack(alignment: .leading, spacing: 1) {
                Text("KİŞİSEL DİJİTAL ZAMAN · EUROPE/ISTANBUL")
                    .font(.system(size: isMedium ? 7 : 9, weight: .heavy, design: .rounded))
                    .tracking(0.45)
                    .foregroundStyle(Color(red: 0.36, green: 0.41, blue: 0.42))
                    .lineLimit(1)
                    .minimumScaleFactor(0.7)
                Text(hasMood ? "Haftanın ritmi" : "Bugün nasılsın?")
                    .font(.system(size: isMedium ? 17 : 23, weight: .regular, design: .rounded))
                    .foregroundStyle(Color.primary)
                    .lineLimit(1)
                    .minimumScaleFactor(0.75)
            }
            Spacer(minLength: 4)
            VStack(alignment: .trailing, spacing: 3) {
                Text(entry.isPreview ? "SENTETİK" : (entry.configuration.dataset == .personal ? "KİŞİSEL" : "SENTETİK"))
                    .font(.system(size: 7, weight: .heavy, design: .rounded))
                    .foregroundStyle(entry.configuration.dataset == .personal ? Color.green : Color.orange)
                    .padding(.horizontal, 6)
                    .padding(.vertical, 3)
                    .background(Color.primary.opacity(0.08), in: Capsule())
                if entry.isPreview {
                    Text("ÖRNEK")
                        .font(.system(size: 6, weight: .heavy, design: .rounded))
                        .foregroundStyle(.secondary)
                }
            }
        }
    }

    @ViewBuilder
    private var stateContent: some View {
        switch moodState {
        case .unavailable:
            unavailableState
        case .needsMood:
            moodPrompt
        case .rhythm(let score):
            if let summary = entry.summary {
                if isMedium {
                    mediumRhythmContent(summary, score: score)
                } else {
                    largeRhythmContent(summary, score: score)
                }
            }
        }
    }

    private var moodPrompt: some View {
        VStack(alignment: .leading, spacing: isMedium ? 5 : 9) {
            Text("Günün nasıl geçtiğini seç")
                .font(.system(size: isMedium ? 9 : 11, weight: .medium))
                .foregroundStyle(Color.primary.opacity(0.66))
            HStack(spacing: isMedium ? 4 : 5) {
                ForEach(1...5, id: \.self) { score in
                    Button(intent: SubmitMoodIntent(score: score, dataset: entry.configuration.dataset)) {
                        VStack(alignment: .leading, spacing: 2) {
                            Text("\(score)")
                                .font(.system(size: isMedium ? 20 : 25, weight: .regular, design: .rounded))
                            Text(moodWord(score).uppercased())
                                .font(.system(size: isMedium ? 6.5 : 8, weight: .heavy, design: .rounded))
                                .lineLimit(1)
                                .minimumScaleFactor(0.7)
                        }
                        .foregroundStyle(Color.black.opacity(0.85))
                        .frame(maxWidth: .infinity, minHeight: isMedium ? 40 : 52, alignment: .leading)
                        .padding(.horizontal, 7)
                        .background(moodColor(score), in: RoundedRectangle(cornerRadius: 8, style: .continuous))
                    }
                    .buttonStyle(.plain)
                    .accessibilityLabel("\(score), \(moodWord(score)) olarak kaydet")
                }
            }
        }
        .padding(.top, 2)
    }

    private var unavailableState: some View {
        VStack(alignment: .leading, spacing: isMedium ? 3 : 6) {
            HStack(spacing: 6) {
                Image(systemName: "wifi.slash")
                    .font(.system(size: isMedium ? 12 : 18, weight: .medium))
                    .foregroundStyle(Color(red: 0.36, green: 0.41, blue: 0.42))
                Text("Veri servisine ulaşılamadı")
                    .font(.system(size: isMedium ? 10 : 12, weight: .bold, design: .rounded))
                    .foregroundStyle(Color.primary.opacity(0.82))
                Spacer()
                Button(intent: RefreshRhythmWidgetIntent()) {
                    Label("Yenile", systemImage: "arrow.clockwise")
                        .font(.system(size: 8, weight: .semibold))
                }
                .buttonStyle(.bordered)
                .controlSize(.mini)
            }
            Text(entry.errorMessage ?? "Docker’daki mood-api servisini başlatıp yeniden deneyin.")
                .font(.system(size: isMedium ? 8 : 9))
                .foregroundStyle(Color.primary.opacity(0.58))
                .lineLimit(2)
                .fixedSize(horizontal: false, vertical: true)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(isMedium ? 8 : 12)
        .background(Color.primary.opacity(0.045), in: RoundedRectangle(cornerRadius: 10))
    }

    private func mediumRhythmContent(_ summary: AppSummaryResponse, score: Int) -> some View {
        HStack(alignment: .top, spacing: 8) {
            screenAverageCard(summary.screenTime, compact: true)
                .frame(width: 82)
            VStack(alignment: .leading, spacing: 3) {
                HStack(spacing: 4) {
                    Text("MOOD · \(score)/5 · \(moodWord(score).uppercased())")
                        .font(.system(size: 6.5, weight: .heavy, design: .rounded))
                        .foregroundStyle(Color(red: 0.67, green: 0.24, blue: 0.48))
                        .lineLimit(1)
                    Spacer(minLength: 0)
                }
                widgetMetricPicker
                WeeklyRhythmChart(slots: summary.rhythm.slots, metric: entry.metric, compact: true)
                    .frame(maxHeight: .infinity)
            }
        }
        .frame(maxHeight: .infinity)
    }

    private func largeRhythmContent(_ summary: AppSummaryResponse, score: Int) -> some View {
        VStack(alignment: .leading, spacing: 7) {
            HStack(alignment: .center, spacing: 8) {
                screenAverageCard(summary.screenTime, compact: true)
                    .frame(width: 102, height: 55)
                Text("MOOD · \(score)/5 · \(moodWord(score).uppercased())")
                    .font(.system(size: 8, weight: .heavy, design: .rounded))
                    .foregroundStyle(Color(red: 0.67, green: 0.24, blue: 0.48))
                Spacer(minLength: 0)
            }
            widgetMetricPicker
            WeeklyRhythmChart(slots: summary.rhythm.slots, metric: entry.metric, compact: false)
                .frame(maxHeight: .infinity)
        }
        .frame(maxHeight: .infinity)
    }

    private var widgetMetricPicker: some View {
        HStack(spacing: 3) {
            ForEach(RhythmMetric.allCases) { metric in
                Button(intent: SelectRhythmMetricIntent(metric: metric)) {
                    RhythmSourcePicker(selection: .constant(entry.metric)).sourceChip(metric, selected: entry.metric == metric)
                }
                .buttonStyle(.plain)
                .accessibilityLabel("\(metric.title) kaynağını göster")
            }
        }
    }

    private var footer: some View {
        HStack(spacing: 5) {
            if let summary = entry.summary, !entry.isPreview {
                Text("GÜNCELLENDİ · \(Formatters.localTimestamp(summary.generatedAtUtc))")
            } else if entry.isPreview {
                Text("SENTETİK ÖNİZLEME · GERÇEK VERİ DEĞİL")
            } else {
                Text("YENİLEME BEKLENİYOR")
            }
            Spacer(minLength: 0)
            Image(systemName: "arrow.up.right")
                .font(.system(size: 7, weight: .semibold))
        }
        .font(.system(size: isMedium ? 6 : 7, weight: .medium, design: .rounded))
        .foregroundStyle(Color.primary.opacity(0.48))
        .lineLimit(1)
    }

    private var detailURL: URL? {
        URL(string: "digitaltime://rhythm?metric=\(entry.metric.rawValue)&dataset=\(entry.configuration.dataset.rawValue)")
    }

    private func moodWord(_ score: Int) -> String {
        switch score {
        case 1: return "Berbat"
        case 2: return "Kötü"
        case 3: return "İdare"
        case 4: return "İyi"
        default: return "Süper"
        }
    }

    private func moodColor(_ score: Int) -> Color {
        switch score {
        case 5: return Color(red: 0.96, green: 0.29, blue: 0.68)
        case 4: return Color(red: 0.94, green: 0.56, blue: 0.77)
        case 3: return Color(red: 0.86, green: 0.69, blue: 0.80)
        case 2: return Color(red: 0.78, green: 0.72, blue: 0.76)
        default: return Color(red: 0.75, green: 0.78, blue: 0.77)
        }
    }
}

struct DigitalTimeWidget: Widget {
    let kind = RhythmWidgetEntry.kind

    var body: some WidgetConfiguration {
        AppIntentConfiguration(kind: kind, intent: MoodRhythmConfigurationIntent.self, provider: RhythmWidgetProvider()) { entry in
            DigitalTimeWidgetView(entry: entry)
        }
        .configurationDisplayName("Haftanın ritmi")
        .description("Mood kaydı ve haftalık saatlik zaman haritası.")
        .supportedFamilies([.systemMedium, .systemLarge])
    }
}

@main
struct DigitalTimeWidgetBundle: WidgetBundle {
    var body: some Widget {
        DigitalTimeWidget()
    }
}
