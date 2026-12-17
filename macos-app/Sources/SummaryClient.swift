import Foundation
import AppIntents
import SwiftUI

struct AppSummaryResponse: Codable {
    let datasetKind: String
    let days: Int
    let generatedAtUtc: String
    let weatherNow: WeatherSnapshot?
    let screenTime: ScreenTimeSummary
    let spotify: SpotifySummary
    let github: GitHubSummary
    let schedule: ScheduleSummary
    let mood: MoodSummary
    let rhythm: RhythmSummary

    enum CodingKeys: String, CodingKey {
        case datasetKind = "dataset_kind"
        case days
        case generatedAtUtc = "generated_at_utc"
        case weatherNow = "weather_now"
        case screenTime = "screen_time"
        case spotify
        case github
        case schedule
        case mood
        case rhythm
    }
}

struct RhythmSummary: Codable {
    let timezone: String
    let slots: [RhythmSlot]
}

struct RhythmSlot: Codable, Identifiable {
    var id: String { bucketUtc }
    let bucketUtc: String
    let localDate: String
    let localHour: Int
    let githubEvents: Int?
    let spotifyPlayCount: Int?
    let spotifyListenedSeconds: Double?
    let screenSeconds: Double?
    let classSeconds: Double?
    let macSleepSeconds: Double?
    let temperatureC: Double?
    let weatherCode: Int?

    enum CodingKeys: String, CodingKey {
        case bucketUtc = "bucket_utc"
        case localDate = "local_date"
        case localHour = "local_hour"
        case githubEvents = "github_events"
        case spotifyPlayCount = "spotify_play_count"
        case spotifyListenedSeconds = "spotify_listened_seconds"
        case screenSeconds = "screen_seconds"
        case classSeconds = "class_seconds"
        case macSleepSeconds = "mac_sleep_seconds"
        case temperatureC = "temperature_c"
        case weatherCode = "weather_code"
    }

    func value(for metric: RhythmMetric) -> Double? {
        switch metric {
        case .github: return githubEvents.map(Double.init)
        case .spotify: return spotifyListenedSeconds
        case .screen: return screenSeconds
        case .course: return classSeconds
        case .sleep: return macSleepSeconds
        case .weather: return nil
        }
    }
}

enum RhythmMetric: String, CaseIterable, Identifiable, Equatable {
    case github
    case spotify
    case screen
    case course
    case sleep
    case weather

    var id: String { rawValue }

    var title: String {
        switch self {
        case .github: return "GitHub"
        case .spotify: return "Spotify"
        case .screen: return "Ekran"
        case .course: return "Ders"
        case .sleep: return "Uyku"
        case .weather: return "Hava"
        }
    }

    var unit: String {
        switch self {
        case .github: return "olay"
        case .spotify: return "dakika"
        case .screen, .course, .sleep: return "dakika"
        case .weather: return "°C"
        }
    }

    var color: Color {
        switch self {
        case .github: return Color(red: 0.35, green: 0.57, blue: 0.95)
        case .spotify: return Color(red: 0.89, green: 0.52, blue: 0.76)
        case .screen: return Color(red: 0.82, green: 0.90, blue: 0.22)
        case .course: return Color(red: 0.64, green: 0.77, blue: 0.59)
        case .sleep: return Color(red: 0.42, green: 0.57, blue: 0.60)
        case .weather: return Color(red: 0.41, green: 0.70, blue: 0.89)
        }
    }
}

extension RhythmMetric: AppEnum {
    static var typeDisplayRepresentation = TypeDisplayRepresentation(name: "Kaynak")
    static var caseDisplayRepresentations: [RhythmMetric: DisplayRepresentation] = [
        .github: "GitHub",
        .spotify: "Spotify",
        .screen: "Ekran",
        .course: "Ders",
        .sleep: "Uyku",
        .weather: "Hava"
    ]
}

enum RhythmDataState: Equatable {
    case missing
    case zero
    case value(Double)
    case knownCategory
}

