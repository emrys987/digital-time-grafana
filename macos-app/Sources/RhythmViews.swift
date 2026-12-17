import SwiftUI

struct RhythmSourcePicker: View {
    @Binding var selection: RhythmMetric

    var body: some View {
        HStack(spacing: 4) {
            ForEach(RhythmMetric.allCases) { metric in
                Button {
                    selection = metric
                } label: {
                    sourceChip(metric, selected: selection == metric)
                }
                .buttonStyle(.plain)
            }
        }
    }

    @ViewBuilder
    func sourceChip(_ metric: RhythmMetric, selected: Bool) -> some View {
        Text(metric.title)
            .font(.system(size: 9, weight: .bold, design: .rounded))
            .foregroundStyle(selected ? Color.black.opacity(0.86) : Color.primary.opacity(0.68))
            .padding(.horizontal, 6)
            .padding(.vertical, 4)
            .background(selected ? metric.color.opacity(0.92) : Color.primary.opacity(0.07), in: Capsule())
    }
}

/// The diagonal seven-day capsule chart used by both the macOS window and WidgetKit.
struct WeeklyRhythmChart: View {
    let slots: [RhythmSlot]
    let metric: RhythmMetric
    var compact = false

    private var days: [RhythmDay] {
        let grouped = Dictionary(grouping: slots, by: \.localDate)
        return grouped.keys.sorted().map { date in
            RhythmDay(date: date, slots: (grouped[date] ?? []).sorted { $0.localHour < $1.localHour })
        }
    }

    private var maxValue: Double {
        max(1, slots.compactMap { $0.value(for: metric) }.max() ?? 1)
    }

    var body: some View {
        VStack(alignment: .leading, spacing: compact ? 2 : 6) {
            HStack(alignment: .firstTextBaseline, spacing: 6) {
                Text("BİR HAFTA, SAAT SAAT")
                    .font(.system(size: compact ? 8 : 10, weight: .heavy, design: .rounded))
                    .tracking(0.35)
                    .foregroundStyle(Color(red: 0.36, green: 0.41, blue: 0.42))
                Spacer(minLength: 2)
                Text(metric == .weather ? "°C · HAVA" : "AZ                         ÇOK")
                    .font(.system(size: compact ? 7 : 8, weight: .semibold, design: .rounded))
                    .foregroundStyle(Color.primary.opacity(0.55))
            }

            if days.isEmpty {
                Text("Ritim verisi henüz gelmedi.")
                    .font(.system(size: 10))
                    .foregroundStyle(.secondary)
                    .frame(maxWidth: .infinity, minHeight: compact ? 64 : 120)
            } else {
                GeometryReader { geometry in
                    Canvas(opaque: false, colorMode: .linear) { context, size in
                        drawChart(context: context, size: size)
                    }
                    .accessibilityLabel("Son yedi günün saatlik \(metric.title) ritmi")
                }
                .frame(minHeight: compact ? 64 : 118, maxHeight: .infinity)
            }

            HStack(spacing: compact ? 5 : 8) {
                dataLegend
                Spacer(minLength: 2)
                Text("00–24 · EUROPE/ISTANBUL")
                    .lineLimit(1)
            }
            .font(.system(size: compact ? 6 : 7, weight: .medium, design: .rounded))
            .foregroundStyle(Color(red: 0.36, green: 0.41, blue: 0.42))
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)
    }

    @ViewBuilder
    private var dataLegend: some View {
        if metric == .weather {
            Text("SAATLİK İKON + SICAKLIK")
        } else {
            HStack(spacing: compact ? 4 : 6) {
                Text("AZ")
                Capsule()
                    .fill(LinearGradient(colors: metric.gradientColors, startPoint: .leading, endPoint: .trailing))
                    .frame(width: compact ? 30 : 42, height: 5)
                Text("ÇOK")
                Circle()
                    .fill(Color(red: 0.39, green: 0.45, blue: 0.45).opacity(0.72))
                    .frame(width: 3, height: 3)
                Text("0")
                RoundedRectangle(cornerRadius: 1)
                    .stroke(Color.primary.opacity(0.3), lineWidth: 0.6)
                    .frame(width: 7, height: 5)
                Text("VERİ YOK")
            }
        }
    }

