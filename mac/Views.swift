import SwiftUI

let kindTitle = ["app": "Apps", "site": "Sites", "path": "Folders"]
let kindIcon = ["app": "app", "site": "globe", "path": "folder", "doc": "doc", "page": "doc.richtext"]

/// Pastello per l'n-esimo gruppo della colonna: gruppi vicini hanno sempre colori diversi.
func pastel(_ key: String, _ n: Int) -> Color {
    if ["site", "app", "path", "archive"].contains(key) { return .gray }  // "under 2m" e archivio: neutri
    let hues: [Double] = [0.33, 0.08, 0.83, 0.5, 0.15, 0.95, 0.7, 0.58]  // niente azzurro per primo: sembra la selezione
    return Color(hue: hues[n % hues.count], saturation: 0.55, brightness: 0.95)
}

/// Testo di una voce: nel gruppo di un'app/sito il tempo senza file e' "(no title)";
/// fuori dal gruppo un file/pagina porta il nome della sua app/sito.
func label(_ it: Item, parent: Bool) -> String {
    if it.kind == "path" { return shortPath(it.value) }
    if (it.kind == "app" || it.kind == "site") && parent { return "(No title)" }
    if (it.kind == "doc" || it.kind == "page") && !parent { return "\(it.app) · \(it.value)" }
    return it.value
}

struct ContentView: View {
    @ObservedObject var store: Store

    var body: some View {
        VStack(spacing: 0) {
            header
            Divider()
            if let e = store.error {
                Spacer(); Text(e).foregroundStyle(.secondary); Spacer()
            } else if store.layout == "stats" {
                StatsView(store: store)
            } else if store.summary != nil {
                ColumnsLayout(store: store)
            } else {
                Spacer(); ProgressView(); Spacer()
            }
            Divider()
            Text(store.message ?? hint)
                .font(.caption).foregroundStyle(store.message == nil ? .secondary : .primary)
                .lineLimit(1).truncationMode(.middle)
                .frame(maxWidth: .infinity, alignment: .leading)
                .padding(.horizontal, 12).padding(.vertical, 6)
        }
        .frame(minWidth: 820, minHeight: 480)
    }

    var periodWord: String {
        switch store.period {
        case "weekly": return "this week"
        case "monthly": return "this month"
        default: return store.offset == 0 ? "today" : "this day"
        }
    }

    var hint: String {
        store.layout == "stats" ? "Click a day in the heatmap to open it"
            : "Drag onto a container: only \(periodWord) · ⇧ Drag: always · ↑↓←→ Select · ⌫ Ignore · ⇧⌫ Ignore always · ⌘Z Undo · Right-click a container for more"
    }

    var header: some View {
        HStack(spacing: 10) {
            HStack(spacing: 2) {  // frecce affiancate, prima della data
                Button { store.step(-1) } label: { Image(systemName: "chevron.left").frame(width: 22, height: 20) }
                    .help("Previous")
                Button { store.step(1) } label: { Image(systemName: "chevron.right").frame(width: 22, height: 20) }
                    .disabled(store.offset == 0).help("Next")
            }
            Text(store.summary?.label ?? "…").font(.headline)
            Text(fmtDur(store.summary?.total ?? 0)).foregroundStyle(.secondary).monospacedDigit()
            Spacer()
            if store.layout == "columns" {
                Button { store.toggleAll() } label: {
                    Image(systemName: store.anyOpen ? "rectangle.compress.vertical" : "rectangle.expand.vertical")
                }
                .help(store.anyOpen ? "Collapse all groups" : "Expand all groups")
            }
            Picker("", selection: $store.layout) {
                Text("Columns").tag("columns"); Text("Stats").tag("stats")
            }
            .pickerStyle(.segmented).fixedSize()
            Button { store.undo() } label: { Image(systemName: "arrow.uturn.backward") }
                .keyboardShortcut("z", modifiers: .command)
                .help("Undo last move (⌘Z)")
            Picker("", selection: Binding(get: { store.period }, set: { store.setPeriod($0) })) {
                Text("Day").tag("daily"); Text("Week").tag("weekly"); Text("Month").tag("monthly")
            }
            .pickerStyle(.segmented).fixedSize()
        }
        .buttonStyle(.borderless)
        .padding(.horizontal, 12).padding(.vertical, 8)
    }
}