enum RhythmValues {
    static func state(for slot: RhythmSlot, metric: RhythmMetric) -> RhythmDataState {
        if metric == .weather {
            if let temperature = slot.temperatureC { return .value(temperature) }
            return slot.weatherCode == nil ? .missing : .knownCategory
        }
        guard let value = slot.value(for: metric) else { return .missing }
        return value == 0 ? .zero : .value(value)
    }

    static func latestMoodScore(
        in summary: AppSummaryResponse,
        now: Date = Date()
    ) -> Int? {
        let calendar = Calendar(identifier: .gregorian)
        let zone = Formatters.istanbulZone
        var localCalendar = calendar
        localCalendar.timeZone = zone
        let today = localCalendar.dateComponents([.year, .month, .day], from: now)
        return summary.mood.entries.first { entry in
            guard let loggedAt = Formatters.parseIso(entry.loggedAtUtc) else { return false }
            return localCalendar.dateComponents([.year, .month, .day], from: loggedAt) == today
        }?.score
    }
}

enum MoodWidgetState: Equatable {
    case unavailable
    case needsMood
    case rhythm(score: Int)

    static func resolve(summary: AppSummaryResponse?, now: Date = Date()) -> MoodWidgetState {
        guard let summary else { return .unavailable }
        guard let score = RhythmValues.latestMoodScore(in: summary, now: now) else { return .needsMood }
        return .rhythm(score: score)
    }
}

struct WeatherSnapshot: Codable {
    let temperatureC: Double?
    let precipitationMm: Double
    let weatherCode: Int?
    let locationLabel: String

    enum CodingKeys: String, CodingKey {
        case temperatureC = "temperature_c"
        case precipitationMm = "precipitation_mm"
        case weatherCode = "weather_code"
        case locationLabel = "location_label"
    }
}

struct ScreenTimeSummary: Codable {
    let totalSeconds: Int
    let dailyAverageSeconds: Int
    let dailyBars: [DailyScreenBar]
    let topItems: [TopScreenItem]

    enum CodingKeys: String, CodingKey {
        case totalSeconds = "total_seconds"
        case dailyAverageSeconds = "daily_average_seconds"
        case dailyBars = "daily_bars"
        case topItems = "top_items"
    }
}

struct DailyScreenBar: Codable, Identifiable {
    var id: String { date }
    let date: String
    let seconds: Int
}

struct TopScreenItem: Codable, Identifiable {
    var id: String { "\(kind)-\(name)" }
    let name: String
    let category: String
    let kind: String
    let seconds: Int
}

struct SpotifySummary: Codable {
    let playCount: Int
    let totalSeconds: Int
    let topGenres: [String]
    let recentTracks: [RecentTrack]

    enum CodingKeys: String, CodingKey {
        case playCount = "play_count"
        case totalSeconds = "total_seconds"
        case topGenres = "top_genres"
        case recentTracks = "recent_tracks"
    }
}

struct RecentTrack: Codable, Identifiable {
    var id: String { "\(trackName)-\(playedAtUtc)" }
    let trackName: String
    let artistName: String
    let playedAtUtc: String

    enum CodingKeys: String, CodingKey {
        case trackName = "track_name"
        case artistName = "artist_name"
        case playedAtUtc = "played_at_utc"
    }
}

struct GitHubSummary: Codable {
    let totalYearContributions: Int
    let recentDays: [GitHubDay]

    enum CodingKeys: String, CodingKey {
        case totalYearContributions = "total_year_contributions"
        case recentDays = "recent_days"
    }
}

struct GitHubDay: Codable, Identifiable {
    var id: String { date }
    let date: String
    let count: Int
}

struct ScheduleSummary: Codable {
    let upcoming: [CourseSlot]
}

struct CourseSlot: Codable, Identifiable {
    var id: String { "\(courseLabel)-\(startUtc)" }
    let courseLabel: String
    let startUtc: String
    let endUtc: String

