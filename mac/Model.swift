import AppKit
import UniformTypeIdentifiers

struct Item: Codable, Hashable, Identifiable {
    let kind, value, container: String
    let secs: Int
    let override: Bool
    let app: String  // app di appartenenza (file e app); vuoto per siti e cartelle
    var id: String { "\(kind)|\(value)|\(container)" }
}

struct Bucket: Codable, Hashable {
    let name: String
    let secs: Int
    var group: String? = nil  // capogruppo, se il container e' raggruppato
    var archived: String? = nil  // data di archiviazione, se archiviato
}

struct Summary: Codable {
    let label, from, to: String
    var other_name: String? = nil  // etichetta di "other" (default general)
    let total: Int
    let containers: [Bucket]
    let items: [Item]
}

/// Campo di testo aperto nella colonna Containers: nuovo container (con le voci rilasciate) o rinomina.
enum Editing: Equatable {
    case new(items: [Item], always: Bool)
    case rename(String)
}

/// Una riga navigabile della vista a colonne (la stessa lista serve a disegnare e alla tastiera).
enum Row: Hashable {
    case all
    case container(Bucket, child: Bool = false)
    case cgroup(name: String, secs: Int)  // raggruppamento di container: capogruppo + i suoi
    case newContainer
    case item(Item, child: Bool = false, parent: Bool = false)  // parent = dentro il gruppo di un'app/sito
    case app(name: String, secs: Int, container: String?, pinned: Bool, kind: String)  // app/sito con piu' voci: gruppo aperto di default
    // container/pinned: solo se tutti i file stanno nello stesso container (pinned = tutti per regola)
    case group(key: String, count: Int, secs: Int)  // voci < 2m, chiuso di default
}

let ignored = "ignored"
let smallSecs = 120  // voci sotto i 2 minuti: raccolte in un gruppo

/// Come fmt_dur in cli.py: minuti arrotondati, "1h01m".
func fmtDur(_ s: Int) -> String {
    let m = Int(Double(s) / 60.0 + 0.5)
    return m >= 60 ? "\(m / 60)h" + String(format: "%02d", m % 60) + "m" : "\(m)m"
}

func shortPath(_ p: String) -> String {
    let home = ProcessInfo.processInfo.environment["HOME"] ?? NSHomeDirectory()  // $HOME: anche nella demo
    return p.hasPrefix(home) ? "~" + p.dropFirst(home.count) : p
}

/// Tutta la logica sta in Python: qui si chiama `ttt` e si mostra il risultato.
@MainActor final class Store: ObservableObject {
    @Published var summary: Summary?
    @Published var stats: Stats?
    @Published var heat: Heat?
    @Published var period = UserDefaults.standard.string(forKey: "period") ?? "daily"  // -period per gli screenshot
    @Published var offset = 0
    @Published var message: String?
    @Published var error: String?
    @Published var editing: Editing?
    @Published var filter: String?               // nil = All
    @Published var expanded: Set<String> = []    // gruppi < 2m aperti (chiave: kind o "app:Nome")
    @Published var collapsedApps = Set(UserDefaults.standard.stringArray(forKey: "collapsedApps") ?? []) {
        didSet { UserDefaults.standard.set(Array(collapsedApps), forKey: "collapsedApps") }
    }
    @Published var sel: (col: Int, row: Int)? = nil
    @Published var layout = UserDefaults.standard.string(forKey: "layout") ?? "columns" {
        didSet { UserDefaults.standard.set(layout, forKey: "layout"); reload() }
    }
    private var generation = 0
    private var undoable = 0
    private var clearTask: Task<Void, Never>?

    /// Dove sta `ttt`: il repo (installazione da sorgente, TTTRepo in Info.plist), le Resources
    /// dell'app scaricata (DMG), o accanto all'eseguibile (binario `menubar` nel repo).
    nonisolated static var codeDir: URL {
        if let repo = Bundle.main.infoDictionary?["TTTRepo"] as? String, !repo.isEmpty {
            return URL(fileURLWithPath: repo)
        }
        if let res = Bundle.main.resourceURL, FileManager.default.fileExists(atPath: res.appendingPathComponent("ttt").path) {
            return res
        }
        return Bundle.main.executableURL!.resolvingSymlinksInPath().deletingLastPathComponent()
    }