    private func drawChart(context: GraphicsContext, size: CGSize) {
        let rowCount = max(days.count, 1)
        let leftInset: CGFloat = compact ? 24 : 31
        let topInset: CGFloat = compact ? 3 : 5
        let bottomInset: CGFloat = compact ? 4 : 8
        let plotWidth = max(1, size.width - leftInset - 4)
        let plotHeight = max(1, size.height - topInset - bottomInset)
        let dayXRatio: CGFloat = 0.21
        let hourRiseRatio: CGFloat = 0.11
        let dayRiseRatio: CGFloat = 0.53
        let trackRatio: CGFloat = compact ? 0.52 : 0.60
        let unit = min(
            plotWidth / (24 + CGFloat(rowCount - 1) * dayXRatio),
            plotHeight / (24 * hourRiseRatio + CGFloat(rowCount - 1) * dayRiseRatio + trackRatio + 0.8)
        )
        guard unit > 0 else { return }

        let hourRise = unit * hourRiseRatio
        let dayOffsetX = unit * dayXRatio
        let dayOffsetY = unit * dayRiseRatio
        let trackHeight = max(compact ? 3.1 : 4.2, unit * trackRatio)
        let angle = atan2(hourRise, unit)
        let originX = leftInset + CGFloat(rowCount - 1) * dayOffsetX
        let originY = topInset

        func startPoint(day: Int, hour: CGFloat) -> CGPoint {
            CGPoint(
                x: originX + hour * unit - CGFloat(day) * dayOffsetX,
                y: originY + hour * hourRise + CGFloat(day) * dayOffsetY
            )
        }

        func drawCapsule(_ rect: CGRect, at point: CGPoint, fill: Color, stroke: Color? = nil, lineWidth: CGFloat = 0.6) {
            var transformed = context
            transformed.translateBy(x: point.x, y: point.y)
            transformed.rotate(by: Angle(radians: Double(angle)))
            let path = Path(roundedRect: rect, cornerSize: CGSize(width: rect.height / 2, height: rect.height / 2))
            transformed.fill(path, with: .color(fill))
            if let stroke {
                transformed.stroke(path, with: .color(stroke), lineWidth: lineWidth)
            }
        }

        func drawActivityBand(day: Int, startHour: Int, endHour: Int, values: [Double]) {
            guard endHour > startHour, let strongestValue = values.max() else { return }
            let start = startPoint(day: day, hour: CGFloat(startHour))
            let width = CGFloat(endHour - startHour) * unit
            let bandHeight = trackHeight * 0.73
            let rect = CGRect(x: 0, y: -bandHeight / 2, width: width, height: bandHeight)
            let intensity = min(1, max(0.08, strongestValue / maxValue))
            let opacity = CGFloat(0.40 + intensity * 0.58)
            let colors = metric.gradientColors.map { $0.opacity(opacity) }

            var shadowContext = context
            shadowContext.translateBy(x: start.x, y: start.y + 1.8)
            shadowContext.rotate(by: Angle(radians: Double(angle)))
            shadowContext.fill(
                Path(roundedRect: rect.offsetBy(dx: 0, dy: 1), cornerSize: CGSize(width: bandHeight / 2, height: bandHeight / 2)),
                with: .color(metric.gradientColors.last?.opacity(0.75) ?? metric.color.opacity(0.75))
            )

            var fillContext = context
            fillContext.translateBy(x: start.x, y: start.y - 0.3)
            fillContext.rotate(by: Angle(radians: Double(angle)))
            let path = Path(roundedRect: rect, cornerSize: CGSize(width: bandHeight / 2, height: bandHeight / 2))
            fillContext.fill(
                path,
                with: .linearGradient(Gradient(colors: colors), startPoint: .zero, endPoint: CGPoint(x: width, y: 0))
            )
            fillContext.stroke(path, with: .color(Color(red: 0.12, green: 0.15, blue: 0.15).opacity(0.2)), lineWidth: 0.55)
            let highlight = Path(roundedRect: CGRect(x: 2, y: -bandHeight / 2 + 1, width: max(0, width - 4), height: 1), cornerSize: CGSize(width: 0.5, height: 0.5))
            fillContext.fill(highlight, with: .color(Color.white.opacity(0.48)))
        }

        for (dayIndex, day) in days.enumerated() {
            let start = startPoint(day: dayIndex, hour: 0)
            let labelPoint = CGPoint(x: start.x - 4, y: start.y + 3)
            let dayText = Text(Formatters.shortDayLabel(day.date).uppercased())
                .font(.system(size: compact ? 6.5 : 8, weight: .heavy, design: .rounded))
                .foregroundColor(Color(red: 0.36, green: 0.41, blue: 0.42))
            context.draw(context.resolve(dayText), at: labelPoint, anchor: .trailing)

            let baseRect = CGRect(x: 0, y: -trackHeight / 2, width: unit * 24, height: trackHeight)
            drawCapsule(baseRect.offsetBy(dx: 0, dy: 2.0), at: start, fill: Color(red: 0.86, green: 0.86, blue: 0.83), stroke: Color(red: 0.12, green: 0.15, blue: 0.15), lineWidth: compact ? 0.65 : 0.9)
            drawCapsule(baseRect, at: start, fill: Color(red: 0.985, green: 0.983, blue: 0.965), stroke: Color(red: 0.12, green: 0.15, blue: 0.15), lineWidth: compact ? 0.65 : 0.9)

            for hour in [6, 12, 18] {
                let point = startPoint(day: dayIndex, hour: CGFloat(hour))
                let perpendicular = CGPoint(x: -sin(angle), y: cos(angle))
                var path = Path()
                path.move(to: CGPoint(x: point.x - perpendicular.x * trackHeight * 0.43, y: point.y - perpendicular.y * trackHeight * 0.43))
                path.addLine(to: CGPoint(x: point.x + perpendicular.x * trackHeight * 0.43, y: point.y + perpendicular.y * trackHeight * 0.43))
                context.stroke(path, with: .color(Color(red: 0.82, green: 0.82, blue: 0.79)), lineWidth: 0.7)
            }

            var runStartHour: Int?
            var runValues: [Double] = []
            var previousRunHour: Int?

            func flushRun(endingAt hour: Int) {
                if let runStartHour {
                    drawActivityBand(day: dayIndex, startHour: runStartHour, endHour: hour, values: runValues)
                }
                runStartHour = nil
                runValues.removeAll(keepingCapacity: true)
                previousRunHour = nil
            }

            for slot in day.slots {
                let state = RhythmValues.state(for: slot, metric: metric)
                let hourStart = startPoint(day: dayIndex, hour: CGFloat(slot.localHour))
                if metric == .weather {
                    drawWeather(context: context, slot: slot, start: hourStart, unit: unit, compact: compact)
                    continue
                }
                if case .value(let value) = state, value > 0 {
                    if let previousRunHour, slot.localHour != previousRunHour + 1 {
                        flushRun(endingAt: previousRunHour + 1)
                    }
                    if runStartHour == nil { runStartHour = slot.localHour }
                    runValues.append(value)
                    previousRunHour = slot.localHour
                    continue
                }
                if runStartHour != nil { flushRun(endingAt: slot.localHour) }
                switch state {
                case .missing:
                    let mark = CGPoint(x: hourStart.x + unit * 0.5, y: hourStart.y + 0.5)
                    var missingMark = Path()
                    missingMark.move(to: CGPoint(x: mark.x - 1, y: mark.y - trackHeight * 0.22))
                    missingMark.addLine(to: CGPoint(x: mark.x + 1, y: mark.y + trackHeight * 0.22))
                    context.stroke(missingMark, with: .color(Color(red: 0.52, green: 0.56, blue: 0.55).opacity(0.45)), lineWidth: 0.65)
                case .zero:
                    let center = CGPoint(x: hourStart.x + unit * 0.5, y: hourStart.y)
                    let dot = Path(ellipseIn: CGRect(x: center.x - 1, y: center.y - 1, width: 2, height: 2))
                    context.fill(dot, with: .color(Color(red: 0.39, green: 0.45, blue: 0.45).opacity(0.72)))
                case .knownCategory:
                    drawWeather(context: context, slot: slot, start: hourStart, unit: unit, compact: compact)
                case .value:
                    break
                }
            }
            if let previousRunHour { flushRun(endingAt: previousRunHour + 1) }
        }

        for hour in [0, 6, 12, 18, 24] {
            let point = startPoint(day: rowCount - 1, hour: CGFloat(hour))
            let axisText = Text(String(format: "%02d:00", hour))
                .font(.system(size: compact ? 6 : 7, weight: .semibold, design: .rounded))
                .foregroundColor(Color(red: 0.36, green: 0.41, blue: 0.42))
            context.draw(context.resolve(axisText), at: CGPoint(x: point.x, y: point.y + trackHeight + (compact ? 3 : 6)), anchor: .center)
        }
    }