    enum CodingKeys: String, CodingKey {
        case courseLabel = "course_label"
        case startUtc = "start_utc"
        case endUtc = "end_utc"
    }
}

struct MoodSummary: Codable {
    let entries: [MoodItem]
}

struct MoodItem: Codable, Identifiable {
    var id: String { entryId }
    let entryId: String
    let loggedAtUtc: String
    let score: Int

    enum CodingKeys: String, CodingKey {
        case entryId = "entry_id"
        case loggedAtUtc = "logged_at_utc"
        case score
    }
}

enum BarSection: String, CaseIterable, Identifiable {
    case overview
    case screenAndSchedule
    case githubAndMusic

    var id: String { rawValue }

    var title: String {
        switch self {
        case .overview: return "Özet"
        case .screenAndSchedule: return "Ekran & Ders"
        case .githubAndMusic: return "GitHub & Müzik"
        }
    }

    var symbol: String {
        switch self {
        case .overview: return "sparkles.rectangle.stack"
        case .screenAndSchedule: return "desktopcomputer"
        case .githubAndMusic: return "music.note.list"
        }
    }
}

@MainActor
final class SummaryClient: ObservableObject {
    @Published var summary: AppSummaryResponse?
    @Published var activeTab: BarSection = .overview
    @Published var desktopSection: String = "rhythm"
    @Published var datasetKind: String = "personal"
    @Published var selectedRhythmMetric: RhythmMetric = .screen
    @Published var isLoading: Bool = false
    @Published var errorMessage: String?
    @Published var moodFeedback: String?

    private let baseURL: String

    init(baseURL: String = ProcessInfo.processInfo.environment["DIGITAL_TIME_API_URL"] ?? "http://127.0.0.1:8091") {
        self.baseURL = baseURL.trimmingCharacters(in: CharacterSet(charactersIn: "/"))
        if let saved = UserDefaults.standard.string(forKey: "digitalTime.datasetKind"),
           ["personal", "synthetic"].contains(saved) {
            datasetKind = saved
        }
        if let saved = UserDefaults.standard.string(forKey: "digitalTime.rhythmMetric"),
           let metric = RhythmMetric(rawValue: saved) {
            selectedRhythmMetric = metric
        }
    }

    func toggleDataset() async {
        await setDatasetKind((datasetKind == "personal") ? "synthetic" : "personal")
    }

    func setDatasetKind(_ kind: String) async {
        guard ["personal", "synthetic"].contains(kind) else { return }
        if datasetKind != kind { summary = nil }
        datasetKind = kind
        UserDefaults.standard.set(datasetKind, forKey: "digitalTime.datasetKind")
        await refresh()
    }

    func selectRhythmMetric(_ metric: RhythmMetric) {
        selectedRhythmMetric = metric
        UserDefaults.standard.set(metric.rawValue, forKey: "digitalTime.rhythmMetric")
    }

    func refresh() async {
        guard !isLoading else { return }
        isLoading = true
        errorMessage = nil
        defer { isLoading = false }

        guard let encodedKind = datasetKind.addingPercentEncoding(withAllowedCharacters: .urlQueryAllowed),
              let url = URL(string: "\(baseURL)/app/summary?days=7&dataset_kind=\(encodedKind)") else {
            errorMessage = "Geçersiz yerel API adresi"
            return
        }

        var request = URLRequest(url: url)
        request.timeoutInterval = 6
        request.httpMethod = "GET"

        do {
            let (data, response) = try await URLSession.shared.data(for: request)
            guard let http = response as? HTTPURLResponse else {
                errorMessage = "API yanıtı okunamadı"
                return
            }
            guard http.statusCode == 200 else {
                errorMessage = "Yerel servis HTTP \(http.statusCode) döndürdü"
                return
            }
            let decoded = try JSONDecoder().decode(AppSummaryResponse.self, from: data)
            summary = decoded
        } catch {
            errorMessage = "Docker servisi kapalı veya erişilemiyor (127.0.0.1:8091)"
        }
    }