    /// App scaricata: il codice Python e' dentro il bundle.
    nonisolated static var standalone: Bool { codeDir == Bundle.main.resourceURL }

    nonisolated static func ttt(_ args: [String]) -> String {
        // nell'app il repo e il python sono scritti in Info.plist da `ttt menubar on`
        let info = Bundle.main.infoDictionary ?? [:]
        let dir = Store.codeDir
        let p = Process()
        // launchd ha un PATH minimo: serve il python giusto (env TTT_PYTHON o Info.plist)
        if let py = ProcessInfo.processInfo.environment["TTT_PYTHON"] ?? info["TTTPython"] as? String, !py.isEmpty {
            p.executableURL = URL(fileURLWithPath: py)
            p.arguments = [dir.appendingPathComponent("ttt").path] + args
        } else {
            p.executableURL = URL(fileURLWithPath: "/usr/bin/env")
            p.arguments = ["python3", dir.appendingPathComponent("ttt").path] + args
        }
        let out = Pipe()
        p.standardOutput = out
        p.standardError = out
        do { try p.run() } catch { return "error: can't run ttt: \(error.localizedDescription)" }
        let data = out.fileHandleForReading.readDataToEndOfFile()
        p.waitUntilExit()
        return String(decoding: data, as: UTF8.self).trimmingCharacters(in: .whitespacesAndNewlines)
    }

    private func run(_ args: [String]) async -> String {
        await Task.detached { Store.ttt(args) }.value
    }

    private func decode<T: Decodable>(_ out: String, _: T.Type) -> T? {
        if let v = try? JSONDecoder().decode(T.self, from: Data(out.utf8)) { error = nil; return v }
        if let e = try? JSONDecoder().decode([String: String].self, from: Data(out.utf8)) {
            error = e["error"]
        } else {
            error = out.isEmpty ? "ttt returned nothing" : out
        }
        return nil
    }

    func reload() {
        generation += 1
        let gen = generation
        let args = [period, "--json", "--offset", String(offset)]
        let wantStats = layout == "stats"
        Task {
            let out = await run(args)
            guard gen == generation else { return }  // risposta vecchia: ignorata
            if let s = decode(out, Summary.self) { summary = s }
            if wantStats {
                let st = await run(args + ["--stats"])
                guard gen == generation else { return }
                if let s = decode(st, Stats.self) { stats = s }
                if heat == nil, let h = decode(await run(["heatmap", "--json"]), Heat.self) { heat = h }
            }
        }
    }

    func setPeriod(_ p: String) { period = p; offset = 0; sel = nil; reload() }
    func step(_ d: Int) { offset = min(0, offset + d); reload() }

    /// Dalla heatmap: vista colonne su quel giorno.
    func jump(to date: String) {
        let f = DateFormatter()
        f.locale = Locale(identifier: "en_US_POSIX")
        f.dateFormat = "yyyy-MM-dd"
        guard let d = f.date(from: date) else { return }
        let cal = Calendar.current
        let days = cal.dateComponents([.day], from: cal.startOfDay(for: d), to: cal.startOfDay(for: Date())).day ?? 0
        period = "daily"
        offset = -max(0, days)
        filter = nil
        sel = nil
        layout = "columns"  // didSet ricarica
    }

    // MARK: colonne

    /// Nome mostrato: "other" ha un'etichetta scelta dall'utente (default general).
    func display(_ name: String) -> String {
        name == "other" ? (summary?.other_name ?? "general") : name
    }

    /// Voci visibili di un tipo col filtro attuale (ignored solo se è lui il filtro).
    func items(_ kind: String) -> [Item] {
        (summary?.items ?? []).filter {
            $0.kind == kind && (filter == nil ? $0.container != ignored : filterNames.contains($0.container))
        }
    }