    private func drawWeather(context: GraphicsContext, slot: RhythmSlot, start: CGPoint, unit: CGFloat, compact: Bool) {
        let visual = Formatters.weatherVisual(code: slot.weatherCode, hour: slot.localHour)
        let center = CGPoint(x: start.x + unit * 0.48, y: start.y)
        if slot.weatherCode != nil {
            let symbol = Text(Image(systemName: visual.symbol))
                .font(.system(size: compact ? 5.5 : 8, weight: .bold))
                .foregroundColor(visual.tint)
            context.draw(context.resolve(symbol), at: CGPoint(x: center.x, y: center.y - (slot.temperatureC == nil ? 0 : 2.0)), anchor: .center)
        }
        if let temperature = slot.temperatureC {
            let text = Text("\(Int(temperature.rounded()))°")
                .font(.system(size: compact ? 4.5 : 6, weight: .heavy, design: .rounded))
                .foregroundColor(Color(red: 0.25, green: 0.43, blue: 0.54))
            context.draw(context.resolve(text), at: CGPoint(x: center.x, y: center.y + (slot.weatherCode == nil ? 0 : 3)), anchor: .center)
        }
        if slot.weatherCode == nil, slot.temperatureC == nil {
            let mark = Path(ellipseIn: CGRect(x: center.x - 0.7, y: center.y - 0.7, width: 1.4, height: 1.4))
            context.stroke(mark, with: .color(Color.primary.opacity(0.3)), lineWidth: 0.5)
        }
    }
}

