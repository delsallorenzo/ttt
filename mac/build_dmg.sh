#!/bin/sh
# Costruisce dist/TheTimeTracker.dmg: app autonoma (codice Python dentro il bundle, dati in ~/.usage).
set -e
cd "$(dirname "$0")/.."
swiftc -O mac/*.swift -o menubar
APP="dist/The Time Tracker.app"
rm -rf dist && mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources" dist/dmg
cp menubar "$APP/Contents/MacOS/TTT"
cp mac/AppIcon.icns mac/Assets.car "$APP/Contents/Resources/"
cp cli.py collect.py match.py overrides.py tracker.py ttt schema.sql com.usage.tracker.plist \
   containers.example.yaml "$APP/Contents/Resources/"
# niente TTTRepo/TTTPython: l'app usa il codice nelle sue Resources e python3 di sistema
sed -e '/TTTRepo/,+1d' -e '/TTTPython/,+1d' mac/Info.plist > "$APP/Contents/Info.plist"
codesign --force --deep -s - "$APP"  # firma ad hoc: niente Developer ID
cp -R "$APP" dist/dmg/
ln -s /Applications dist/dmg/Applications
hdiutil create -volname "The Time Tracker" -srcfolder dist/dmg -ov -format UDZO dist/TheTimeTracker.dmg >/dev/null
rm -rf dist/dmg
echo "dist/TheTimeTracker.dmg"