    /// Container mostrati dal filtro: uno solo, o un raggruppamento intero ("group:nome").
    var filterNames: Set<String> {
        guard let f = filter else { return [] }
        guard f.hasPrefix("group:") else { return [f] }
        let name = String(f.dropFirst(6))
        return Set([name] + (summary?.containers ?? []).filter { $0.group == name }.map(\.name))
    }

    func columns() -> [[Row]] {
        let cs = summary?.containers ?? []
        let real = cs.filter { $0.name != ignored && ($0.archived ?? "").isEmpty }
        let archived = cs.filter { !($0.archived ?? "").isEmpty }
        var first: [Row] = [.all]
        for b in real where (b.group ?? "").isEmpty {
            let kids = real.filter { $0.group == b.name }
            if kids.isEmpty { first.append(.container(b)); continue }
            first.append(.cgroup(name: b.name, secs: b.secs + kids.reduce(0) { $0 + $1.secs }))
            first += ([b] + kids).map { .container($0, child: true) }
        }
        first.append(.newContainer)
        if let ig = cs.first(where: { $0.name == ignored }) { first.append(.container(ig)) }
        if !archived.isEmpty {  // progetti finiti: chiusi in fondo, i dati restano
            first.append(.group(key: "archive", count: archived.count, secs: archived.reduce(0) { $0 + $1.secs }))
            if expanded.contains("archive") { first += archived.map { .container($0, child: true) } }
        }
        return [first, grouped(["site", "page"], key: "site"), grouped(["app", "doc"], key: "app"),
                flat(items("path"), key: "path")]
    }

    /// Voci >= 2m, poi il gruppo chiuso con le piccole.
    private func flat(_ all: [Item], key: String, child: Bool = false, parent: Bool = false) -> [Row] {
        let big = all.filter { $0.secs >= smallSecs }.map { Row.item($0, child: child, parent: parent) }
        let small = all.filter { $0.secs < smallSecs }
        if small.isEmpty { return big }
        let g = Row.group(key: key, count: small.count, secs: small.reduce(0) { $0 + $1.secs })
        return big + [g] + (expanded.contains(key) ? small.map { Row.item($0, child: true, parent: parent) } : [])
    }

    /// Colonne Sites/Apps: un sito con piu' pagine o un'app con piu' file diventa un gruppo
    /// (aperto finche' non lo chiudi). kinds[0] = la voce "intera" (sito o app).
    private func grouped(_ kinds: [String], key: String) -> [Row] {
        let all = kinds.flatMap { items($0) }
        var byApp: [String: [Item]] = [:]
        for it in all { byApp[it.app, default: []].append(it) }
        let apps = byApp.map { (name: $0.key, items: $0.value.sorted { $0.secs > $1.secs },
                                secs: $0.value.reduce(0) { $0 + $1.secs }) }
            .sorted { $0.secs > $1.secs }
        var rows: [Row] = []
        var small: [Item] = []
        for a in apps {
            if a.secs < smallSecs { small += a.items; continue }
            if a.items.count == 1 { rows.append(.item(a.items[0])); continue }
            let cs = Set(a.items.map(\.container))
            let same = cs.count == 1 ? cs.first : nil
            rows.append(.app(name: a.name, secs: a.secs, container: same,
                             pinned: same != nil && same != "other" && a.items.allSatisfy { !$0.override },
                             kind: kinds[0]))
            if !collapsedApps.contains(a.name) {
                rows += flat(a.items, key: "app:" + a.name, child: true, parent: true)
            }
        }
        if !small.isEmpty {
            rows.append(.group(key: key, count: small.count, secs: small.reduce(0) { $0 + $1.secs }))
            if expanded.contains(key) { rows += small.sorted { $0.secs > $1.secs }.map { Row.item($0, child: true) } }
        }
        return rows
    }

    /// App mostrate come gruppo (con piu' file) nella vista attuale.
    var appGroups: [String] {
        columns()[1...2].flatMap { $0 }.compactMap { if case .app(let name, _, _, _, _) = $0 { return name } else { return nil } }
    }

    /// Qualcosa e' aperto? (un'app con i suoi file o un gruppo "under 2m")
    var anyOpen: Bool { !expanded.isEmpty || appGroups.contains { !collapsedApps.contains($0) } }

