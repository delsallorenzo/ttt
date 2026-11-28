# The Time Tracker (TTT)

A local, private time tracker for macOS. A tiny background daemon samples the frontmost
app every 5 seconds; a native window (and a terminal UI, `ttt`) shows where your time went
and lets you sort it into containers — clients, projects — with a drag, a number key, or
the built-in AI chat.

![Columns: containers, sites, apps and folders for the week](assets/columns.png)

![Stats: totals, share per container, weekdays, top items and a 12-month heatmap](assets/stats.png)

<sub>Screenshots use made-up data (`python3 demo.py DIR`).</sub>

- **Local only.** Raw samples go to SQLite in `~/.usage/usage.db`. Nothing leaves your
  machine unless you use the AI chat (see Privacy).
- **Idle aware.** No mouse/keyboard for 2 minutes (or a locked screen) stops the clock,
  unless the mic or a camera is in use (calls, video): then it keeps counting.
  Change the threshold with `USAGE_IDLE_SECS` in the tracker's LaunchAgent.
- **Retroactive rules.** Samples are stored raw; containers are computed when you read.
  Add a rule today and last month is re-sorted too. No migrations of your data, ever.
- **Python stdlib only.** No dependencies.

## Download

Get **TheTimeTracker.dmg** from [Releases](https://github.com/delsallorenzo/ttt/releases), drag
The Time Tracker to Applications and open it. On first launch it starts the background tracker
and adds itself to your login items; your data stays in `~/.usage`.

- Needs Python 3 (macOS asks to install the Command Line Tools the first time, or run
  `xcode-select --install`).
- The app is not notarized (no Apple Developer ID): the first time, right-click it → **Open**,
  or allow it in System Settings → Privacy & Security.
- The terminal UI is inside the app:
  `ln -s "/Applications/The Time Tracker.app/Contents/Resources/ttt" ~/.local/bin/ttt`.

Build the DMG yourself with `mac/build_dmg.sh` (→ `dist/TheTimeTracker.dmg`).

## Requirements

- macOS (uses `lsappinfo`, `ioreg`, AppleScript)
- Python 3.9+ (stdlib only)
- Browsers with URL support: Dia, Chrome, Chromium, Arc, Brave, Safari.
  Dia also records the active **profile**.

## Install from source

```sh
git clone https://github.com/delsallorenzo/ttt.git ~/ttt
ln -s ~/ttt/ttt ~/.local/bin/ttt     # or anywhere on your PATH
ttt tracker on                       # starts the background sampler (LaunchAgent)
ttt doctor                           # checks tracker, permissions, errors
```

On first run macOS asks for **Automation** permission (System Events, Finder,
your browser). Grant it, or URLs, folders and window titles stay empty.

Optional:

```sh
ttt menubar on    # installs /Applications/The Time Tracker.app and starts it with the session
ttt settings      # AI provider (Anthropic, OpenAI, OpenRouter), model, API key
```

To rebuild the app after changing `mac/*.swift`: `swiftc -O mac/*.swift -o menubar && ttt menubar on`.

## The terminal UI

Run `ttt` with no arguments.

| key | does |
|---|---|
| `↑ ↓ ← →` | move the selection; on the date row `← →` move in time |
| `enter` on a site / app / folder | move it to a container (existing, new or `other`): `g` only this day/week/month, `s` always (rule), `N` cancel |
| `enter` on a container | rename it |
| type + `enter` | talk to the AI chat, e.g. *"what's in other?"*, *"move 1 and 3 to client-a"*, *"undo"* |
| `/command` + `enter` | run a command inside the app, e.g. `/unmapped`, `/doctor` |
| `tab` | daily → weekly → monthly |
| `esc` | close menu / clear input / back to today |
| `ctrl-c` or `/quit` | quit |

Every change is confirmed first and backed up; `ttt undo` steps back one change at a time.

## The window

The Time Tracker lives in the menu bar: click the total to open the window (it shows up in
the Dock while the window is open), or open it from Applications. Right-click the total to
choose what the menu bar shows (total and/or any container), open the terminal UI, or quit.

**Columns**: Containers | Sites | Apps | Folders, each with its total. Click a container
(or select it with the arrows) to see only its items; "All" clears the filter.

- Apps with several documents (After Effects projects, Figma files, Photoshop images…) and
  figma.com in the browser open into groups, one row per file; collapse them with a click or
  all at once with the button in the toolbar. Items under 2 minutes sit in a collapsed group.
- A 📌 next to the container means the item goes there by a rule (always); without the pin it
  was moved only for the period you're looking at.
- Drag a container onto another to group them (one level); drag it onto "All" to ungroup.

Drag an item onto a container to move it **only for the day/week/month you're looking at**;
hold **⇧** while dropping to make it a rule (always, history included).

| key | does |
|---|---|
| `↑ ↓ ← →` | select (selecting a container filters the columns) |
| `⌫` / `⇧⌫` | ignore the item (only this period / always) |
| `enter` | open a group, filter by a container |
| `⌘Z` | undo the window's last change |

Right-click a container to **rename** it, **archive** it (its rules stop from that day: past time
stays, new time goes to `general` until you reassign it; unarchive turns them back on), or
**export** a CSV (`date,container,kind,item,minutes`) for the period on screen or all time.
"+ New container" turns into a text field right in the column (drop items on it to move them in).
`general` is where unassigned time goes (internally `other`); rename it like any container.

Time in `ignored` is never counted.

**Stats**: total, average per active day (≥ 30 min), bars per hour/day, share per
container, average per weekday, top items and a GitHub-style heatmap of the last 12
months (click a day to open it). After updating, run `ttt menubar off && ttt menubar on` once.

## Containers and rules

Containers live in `containers.yaml` next to the code (git-ignored, see
`containers.example.yaml`). Each rule is one line:

| type | matches | example |
|---|---|---|
| `domain` | browser host contains | `client-a.com` |
| `path` | Finder folder path contains (subfolders included) | `/Work/client-a/` |
| `app` | app name contains | `Figma` |
| `title_contains` | window title contains | `client-a` |
| `profile` | Dia profile, exact name; wins over every other rule | `Client A` |
| `file` | one document of one app or site (written by "always" moves of files) | `figma.com :: Brand` |
| `group` | puts this container in another one's group (not a match rule) | `client-a` |

Matching is case-insensitive. When several rules match, a profile rule wins, then a
`file` rule, then the longest value. Unmatched time goes to `other`; "always other"
writes the item into an `other:` section so broader rules can't pull it back.

Only Finder reports a folder path. For other apps, a `title_contains` rule on the
project name usually catches the documents you have open.

## Commands

```
ttt                     the app
ttt daily|weekly|monthly [--container NAME]
ttt unmapped [--days N] where 'other' time goes
ttt containers [new NAME | rename OLD NEW | archive|unarchive NAME | group CHILD PARENT | ungroup CHILD | add NAME --domain D --path P --app A --title T --profile P | rm NAME | undo]
ttt move site|app|path VALUE CONTAINER --from YYYY-MM-DD --to YYYY-MM-DD   only those days
ttt move site|app|path VALUE CONTAINER --always                            as a rule
ttt move doc|page NAME CONTAINER --always --in APP_OR_SITE                 one file, as a rule
ttt undo                undo the last move (rules and per-period moves)
ttt export CONTAINER [--from D --to D]   CSV: date,container,kind,item,minutes
ttt daily|weekly|monthly --json [--offset N]   data for the macOS window
ttt daily|weekly|monthly --stats --json [--offset N]   stats for the window
ttt heatmap --json      time per day, last 365 days
ttt settings [set KEY VALUE]
ttt tail | doctor | prune [--days N]
ttt tracker on|off | menubar on|off
ttt help
```

## Privacy

- The tracker stores, every 5 s: app name, bundle id, browser host (not the full URL),
  Finder folder, window title, Dia profile, idle flag.
- The AI chat is opt-in (`ttt settings`). It sends the model aggregated totals per
  site / app / folder and your container rules — never window titles or raw samples.
- The API key is stored in `~/.usage/ttt.conf` (mode 600) or read from `TTT_API_KEY`.

## Development

```sh
python3 -m venv .venv && .venv/bin/pip install pytest
.venv/bin/python -m pytest tests/
```

`import_chronoid.py` is a one-off importer for a Chronoid backup, kept for reference.
`demo.py DIR` builds a year of fake data for screenshots and manual tests
(`HOME=DIR/home ./menubar --snapshot out.png -layout columns -period weekly`).

## License

MIT
