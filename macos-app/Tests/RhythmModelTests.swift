import XCTest
@testable import DigitalTimeBar

final class RhythmModelTests: XCTestCase {
    func testMissingAndKnownZeroRemainDifferent() {
        let slot = RhythmSlot(
            bucketUtc: "2026-12-11T21:00:00+00:00",
            localDate: "2026-12-12",
            localHour: 0,
            githubEvents: nil,
            spotifyPlayCount: 0,
            spotifyListenedSeconds: 0,
            screenSeconds: 0,
            classSeconds: nil,
            macSleepSeconds: nil,
            temperatureC: nil,
            weatherCode: nil
        )

        XCTAssertEqual(RhythmValues.state(for: slot, metric: .github), .missing)
        XCTAssertEqual(RhythmValues.state(for: slot, metric: .spotify), .zero)
        XCTAssertEqual(RhythmValues.state(for: slot, metric: .screen), .zero)
    }

    func testTodayMoodUsesIstanbulCalendarDayAcrossUtcBoundary() throws {
        let now = try XCTUnwrap(Formatters.parseIso("2026-12-16T21:30:00+00:00"))
        let summary = makeSummary(moods: [
            MoodItem(entryId: "today", loggedAtUtc: "2026-12-16T21:01:00+00:00", score: 4),
            MoodItem(entryId: "yesterday", loggedAtUtc: "2026-12-16T20:59:00+00:00", score: 2)
        ])

        XCTAssertEqual(RhythmValues.latestMoodScore(in: summary, now: now), 4)
    }

    func testNoTodayMoodKeepsPromptState() {
        let summary = makeSummary(moods: [
            MoodItem(entryId: "yesterday", loggedAtUtc: "2026-12-16T20:59:00+00:00", score: 2)
        ])
        let now = Formatters.parseIso("2026-12-16T21:01:00+00:00")!

        XCTAssertNil(RhythmValues.latestMoodScore(in: summary, now: now))
        XCTAssertEqual(MoodWidgetState.resolve(summary: summary, now: now), .needsMood)
    }

    func testUnavailableSummaryDoesNotAssumeMoodIsMissing() {
        XCTAssertEqual(MoodWidgetState.resolve(summary: nil), .unavailable)
    }

    func testSavedTodayMoodTransitionsToRhythm() {
        let summary = makeSummary(moods: [
            MoodItem(entryId: "today", loggedAtUtc: "2026-12-16T21:01:00+00:00", score: 5)
        ])
        let now = Formatters.parseIso("2026-12-16T21:30:00+00:00")!

        XCTAssertEqual(MoodWidgetState.resolve(summary: summary, now: now), .rhythm(score: 5))
    }

    func testWidgetPreviewUsesSyntheticFixtureWithSevenDays() {
        let summary = RhythmDemoData.summary(now: Date())

        XCTAssertEqual(summary.datasetKind, "synthetic")
        XCTAssertEqual(summary.rhythm.timezone, "Europe/Istanbul")
        XCTAssertEqual(summary.rhythm.slots.count, 168)
        XCTAssertEqual(summary.mood.entries.first?.score, 3)
        XCTAssertEqual(Set(summary.rhythm.slots.map(\.localDate)).count, 7)
    }

    func testSpotifyHeatmapUsesListeningDuration() {
        let slot = RhythmSlot(
            bucketUtc: "2026-12-11T21:00:00+00:00",
            localDate: "2026-12-12",
            localHour: 0,
            githubEvents: nil,
            spotifyPlayCount: 2,
            spotifyListenedSeconds: 1_800,
            screenSeconds: nil,
            classSeconds: nil,
            macSleepSeconds: nil,
            temperatureC: nil,
            weatherCode: nil
        )

        XCTAssertEqual(slot.value(for: .spotify), 1_800)
        XCTAssertEqual(RhythmValues.state(for: slot, metric: .spotify), .value(1_800))
    }

    private func makeSummary(moods: [MoodItem]) -> AppSummaryResponse {
        AppSummaryResponse(
            datasetKind: "personal",
            days: 7,
            generatedAtUtc: "2026-12-17T00:00:00+00:00",
            weatherNow: nil,
            screenTime: ScreenTimeSummary(totalSeconds: 0, dailyAverageSeconds: 0, dailyBars: [], topItems: []),
            spotify: SpotifySummary(playCount: 0, totalSeconds: 0, topGenres: [], recentTracks: []),
            github: GitHubSummary(totalYearContributions: 0, recentDays: []),
            schedule: ScheduleSummary(upcoming: []),
            mood: MoodSummary(entries: moods),
            rhythm: RhythmSummary(timezone: "Europe/Istanbul", slots: [])
        )
    }
}