    /// Un clic: chiude tutto se qualcosa e' aperto, altrimenti apre tutto (anche gli "under 2m").
    func toggleAll() {
        let groups = appGroups
        if anyOpen {
            collapsedApps.formUnion(groups)
            expanded = []
        } else {
            collapsedApps.subtract(groups)
            expanded = Set(["site", "app", "path"] + groups.map { "app:" + $0 })  // chiavi dei gruppi "under 2m"
        }
    }

    /// Blocchi da disegnare con uno sfondo: un'app con i suoi file, o un gruppo "under 2m" con le sue voci.
    static func blocks(_ rows: [Row]) -> [(range: Range<Int>, group: Bool, key: String)] {
        var out: [(range: Range<Int>, group: Bool, key: String)] = []
        for (i, row) in rows.enumerated() {
            let starts: Bool, inside: Bool
            var key = ""
            switch row {
            case .app(let name, _, _, _, _): starts = true; inside = false; key = name
            case .group(let k, _, _): starts = !k.hasPrefix("app:"); inside = k.hasPrefix("app:"); key = k
            case .cgroup(let name, _): starts = true; inside = false; key = "container:" + name
            case .container(_, let child): starts = false; inside = child
            case .item(_, let child, _): starts = false; inside = child
            default: starts = false; inside = false
            }
            if inside, let last = out.last, last.group, last.range.upperBound == i {
                out[out.count - 1].range = last.range.lowerBound..<(i + 1)
            } else {
                out.append((i..<(i + 1), starts, key))
            }
        }
        return out
    }

    /// La voce che un tasto o un drag sposta: un file, un'app, un sito… (riga app = app intera).
    func movable(_ row: Row?) -> Item? {
        switch row {
        case .item(let it, _, _)?: return it
        case .app(let name, let secs, _, _, let kind)?:
            return Item(kind: kind, value: name, container: "", secs: secs, override: false, app: name)
        default: return nil
        }
    }

    func tap(_ row: Row, col: Int, index: Int) {
        // gruppi e "+ New container" sono azioni, non voci: il clic non li lascia selezionati
        switch row {
        case .group, .newContainer, .app: break
        default: sel = (col, index)
        }
        switch row {
        case .all: filter = nil
        case .container(let b, _): filter = b.name
        case .cgroup(let name, _): filter = "group:" + name
        case .group(let key, _, _): toggle(key)
        case .app(let name, _, _, _, _):
            if collapsedApps.contains(name) { collapsedApps.remove(name) } else { collapsedApps.insert(name) }
        case .newContainer: editing = .new(items: [], always: false)  // la riga diventa un campo
        default: break
        }
    }

    func toggle(_ kind: String) {
        if expanded.contains(kind) { expanded.remove(kind) } else { expanded.insert(kind) }
    }

    // MARK: tastiera


    /// Ritorna true se il tasto è stato usato.
    func key(_ code: UInt16, shift: Bool) -> Bool {
        let cols = columns()
        var (c, r) = sel ?? (1, -1)
        switch code {
        case 125, 126:  // ↓ ↑
            r = max(0, min(r + (code == 125 ? 1 : -1), cols[c].count - 1))
        case 123, 124:  // ← →
            let nc = c + (code == 124 ? 1 : -1)
            guard nc >= 0, nc < cols.count, !cols[nc].isEmpty else { return true }
            c = nc
            r = max(0, min(r, cols[c].count - 1))
        case 36:  // invio
            if let row = cell(cols, c, r) { tap(row, col: c, index: r) }
            return true
        case 51:  // ⌫ = ignora
            if let it = movable(cell(cols, c, r)) { move(it, to: ignored, always: shift) }
            return true
        default:
            return false
        }
        guard cols[c].indices.contains(r) else { return true }
        sel = (c, r)
        if c == 0 {  // nella colonna container la selezione è il filtro
            switch cols[0][r] {
            case .container(let b, _): filter = b.name
            case .cgroup(let name, _): filter = "group:" + name
            case .all: filter = nil
            default: break
            }
        }
        return true
    }