// MARK: - drag & drop

func payload(_ item: Item) -> String {
    String(decoding: (try? JSONEncoder().encode(item)) ?? Data(), as: UTF8.self)
}

/// Zona di rilascio: container esistente, oppure nil = "+ New container" (chiede il nome).
struct DropTarget: ViewModifier {
    @ObservedObject var store: Store
    let container: String?
    @State private var targeted = false

    func body(content: Content) -> some View {
        content
            .overlay(RoundedRectangle(cornerRadius: 6).stroke(Color.accentColor, lineWidth: 2)
                .opacity(targeted ? 1 : 0))
            .dropDestination(for: String.self) { strs, _ in
                // un container trascinato su un altro: raggruppamento
                let moved = strs.filter { $0.hasPrefix("container:") }.map { String($0.dropFirst(10)) }
                if !moved.isEmpty {
                    guard let c = container else { return false }
                    moved.filter { $0 != c }.forEach { store.group($0, under: c) }
                    return true
                }
                let always = NSEvent.modifierFlags.contains(.shift)
                let items = strs.compactMap { try? JSONDecoder().decode(Item.self, from: Data($0.utf8)) }
                if items.isEmpty { return false }
                if let c = container {
                    items.forEach { store.move($0, to: c, always: always) }
                } else {
                    store.editing = .new(items: items, always: always)  // la riga diventa un campo
                }
                return true
            } isTargeted: { targeted = $0 }
    }
}

/// Campo nella colonna (nuovo container o rinomina): Invio conferma, Esc annulla.
struct InlineField: View {
    @ObservedObject var store: Store
    let initial: String
    @State private var text = ""
    @FocusState private var focused: Bool

    var body: some View {
        TextField("Name", text: $text)
            .textFieldStyle(.roundedBorder)
            .focused($focused)
            .onAppear { text = initial; focused = true }
            .onSubmit { store.submit(text) }
            .onExitCommand { store.editing = nil }
    }
}

/// Tasto destro su un container.
struct ContainerMenu: View {
    @ObservedObject var store: Store
    let b: Bucket

    var body: some View {
        if b.name != ignored {
            Button("Rename…") { store.editing = .rename(b.name) }
        }
        if b.name != "other" && b.name != ignored {
            if (b.archived ?? "").isEmpty {
                Button("Archive") { store.archive(b.name, true) }
            } else {
                Button("Unarchive") { store.archive(b.name, false) }
            }
            if !(b.group ?? "").isEmpty {
                Button("Remove from group") { store.group(b.name, under: nil) }
            }
        }
        Divider()
        Button("Export \(periodName)…") { store.export(b.name, all: false) }
        Button("Export all time…") { store.export(b.name, all: true) }
    }

    var periodName: String {
        ["weekly": "this week", "monthly": "this month"][store.period] ?? (store.offset == 0 ? "today" : "this day")
    }
}

// MARK: - vista a colonne

/// Riga con hover e selezione; il contenuto lo decide chi la usa.
struct RowShell<Content: View>: View {
    let selected: Bool
    var filtered = false
    @ViewBuilder let content: Content
    @State private var hover = false

    var body: some View {
        HStack(spacing: 6) { content }
            .padding(.vertical, 3).padding(.horizontal, 6)
            .foregroundStyle(selected ? Color.white : Color.primary)
            .background(RoundedRectangle(cornerRadius: 5).fill(
                selected ? Color.accentColor
                    : filtered ? Color.accentColor.opacity(0.18)
                    : hover ? Color.primary.opacity(0.07) : .clear))
            .contentShape(Rectangle())
            .onHover { hover = $0 }
    }
}

