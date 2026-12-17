import AppIntents
import WidgetKit

enum WidgetDatasetChoice: String, AppEnum, CaseIterable, Equatable {
    case personal
    case synthetic

    static var typeDisplayRepresentation = TypeDisplayRepresentation(name: "Veri kümesi")
    static var caseDisplayRepresentations: [WidgetDatasetChoice: DisplayRepresentation] = [
        .personal: "Kişisel",
        .synthetic: "Sentetik"
    ]

    var value: String { rawValue }
}

struct MoodRhythmConfigurationIntent: WidgetConfigurationIntent {
    static var title: LocalizedStringResource = "Haftanın ritmi"
    static var description = IntentDescription("Mood girişini ve haftalık saatlik ritmi gösterir.")

    @Parameter(title: "Veri kümesi", default: .personal) var dataset: WidgetDatasetChoice

    init() {}
}

struct SelectRhythmMetricIntent: AppIntent {
    static var title: LocalizedStringResource = "Ritim kaynağını seç"
    static var openAppWhenRun = false

    @Parameter(title: "Kaynak", default: .screen) var metric: RhythmMetric

    init() {}

    init(metric: RhythmMetric) {
        self.metric = metric
    }

    func perform() async throws -> some IntentResult {
        UserDefaults.standard.set(metric.rawValue, forKey: RhythmWidgetEntry.metricPreferenceKey)
        WidgetCenter.shared.reloadAllTimelines()
        return .result()
    }
}

struct RefreshRhythmWidgetIntent: AppIntent {
    static var title: LocalizedStringResource = "Haftanın ritmini yenile"
    static var openAppWhenRun = false

    func perform() async throws -> some IntentResult {
        WidgetCenter.shared.reloadTimelines(ofKind: RhythmWidgetEntry.kind)
        return .result()
    }
}

struct SubmitMoodIntent: AppIntent {
    static var title: LocalizedStringResource = "Mood kaydet"
    static var openAppWhenRun = false

    @Parameter(title: "Puan", default: 3) var score: Int
    @Parameter(title: "Veri kümesi", default: .personal) var dataset: WidgetDatasetChoice

    init() {}

    init(score: Int, dataset: WidgetDatasetChoice) {
        self.score = score
        self.dataset = dataset
    }

    func perform() async throws -> some IntentResult {
        do {
            try await DigitalTimeAPI.submitMood(score: score, datasetKind: dataset.rawValue)
            UserDefaults.standard.removeObject(forKey: RhythmWidgetEntry.actionErrorKey)
        } catch {
            UserDefaults.standard.set(
                "Mood kaydedilemedi. Yerel servisi kontrol et.",
                forKey: RhythmWidgetEntry.actionErrorKey
            )
        }
        WidgetCenter.shared.reloadAllTimelines()
        return .result()
    }
}
