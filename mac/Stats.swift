import Charts
import SwiftUI

struct Bar: Codable, Hashable { let label: String; let assigned, other: Int }
struct DayAvg: Codable, Hashable { let day: String; let avg: Int }
struct Top: Codable, Hashable { let kind, value: String; let secs: Int }
struct Stats: Codable {
    let total, active_days, avg_active_day: Int
    let bars: [Bar]
    let by_container: [Bucket]
    let by_weekday: [DayAvg]
    let top: [Top]
}
struct HeatDay: Codable { let date: String; let secs: Int }
struct Heat: Codable { let days: [HeatDay] }

struct StatsView: View {
    @ObservedObject var store: Store

    var body: some View {
        VStack(spacing: 12) {
            HStack(spacing: 12) {
                quad("Overview") { totals }
                quad("By container · Avg by weekday (active days)") { shares }
            }
            HStack(spacing: 12) {
                quad("Top items") { top }
                quad(heatTitle) { HeatmapView(store: store) }
            }
        }
        .padding(12)
    }

    var heatTitle: String {
        let days = store.heat?.days ?? []
        return "Last 12 months · \(days.reduce(0) { $0 + $1.secs } / 3600)h · \(days.count) days"
    }

    func quad<C: View>(_ title: String, @ViewBuilder _ content: () -> C) -> some View {
        VStack(alignment: .leading, spacing: 8) {
            Text(title).font(.caption).foregroundStyle(.secondary)
            content().frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)
        }
        .padding(12)
        .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)
        .background(RoundedRectangle(cornerRadius: 10).fill(Color.primary.opacity(0.04)))
    }

    @ViewBuilder var totals: some View {
        if let st = store.stats {
            VStack(alignment: .leading, spacing: 10) {
                HStack(spacing: 28) {
                    kpi("Total", fmtDur(st.total))
                    kpi("Avg / active day", fmtDur(st.avg_active_day))
                    kpi("Active days", "\(st.active_days)")
                }
                Chart {
                    ForEach(st.bars, id: \.label) { b in
                        BarMark(x: .value("When", b.label), y: .value("Hours", Double(b.assigned) / 3600))
                            .foregroundStyle(by: .value("Kind", "In a container"))
                        BarMark(x: .value("When", b.label), y: .value("Hours", Double(b.other) / 3600))
                            .foregroundStyle(by: .value("Kind", "Other"))
                    }
                }
                .chartForegroundStyleScale(["In a container": Color.accentColor, "Other": Color.gray.opacity(0.45)])
            }
        } else { ProgressView() }
    }

    @ViewBuilder var shares: some View {
        if let st = store.stats {
            VStack(alignment: .leading, spacing: 12) {  // uno sopra l altro: etichette intere
                Chart(st.by_container, id: \.name) { b in
                    BarMark(x: .value("Container", store.display(b.name)), y: .value("Hours", Double(b.secs) / 3600))
                        .foregroundStyle(b.name == "other" ? Color.gray.opacity(0.45) : Color.accentColor)
                        .annotation(position: .top) {
                            Text("\(st.total > 0 ? Int(Double(b.secs) / Double(st.total) * 100 + 0.5) : 0)%")
                                .font(.caption2).foregroundStyle(.secondary)
                        }
                }
                Chart(st.by_weekday, id: \.day) { d in
                    BarMark(x: .value("Day", d.day), y: .value("Hours", Double(d.avg) / 3600))
                        .foregroundStyle(Color.accentColor)
                        .annotation(position: .top) {
                            // ore intere: 11h43m -> 12, sotto la mezz'ora "<1"
                            Text(d.avg == 0 ? "" : d.avg < 1800 ? "<1" : "\(Int(Double(d.avg) / 3600 + 0.5))")
                                .font(.caption2).foregroundStyle(.secondary)
                        }
                }
            }
        } else { ProgressView() }
    }

    @ViewBuilder var top: some View {
        if let st = store.stats {
            ScrollView {
                VStack(spacing: 4) {
                    ForEach(st.top, id: \.self) { t in
                        HStack {
                            Image(systemName: kindIcon[t.kind] ?? "questionmark").opacity(0.6).frame(width: 16)
                            Text(t.kind == "path" ? shortPath(t.value) : t.value)
                                .lineLimit(1).truncationMode(.middle)
                            Spacer()
                            Text(fmtDur(t.secs)).foregroundStyle(.secondary).monospacedDigit()
                        }
                    }
                }
            }
        } else { ProgressView() }
    }

    func kpi(_ title: String, _ value: String) -> some View {
        VStack(alignment: .leading, spacing: 2) {
            Text(title).font(.caption).foregroundStyle(.secondary)
            Text(value).font(.system(size: 24, weight: .semibold)).monospacedDigit()
        }
    }
}

