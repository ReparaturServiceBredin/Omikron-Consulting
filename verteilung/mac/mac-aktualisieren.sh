#!/bin/bash
# Omikron Buchhaltung – Mac-App auf die neueste Version bringen (ohne Vor-Ort-Termin).
# Im Terminal einfügen (Programme → Dienstprogramme → Terminal) und Enter drücken:
#
#   curl -fsSL https://raw.githubusercontent.com/ReparaturServiceBredin/Omikron-Consulting/claude/nice-noether-j6v2s5/verteilung/mac/mac-aktualisieren.sh | bash
#
# Lädt die neueste Version, prüft Prüfsumme und Signatur, beendet die laufende App, tauscht sie aus und startet
# die neue. Die Daten (~/Library/Application Support/Omikron-Buchhaltung) werden nicht angefasst. Ab Version 1.4.2
# aktualisiert sich die App danach selbst.
set -euo pipefail

NAME="Omikron-Buchhaltung"
QUELLE="${QUELLE:-https://github.com/ReparaturServiceBredin/Omikron-Consulting/releases/latest/download/$NAME-macOS.zip}"
ORDNER="${ORDNER:-/Applications}"
ZIEL="$ORDNER/$NAME.app"

gruen() { printf '\033[32m%s\033[0m\n' "$*"; }
rot()   { printf '\033[31m%s\033[0m\n' "$*"; }

[ "$(uname -s)" = Darwin ] || { rot "Dieses Skript ist nur für den Mac."; exit 1; }
[ "$(uname -m)" = arm64 ] || { rot "Diese App läuft nur auf Macs mit Apple-Chip (M1 oder neuer)."; exit 1; }

T=$(mktemp -d)
trap 'rm -rf "$T"' EXIT

echo "1/4  Neueste Version herunterladen …"
curl -fsSL -o "$T/app.zip" "$QUELLE"
curl -fsSL -o "$T/app.zip.sha256" "$QUELLE.sha256"
SOLL=$(awk '{print $1}' "$T/app.zip.sha256")
IST=$(shasum -a 256 "$T/app.zip" | awk '{print $1}')
[ "$SOLL" = "$IST" ] || { rot "Die heruntergeladene Datei ist beschädigt (Prüfsumme). Abgebrochen – nichts geändert."; exit 1; }

echo "2/4  Neue Version prüfen …"
ditto -x -k "$T/app.zip" "$T/neu"
codesign --verify --deep --strict "$T/neu/$NAME.app" \
  || { rot "Die neue Version ist nicht unversehrt (Signatur). Abgebrochen – nichts geändert."; exit 1; }
VERSION=$(defaults read "$T/neu/$NAME.app/Contents/Info" CFBundleShortVersionString 2>/dev/null || echo "?")

echo "3/4  Programm beenden und austauschen …"
pkill -x "$NAME" 2>/dev/null || true
for _ in $(seq 1 15); do pgrep -x "$NAME" >/dev/null || break; sleep 1; done
pkill -9 -x "$NAME" 2>/dev/null || true
mkdir -p "$ORDNER"
if [ -d "$ZIEL" ]; then mv "$ZIEL" "$T/alte-version.app"; fi
if ! mv "$T/neu/$NAME.app" "$ZIEL"; then
  [ -d "$T/alte-version.app" ] && mv "$T/alte-version.app" "$ZIEL"
  rot "Austausch nicht möglich (Rechte im Ordner $ORDNER?). Die bisherige Version bleibt."; exit 1
fi
xattr -dr com.apple.quarantine "$ZIEL" 2>/dev/null || true

echo "4/4  Neue Version starten …"
if [ -z "${KEIN_START:-}" ]; then open "$ZIEL"; fi
echo
gruen "Fertig: $NAME $VERSION ist installiert. Ihre Daten sind unverändert."
gruen "Künftige Updates installiert die App selbst."