struct ColumnsLayout: View {
    @ObservedObject var store: Store

    var body: some View {
        let cols = store.columns()
        HStack(alignment: .top, spacing: 0) {
            column(0, "Containers", store.summary?.total ?? 0, cols[0])
                .background(.regularMaterial)
            ForEach(Array(["site", "app", "path"].enumerated()), id: \.offset) { i, kind in
                Divider()
                column(i + 1, kindTitle[kind]!,
                       (store.items(kind) + store.items(["app": "doc", "site": "page"][kind] ?? "")).reduce(0) { $0 + $1.secs },
                       cols[i + 1])
            }
        }
    }

    func column(_ c: Int, _ title: String, _ total: Int, _ rows: [Row]) -> some View {
        VStack(alignment: .leading, spacing: 0) {
            HStack {
                Text(title).font(.headline)
                Spacer()
                Text(fmtDur(total)).foregroundStyle(.secondary).monospacedDigit()
            }
            .padding(.horizontal, 12).padding(.vertical, 8)
            ScrollViewReader { proxy in
                ScrollView {
                    VStack(spacing: 3) {
                        let blocks = Store.blocks(rows)
                        let groupIndex = Dictionary(uniqueKeysWithValues: blocks.filter(\.group).enumerated()
                            .map { ($1.range.lowerBound, $0) })
                        ForEach(blocks, id: \.range.lowerBound) { b in
                            let tint = pastel(b.key, groupIndex[b.range.lowerBound] ?? 0)
                            VStack(spacing: 1) {
                                ForEach(b.range, id: \.self) { r in cell(rows[r], c, r).id(r) }
                            }
                            .padding(.horizontal, 3).padding(.vertical, b.group ? 3 : 0)  // bordi allineati dentro e fuori dai gruppi
                            .background(RoundedRectangle(cornerRadius: 8)
                                .fill(b.group ? tint.opacity(0.13) : .clear))
                            .overlay(RoundedRectangle(cornerRadius: 8)
                                .stroke(b.group ? tint.opacity(0.3) : .clear))
                        }
                    }
                    .padding(.horizontal, 6).padding(.bottom, 8)
                }
                .onChange(of: store.sel?.row) { _, new in
                    if store.sel?.col == c, let new { proxy.scrollTo(new) }
                }
            }
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .top)
    }