/// Ultimi 12 mesi come 12 mini-calendari (4×3) che riempiono il riquadro.
struct HeatmapView: View {
    @ObservedObject var store: Store
    static let iso: DateFormatter = {
        let f = DateFormatter(); f.locale = Locale(identifier: "en_US_POSIX"); f.dateFormat = "yyyy-MM-dd"; return f
    }()
    static let nice: DateFormatter = {
        let f = DateFormatter(); f.locale = Locale(identifier: "en_US_POSIX"); f.dateFormat = "EEE MMM d"; return f
    }()
    static let month: DateFormatter = {
        let f = DateFormatter(); f.locale = Locale(identifier: "en_US_POSIX"); f.dateFormat = "MMM yyyy"; return f
    }()

    func level(_ secs: Int) -> Double {
        switch secs {
        case 0: return 0
        case ..<(3 * 3600): return 0.3
        case ..<(6 * 3600): return 0.55
        case ..<(9 * 3600): return 0.8
        default: return 1
        }
    }

    func color(_ s: Int) -> Color { s > 0 ? Color.accentColor.opacity(level(s)) : Color.primary.opacity(0.07) }

    var body: some View {
        if store.heat == nil {
            ProgressView().controlSize(.small)
        } else {
            let secs = Dictionary((store.heat?.days ?? []).map { ($0.date, $0.secs) }, uniquingKeysWith: +)
            let cal = Calendar(identifier: .gregorian)
            let today = cal.startOfDay(for: Date())
            let thisMonth = cal.date(from: cal.dateComponents([.year, .month], from: today))!
            VStack(spacing: 6) {
                GeometryReader { g in
                    let gap: CGFloat = 12, sp: CGFloat = 2
                    let w = ((g.size.width - 3 * gap) / 4 - 6 * sp) / 7
                    let h = ((g.size.height - 2 * gap) / 3 - 14 - 5 * sp) / 6
                    let cell = max(3, min(w, h))
                    Grid(horizontalSpacing: gap, verticalSpacing: gap) {
                        ForEach(0..<3, id: \.self) { row in
                            GridRow {
                                ForEach(0..<4, id: \.self) { col in
                                    let m = cal.date(byAdding: .month, value: row * 4 + col - 11, to: thisMonth)!
                                    month(m, cal: cal, today: today, secs: secs, cell: cell, sp: sp)
                                }
                            }
                        }
                    }
                    .frame(width: g.size.width, height: g.size.height)
                }
                HStack(spacing: 3) {
                    Spacer()
                    Text("Less").font(.caption2).foregroundStyle(.secondary)
                    ForEach([0, 1, 4, 7, 10], id: \.self) { h in
                        RoundedRectangle(cornerRadius: 2).fill(color(h * 3600)).frame(width: 9, height: 9)
                    }
                    Text("More · 0 · <3h · <6h · <9h · 9h+").font(.caption2).foregroundStyle(.secondary)
                }
            }
        }
    }

    func month(_ m: Date, cal: Calendar, today: Date, secs: [String: Int], cell: CGFloat, sp: CGFloat) -> some View {
        let n = cal.range(of: .day, in: .month, for: m)!.count
        let lead = (cal.component(.weekday, from: m) + 5) % 7  // lunedi' = 0
        return VStack(alignment: .leading, spacing: sp) {
            Text(Self.month.string(from: m)).font(.system(size: 10)).foregroundStyle(.secondary).frame(height: 12)
            ForEach(0..<6, id: \.self) { r in
                HStack(spacing: sp) {
                    ForEach(0..<7, id: \.self) { c in
                        let d = r * 7 + c - lead + 1
                        if d >= 1 && d <= n, let day = cal.date(byAdding: .day, value: d - 1, to: m), day <= today {
                            let key = Self.iso.string(from: day)
                            let s = secs[key] ?? 0
                            RoundedRectangle(cornerRadius: 2).fill(color(s))
                                .frame(width: cell, height: cell)
                                .help("\(Self.nice.string(from: day)) · \(fmtDur(s))")
                                .onTapGesture { store.jump(to: key) }
                        } else {
                            Color.clear.frame(width: cell, height: cell)
                        }
                    }
                }
            }
        }
    }
}