    func submitMood(score: Int) async {
        guard (1...5).contains(score),
              let url = URL(string: "\(baseURL)/mood") else { return }

        var request = URLRequest(url: url)
        request.httpMethod = "POST"
        request.timeoutInterval = 5
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")
        request.setValue("http://localhost:3000", forHTTPHeaderField: "Origin")

        let body: [String: Any] = [
            "score": score,
            "dataset_kind": datasetKind
        ]
        request.httpBody = try? JSONSerialization.data(withJSONObject: body)

        do {
            let (_, response) = try await URLSession.shared.data(for: request)
            if let http = response as? HTTPURLResponse, http.statusCode == 201 {
                moodFeedback = "Kaydedildi: \( score )/5 (\(Formatters.moodWord(score)))"
                await refresh()
            } else {
                moodFeedback = "Mood kaydedilemedi"
            }
        } catch {
            moodFeedback = "Bağlantı hatası"
        }
    }
}

enum DigitalTimeAPI {
    static var baseURL: String {
        (ProcessInfo.processInfo.environment["DIGITAL_TIME_API_URL"] ?? "http://127.0.0.1:8091")
            .trimmingCharacters(in: CharacterSet(charactersIn: "/"))
    }

    static func summary(datasetKind: String) async throws -> AppSummaryResponse {
        guard let encodedKind = datasetKind.addingPercentEncoding(withAllowedCharacters: .urlQueryAllowed),
              let url = URL(string: "\(baseURL)/app/summary?days=7&dataset_kind=\(encodedKind)") else {
            throw APIError.invalidURL
        }
        var request = URLRequest(url: url)
        request.httpMethod = "GET"
        request.timeoutInterval = 8
        let (data, response) = try await URLSession.shared.data(for: request)
        guard let http = response as? HTTPURLResponse, http.statusCode == 200 else {
            throw APIError.unavailable
        }
        return try JSONDecoder().decode(AppSummaryResponse.self, from: data)
    }

    static func submitMood(score: Int, datasetKind: String) async throws {
        guard (1...5).contains(score), let url = URL(string: "\(baseURL)/mood") else {
            throw APIError.invalidURL
        }
        var request = URLRequest(url: url)
        request.httpMethod = "POST"
        request.timeoutInterval = 8
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")
        request.setValue("http://localhost:3000", forHTTPHeaderField: "Origin")
        request.httpBody = try JSONSerialization.data(withJSONObject: [
            "score": score,
            "dataset_kind": datasetKind
        ])
        let (_, response) = try await URLSession.shared.data(for: request)
        guard let http = response as? HTTPURLResponse, http.statusCode == 201 else {
            throw APIError.unavailable
        }
    }

    enum APIError: LocalizedError {
        case invalidURL
        case unavailable

        var errorDescription: String? {
            switch self {
            case .invalidURL: return "Yerel API adresi geçersiz."
            case .unavailable: return "Yerel servis yanıt vermiyor; Docker servisinin çalıştığını kontrol et."
            }
        }
    }
}

enum Formatters {
    static let istanbulZone = TimeZone(identifier: "Europe/Istanbul") ?? .current

    static func durationText(_ seconds: Int) -> String {
        if seconds <= 0 { return "0dk" }
        let hours = seconds / 3600
        let mins = (seconds % 3600) / 60
        if hours > 0 && mins > 0 {
            return "\(hours)sa \(mins)dk"
        }
        if hours > 0 {
            return "\(hours)sa"
        }
        return "\(max(1, mins))dk"
    }

    static func shortDayLabel(_ isoDate: String) -> String {
        let parser = DateFormatter()
        parser.dateFormat = "yyyy-MM-dd"
        parser.timeZone = TimeZone(secondsFromGMT: 0)
        guard let date = parser.date(from: isoDate) else { return String(isoDate.suffix(2)) }

        let out = DateFormatter()
        out.locale = Locale(identifier: "tr_TR")
        out.timeZone = TimeZone(secondsFromGMT: 0)
        out.dateFormat = "EEE"
        return out.string(from: date)
    }