private struct RhythmDay: Identifiable {
    let date: String
    let slots: [RhythmSlot]
    var id: String { date }
}

struct RhythmDetailView: View {
    @ObservedObject var client: SummaryClient

    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            HStack(alignment: .top) {
                VStack(alignment: .leading, spacing: 3) {
                    Text("Haftanın ritmi")
                        .font(.system(size: 27, weight: .regular))
                    Text("Son 7 gün · Europe/Istanbul · \(client.datasetKind == "personal" ? "Kişisel" : "Sentetik")")
                        .font(.system(size: 11, weight: .medium))
                        .foregroundStyle(.secondary)
                }
                Spacer()
                Button("Yenile") { Task { await client.refresh() } }
                    .buttonStyle(.bordered)
            }

            RhythmSourcePicker(selection: Binding(
                get: { client.selectedRhythmMetric },
                set: { client.selectRhythmMetric($0) }
            ))

            if let error = client.errorMessage, client.summary == nil {
                ContentUnavailableView("Servise ulaşılamadı", systemImage: "wifi.slash", description: Text(error))
            } else if let summary = client.summary {
                HStack(alignment: .top, spacing: 10) {
                    screenAverageCard(summary.screenTime, compact: false)
                        .frame(width: 225)
                    WeeklyRhythmChart(slots: summary.rhythm.slots, metric: client.selectedRhythmMetric)
                        .padding(14)
                        .background(Color(red: 0.985, green: 0.983, blue: 0.965), in: RoundedRectangle(cornerRadius: 16))
                        .overlay(RoundedRectangle(cornerRadius: 16).stroke(Color.black.opacity(0.12), lineWidth: 1))
                }
                .frame(maxHeight: .infinity)
                HStack {
                    Text("Son güncelleme")
                    Spacer()
                    Text(Formatters.localTimestamp(summary.generatedAtUtc))
                }
                .font(.system(size: 10))
                .foregroundStyle(.secondary)
            }
        }
        .padding(22)
        .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)
        .background(.regularMaterial)
    }
}