    private func cell(_ cols: [[Row]], _ c: Int, _ r: Int) -> Row? {
        cols.indices.contains(c) && cols[c].indices.contains(r) ? cols[c][r] : nil
    }

    // MARK: scritture

    func move(_ item: Item, to container: String, always: Bool) {
        if !always && item.container == container { return }
        guard let s = summary else { return }
        let args = always
            ? ["move", item.kind, item.value, container, "--always"]
            : ["move", item.kind, item.value, container, "--from", s.from, "--to", s.to]
        // file e pagine: la regola "sempre" resta legata alla loro app o sito
        let scoped = ["doc", "page"].contains(item.kind) ? args + ["--in", item.app] : args
        write(scoped) { out in
            if out.hasPrefix("moved") || out.contains("now always goes to") { self.undoable += 1 }
        }
    }

    /// Scritture in fila: due ttt in parallelo perderebbero uno spostamento (read-modify-write).
    private var chain: Task<Void, Never>?
    private func write(_ args: [String], then: @escaping (String) -> Void = { _ in }) {
        let prev = chain
        chain = Task {
            await prev?.value
            let out = await run(args)
            then(out)
            show(out)
            heat = nil  // i totali sono cambiati
            reload()
        }
    }

    /// Invio nel campo della colonna: crea (e sposta le voci rilasciate) o rinomina. Validazione in ttt.
    func submit(_ raw: String) {
        let name = raw.trimmingCharacters(in: .whitespaces)
        guard let e = editing else { return }
        editing = nil
        if name.isEmpty { return }
        switch e {
        case .rename(let old):
            if name != display(old) { counted(["containers", "rename", old, name]) }
        case .new(let items, let always):
            if items.isEmpty {
                counted(["containers", "new", name])
            } else {
                items.forEach { move($0, to: name, always: always) }  // move crea il container
            }
        }
    }

    func archive(_ name: String, _ on: Bool) { counted(["containers", on ? "archive" : "unarchive", name]) }

    /// Scrittura che ⌘Z puo' annullare (se ttt non ha risposto con un errore).
    private func counted(_ args: [String]) {
        write(args) { out in
            if !["no ", "can't", "invalid", "usage", "error", "container '"].contains(where: out.hasPrefix) {
                self.undoable += 1
            }
        }
    }

    /// CSV di un container (periodo visto o tutto) salvato dove sceglie l'utente.
    func export(_ name: String, all: Bool) {
        guard let s = summary else { return }
        let panel = NSSavePanel()
        panel.nameFieldStringValue = "\(display(name))-\(all ? "all" : s.from == s.to ? s.from : s.from + "_" + s.to).csv"
        panel.allowedContentTypes = [.commaSeparatedText]
        guard panel.runModal() == .OK, let url = panel.url else { return }
        let args = ["export", name] + (all ? [] : ["--from", s.from, "--to", s.to])
        Task {
            let csv = await run(args)
            guard csv.hasPrefix("date,") else { show(csv); return }
            do {
                try (csv + "\n").write(to: url, atomically: true, encoding: .utf8)
                show("Exported \(url.lastPathComponent)")
            } catch { show("Export failed: \(error.localizedDescription)") }
        }
    }

    /// Container trascinato su un altro: raggruppamento (vuoto = esce dal gruppo).
    func group(_ child: String, under parent: String?) {
        counted(["containers"] + (parent.map { ["group", child, $0] } ?? ["ungroup", child]))
    }

    /// Solo le mosse fatte da questa finestra: mai tornare a backup vecchi di giorni.
    func undo() {
        guard undoable > 0 else { show("Nothing to undo in this window"); return }
        undoable -= 1
        write(["undo"])
    }

    func show(_ msg: String) {
        message = msg.prefix(1).uppercased() + msg.dropFirst()  // i messaggi di ttt sono minuscoli
        clearTask?.cancel()
        clearTask = Task {
            try? await Task.sleep(nanoseconds: 4_000_000_000)
            if !Task.isCancelled { message = nil }
        }
    }
}