    @ViewBuilder
    func cell(_ row: Row, _ c: Int, _ r: Int) -> some View {
        let selected = store.sel?.col == c && store.sel?.row == r
        switch row {
        case .all:
            RowShell(selected: selected, filtered: store.filter == nil) {
                Image(systemName: "square.stack").frame(width: 16)
                Text("All"); Spacer()
                Text(fmtDur(store.summary?.total ?? 0)).opacity(0.6).monospacedDigit()
            }
            .onTapGesture { store.tap(row, col: c, index: r) }
            .dropDestination(for: String.self) { strs, _ in  // container su All = esce dal gruppo
                let moved = strs.filter { $0.hasPrefix("container:") }.map { String($0.dropFirst(10)) }
                moved.forEach { store.group($0, under: nil) }
                return !moved.isEmpty
            }
        case .cgroup(let name, let secs):
            RowShell(selected: selected, filtered: store.filter == "group:" + name) {
                Image(systemName: "square.stack.3d.up").font(.caption).frame(width: 16)
                Text(name).fontWeight(.medium).lineLimit(1)
                Spacer()
                Text(fmtDur(secs)).opacity(0.6).monospacedDigit()
            }
            .onTapGesture { store.tap(row, col: c, index: r) }
            .modifier(DropTarget(store: store, container: name))
            .contextMenu {
                if let b = store.summary?.containers.first(where: { $0.name == name }) { ContainerMenu(store: store, b: b) }
            }
        case .container(let b, let child):
            RowShell(selected: selected, filtered: store.filter == b.name) {
                Image(systemName: b.name == "other" ? "tray" : b.name == ignored ? "eye.slash"
                      : (b.archived ?? "").isEmpty ? "shippingbox" : "archivebox")
                    .font(.caption).opacity(0.6).frame(width: 16)
                if store.editing == .rename(b.name) {
                    InlineField(store: store, initial: store.display(b.name))
                } else {
                    Text(store.display(b.name)).lineLimit(1)
                }
                Spacer()
                Text(fmtDur(b.secs)).opacity(0.6).monospacedDigit()
            }
            .contextMenu { ContainerMenu(store: store, b: b) }
            .opacity(b.name == ignored ? 0.55 : 1)
            .padding(.top, b.name == ignored ? 14 : 0)
            .padding(.leading, child ? 18 : 0)
            .onTapGesture { store.tap(row, col: c, index: r) }
            .modifier(DropTarget(store: store, container: b.name))
            .draggable("container:" + b.name)  // su un altro container = raggruppa; su All = toglie
        case .newContainer:
            RowShell(selected: selected) {
                Image(systemName: "plus").frame(width: 16)
                if case .new = store.editing {
                    InlineField(store: store, initial: "")
                } else {
                    Text("New container"); Spacer()
                }
            }
            .foregroundStyle(.secondary)
            .onTapGesture { store.tap(row, col: c, index: r) }
            .modifier(DropTarget(store: store, container: nil))
        case .group(let key, let count, let secs):
            RowShell(selected: selected) {
                Image(systemName: store.expanded.contains(key) ? "chevron.down" : "chevron.right")
                    .font(.caption).frame(width: 16)
                Text(key == "archive" ? "Archive (\(count))" : "\(count) under 2m").opacity(0.7)
                Spacer()
                Text(fmtDur(secs)).opacity(0.6).monospacedDigit()
            }
            .padding(.leading, key.hasPrefix("app:") ? 18 : 0)
            .onTapGesture { store.tap(row, col: c, index: r) }
        case .app(let name, let secs, let container, let pinned, _):
            RowShell(selected: selected) {
                Image(systemName: store.collapsedApps.contains(name) ? "chevron.right" : "chevron.down")
                    .font(.caption).frame(width: 16)
                Text(name).fontWeight(.medium).lineLimit(1).truncationMode(.middle)
                Spacer(minLength: 6)
                if let container, store.filter == nil, container != "other" {
                    Text(store.display(container)).font(.caption).opacity(0.6).lineLimit(1)
                }
                if pinned {
                    Image(systemName: "pin.fill").font(.caption2).foregroundStyle(.orange)
                        .help("Everything here always goes to \(container ?? "")")
                }
                Text(fmtDur(secs)).opacity(0.6).monospacedDigit()
            }
            .onTapGesture { store.tap(row, col: c, index: r) }
            .draggable(payload(store.movable(row)!)) {
                Text(name).padding(6).background(.regularMaterial, in: RoundedRectangle(cornerRadius: 6))
            }
        case .item(let item, let child, let parent):
            RowShell(selected: selected) {
                Image(systemName: kindIcon[item.kind] ?? "questionmark").opacity(0.6).frame(width: 16)
                Text(label(item, parent: parent))
                    .lineLimit(1).truncationMode(.middle)
                Spacer(minLength: 6)
                if store.filter == nil && item.container != "other" {
                    Text(store.display(item.container)).font(.caption).opacity(0.6).lineLimit(1)
                }
                if !item.override && item.container != "other" {  // pin = ci va da sola, per regola
                    Image(systemName: "pin.fill").font(.caption2).foregroundStyle(.orange)
                        .help("Always goes to \(item.container) (rule)")
                }
                Text(fmtDur(item.secs)).opacity(0.6).monospacedDigit()
            }
            .padding(.leading, child ? 18 : 0)
            .onTapGesture { store.tap(row, col: c, index: r) }
            .draggable(payload(item)) {
                Text(label(item, parent: false))
                    .padding(6).background(.regularMaterial, in: RoundedRectangle(cornerRadius: 6))
            }
        }
    }
}