@ViewBuilder
func screenAverageCard(_ screenTime: ScreenTimeSummary, compact: Bool) -> some View {
    VStack(alignment: .leading, spacing: compact ? 2 : 5) {
        Text("GÜNLÜK EKRAN SÜRESİ · ORTALAMA")
            .font(.system(size: compact ? 6 : 8, weight: .heavy, design: .rounded))
            .tracking(0.3)
            .foregroundStyle(Color(red: 0.28, green: 0.35, blue: 0.29))
            .lineLimit(2)
            .minimumScaleFactor(0.75)
        HStack(alignment: .firstTextBaseline, spacing: 2) {
            Text(Formatters.durationHours(screenTime.dailyAverageSeconds))
                .font(.system(size: compact ? 27 : 40, weight: .light, design: .rounded))
                .contentTransition(.numericText())
            Text("sa")
                .font(.system(size: compact ? 10 : 14, weight: .regular, design: .rounded))
        }
        .foregroundStyle(Color(red: 0.10, green: 0.13, blue: 0.13))
        if !compact {
            Text("7 günün ortalaması")
                .font(.system(size: 9, weight: .medium))
                .foregroundStyle(Color(red: 0.28, green: 0.35, blue: 0.29))
        }
        Spacer(minLength: 0)
        if !compact {
            ScreenSparkline(bars: screenTime.dailyBars.map(\.seconds))
                .frame(height: 17)
        }
    }
    .padding(compact ? 7 : 12)
    .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .leading)
    .background(Color(red: 0.78, green: 0.84, blue: 0.73), in: RoundedRectangle(cornerRadius: compact ? 9 : 14))
}

private struct ScreenSparkline: View {
    let bars: [Int]

    var body: some View {
        GeometryReader { geometry in
            let maxValue = CGFloat(max(1, bars.max() ?? 1))
            let points = bars.enumerated().map { index, value in
                CGPoint(
                    x: bars.count <= 1 ? 0 : geometry.size.width * CGFloat(index) / CGFloat(bars.count - 1),
                    y: geometry.size.height - geometry.size.height * CGFloat(value) / maxValue
                )
            }
            ZStack {
                Path { path in
                    path.move(to: CGPoint(x: 0, y: geometry.size.height * 0.55))
                    path.addLine(to: CGPoint(x: geometry.size.width, y: geometry.size.height * 0.55))
                }
                .stroke(Color(red: 0.32, green: 0.40, blue: 0.40).opacity(0.35), style: StrokeStyle(lineWidth: 0.6, dash: [3, 3]))
                Path { path in
                    guard let first = points.first else { return }
                    path.move(to: first)
                    for point in points.dropFirst() { path.addLine(to: point) }
                }
                .stroke(Color(red: 0.28, green: 0.38, blue: 0.39), style: StrokeStyle(lineWidth: 1.2, lineCap: .round, lineJoin: .round))
            }
        }
    }
}