    static func parseIso(_ raw: String) -> Date? {
        let f1 = ISO8601DateFormatter()
        f1.formatOptions = [.withInternetDateTime, .withFractionalSeconds]
        if let d = f1.date(from: raw) { return d }

        let f2 = ISO8601DateFormatter()
        f2.formatOptions = [.withInternetDateTime]
        return f2.date(from: raw)
    }

    static func courseWindow(startUtc: String, endUtc: String) -> String {
        guard let s = parseIso(startUtc), let e = parseIso(endUtc) else { return "" }
        let dayFmt = DateFormatter()
        dayFmt.locale = Locale(identifier: "tr_TR")
        dayFmt.timeZone = istanbulZone
        dayFmt.dateFormat = "EEE HH:mm"

        let endFmt = DateFormatter()
        endFmt.locale = Locale(identifier: "tr_TR")
        endFmt.timeZone = istanbulZone
        endFmt.dateFormat = "HH:mm"

        return "\(dayFmt.string(from: s)) – \(endFmt.string(from: e))"
    }

    static func splitCourse(_ raw: String) -> (code: String, title: String) {
        let trimmed = raw.trimmingCharacters(in: .whitespacesAndNewlines)
        let parts = trimmed.split(separator: " ", maxSplits: 1).map(String.init)
        if parts.count == 2, parts[0].range(of: #"^[A-Za-z]{2,6}\d{3}"#, options: .regularExpression) != nil {
            return (parts[0].uppercased(), parts[1].capitalized)
        }
        return (trimmed, "")
    }

    static func moodWord(_ score: Int) -> String {
        switch score {
        case 1: return "Zor"
        case 2: return "Düşük"
        case 3: return "Dengeli"
        case 4: return "İyi"
        case 5: return "Harika"
        default: return "—"
        }
    }

    static func weatherVisual(code: Int?, hour: Int? = nil) -> (symbol: String, label: String, tint: Color) {
        let hour = hour ?? Calendar.current.component(.hour, from: Date())
        let isNight = hour < 6 || hour >= 20
        guard let c = code else {
            return ("cloud.sun.fill", "Veri bekleniyor", Color(red: 0.38, green: 0.65, blue: 1.0))
        }
        switch c {
        case 0:
            return isNight
                ? ("moon.stars.fill", "Açık gece", Color(red: 0.75, green: 0.82, blue: 1.0))
                : ("sun.max.fill", "Güneşli", Color(red: 1.0, green: 0.76, blue: 0.22))
        case 1, 2:
            return isNight
                ? ("cloud.moon.fill", "Parçalı bulutlu", Color(red: 0.72, green: 0.79, blue: 0.96))
                : ("cloud.sun.fill", "Parçalı bulutlu", Color(red: 1.0, green: 0.68, blue: 0.20))
        case 3:
            return ("cloud.fill", "Bulutlu", Color.white.opacity(0.85))
        case 45, 48:
            return ("cloud.fog.fill", "Sisli", Color.white.opacity(0.75))
        case 51...57:
            return ("cloud.drizzle.fill", "Çisenti", Color(red: 0.38, green: 0.65, blue: 1.0))
        case 61...67, 80...82:
            return ("cloud.rain.fill", "Yağmurlu", Color(red: 0.38, green: 0.65, blue: 1.0))
        case 71...77, 85, 86:
            return ("cloud.snow.fill", "Karlı", Color(red: 0.72, green: 0.90, blue: 1.0))
        case 95...99:
            return ("cloud.bolt.rain.fill", "Fırtınalı", Color(red: 0.75, green: 0.56, blue: 1.0))
        default:
            return ("cloud.fill", "Bulutlu", Color.white.opacity(0.8))
        }
    }
}