enum RhythmDemoData {
    static func summary(now: Date = Date()) -> AppSummaryResponse {
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = Formatters.istanbulZone
        let localToday = calendar.startOfDay(for: now)
        let startDay = calendar.date(byAdding: .day, value: -6, to: localToday) ?? localToday
        let dateFormatter = DateFormatter()
        dateFormatter.calendar = calendar
        dateFormatter.timeZone = Formatters.istanbulZone
        dateFormatter.dateFormat = "yyyy-MM-dd"
        let isoFormatter = ISO8601DateFormatter()
        var slots: [RhythmSlot] = []
        var screenBars: [DailyScreenBar] = []

        for dayOffset in 0..<7 {
            let dayDate = calendar.date(byAdding: .day, value: dayOffset, to: startDay) ?? startDay
            let dayString = dateFormatter.string(from: dayDate)
            var dailyScreen = 0
            for hour in 0..<24 {
                let bucketDate = calendar.date(byAdding: .hour, value: hour, to: dayDate) ?? dayDate
                let screenSeconds: Double? = (8...10).contains(hour) || (14...18).contains(hour)
                    ? Double([1_420, 2_180, 2_640, 3_100, 2_050, 1_760, 2_940][(hour + dayOffset) % 7])
                    : Double((hour + dayOffset) % 3 == 0 ? 0 : 0)
                let classSeconds: Double? = dayOffset < 5 && (9...11).contains(hour) ? 3_600 : 0
                let sleepSeconds: Double? = (0...6).contains(hour) || hour >= 23 ? 3_600 : 0
                let spotifySeconds: Double? = (18...21).contains(hour) ? Double([1_120, 2_400, 3_000, 1_660][(hour + dayOffset) % 4]) : 0
                let githubEvents: Int? = hour == 10 || hour == 16 ? (dayOffset + hour) % 5 : 0
                let weatherCode = [0, 2, 3, 61, 2, 0, 1][(hour / 4 + dayOffset) % 7]
                let temperature = 7.0 + Double((hour + dayOffset * 2) % 12)
                if let screenSeconds { dailyScreen += Int(screenSeconds) }
                slots.append(RhythmSlot(
                    bucketUtc: isoFormatter.string(from: bucketDate),
                    localDate: dayString,
                    localHour: hour,
                    githubEvents: githubEvents,
                    spotifyPlayCount: spotifySeconds == 0 ? 0 : 1,
                    spotifyListenedSeconds: spotifySeconds,
                    screenSeconds: screenSeconds,
                    classSeconds: classSeconds,
                    macSleepSeconds: sleepSeconds,
                    temperatureC: temperature,
                    weatherCode: weatherCode
                ))
            }
            screenBars.append(DailyScreenBar(date: dayString, seconds: dailyScreen))
        }

        let moodDate = calendar.date(byAdding: .hour, value: 12, to: localToday) ?? now
        return AppSummaryResponse(
            datasetKind: "synthetic",
            days: 7,
            generatedAtUtc: isoFormatter.string(from: now),
            weatherNow: nil,
            screenTime: ScreenTimeSummary(totalSeconds: screenBars.reduce(0) { $0 + $1.seconds }, dailyAverageSeconds: 7 * 60 * 60 + 6 * 60, dailyBars: screenBars, topItems: []),
            spotify: SpotifySummary(playCount: 18, totalSeconds: 13_480, topGenres: [], recentTracks: []),
            github: GitHubSummary(totalYearContributions: 23, recentDays: []),
            schedule: ScheduleSummary(upcoming: []),
            mood: MoodSummary(entries: [MoodItem(entryId: "preview-synthetic", loggedAtUtc: isoFormatter.string(from: moodDate), score: 3)]),
            rhythm: RhythmSummary(timezone: "Europe/Istanbul", slots: slots)
        )
    }
}

extension RhythmMetric {
    var gradientColors: [Color] {
        switch self {
        case .github: return [Color(red: 0.79, green: 0.85, blue: 0.97), Color(red: 0.50, green: 0.66, blue: 0.93), Color(red: 0.30, green: 0.50, blue: 0.90)]
        case .spotify: return [Color(red: 0.97, green: 0.79, blue: 0.89), Color(red: 0.91, green: 0.63, blue: 0.81), .white, Color(red: 0.43, green: 0.31, blue: 0.48)]
        case .screen: return [Color(red: 0.97, green: 0.98, blue: 0.78), Color(red: 0.89, green: 0.94, blue: 0.23), Color(red: 0.76, green: 0.82, blue: 0.10)]
        case .course: return [Color(red: 0.89, green: 0.93, blue: 0.85), Color(red: 0.78, green: 0.84, blue: 0.72), Color(red: 0.65, green: 0.75, blue: 0.57)]
        case .sleep: return [Color(red: 0.66, green: 0.75, blue: 0.76), Color(red: 0.50, green: 0.60, blue: 0.62), Color(red: 0.28, green: 0.35, blue: 0.37)]
        case .weather: return [Color(red: 0.45, green: 0.75, blue: 0.91), Color(red: 0.32, green: 0.60, blue: 0.78)]
        }
    }

    func displayValue(_ rawValue: Double) -> String {
        switch self {
        case .screen, .course, .sleep, .spotify:
            return "\(Int((rawValue / 60).rounded()))"
        case .github:
            return "\(Int(rawValue.rounded()))"
        case .weather:
            return rawValue.formatted(.number.precision(.fractionLength(1)))
        }
    }
}

extension Formatters {
    static func localTimestamp(_ iso: String) -> String {
        guard let date = parseIso(iso) else { return iso }
        let formatter = DateFormatter()
        formatter.locale = Locale(identifier: "tr_TR")
        formatter.timeZone = istanbulZone
        formatter.dateFormat = "d MMM HH:mm"
        return formatter.string(from: date)
    }

    static func durationHours(_ seconds: Int) -> String {
        let hours = Double(seconds) / 3_600
        return hours.formatted(.number.precision(.fractionLength(1)))
    }
}
