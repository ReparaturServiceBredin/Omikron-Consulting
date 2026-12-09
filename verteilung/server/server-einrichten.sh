#!/usr/bin/env bash
# =====================================================================================================
#  Omikron Buchhaltung – zentraler Server auf einem eigenen Linux-Server (VPS, Ubuntu 24.04)
# =====================================================================================================
#  Als root auf dem frisch gebuchten Server ausführen (per SSH anmelden: ssh root@<IP-Adresse>):
#
#    curl -fsSL https://raw.githubusercontent.com/ReparaturServiceBredin/Omikron-Consulting/claude/nice-noether-j6v2s5/verteilung/server/server-einrichten.sh -o server-einrichten.sh
#    bash server-einrichten.sh
#
#  Richtet ein: System-Updates (automatisch), Firewall (nur SSH, HTTP, HTTPS), Docker, das Programm im
#  Server-Modus, HTTPS mit automatischem Zertifikat (Caddy), tägliche Programm-Updates aus GitHub mit Sicherung
#  vorher und Rückfall bei Fehlern. Am Ende stehen Link und Erstpasswort auf dem Bildschirm.
#  Erneut ausführen ist gefahrlos (Daten bleiben erhalten; ein neues Passwort wird nicht gesetzt).
# =====================================================================================================
# shellcheck disable=SC1111  # deutsche Anführungszeichen in Texten sind gewollt
set -euo pipefail

REPO="ReparaturServiceBredin/Omikron-Consulting"
ZIEL=/opt/buchhaltung
SICHERUNGEN=/opt/buchhaltung-sicherungen
export DEBIAN_FRONTEND=noninteractive

gruen() { printf '\033[32m%s\033[0m\n' "$*"; }
gelb()  { printf '\033[33m%s\033[0m\n' "$*"; }
rot()   { printf '\033[31m%s\033[0m\n' "$*"; }
titel() { printf '\n\033[1;36m== %s ==\033[0m\n' "$*"; }
frage() { local text="$1" standard="${2:-}" antwort; read -r -p "$text${standard:+ [$standard]}: " antwort; echo "${antwort:-$standard}"; }

[ "$(id -u)" = 0 ] || { rot "Bitte als root ausführen (z. B. „sudo bash server-einrichten.sh“)."; exit 1; }
. /etc/os-release
[ "${ID:-}" = ubuntu ] || gelb "Hinweis: gebaut für Ubuntu 24.04, gefunden: ${PRETTY_NAME:-unbekannt}. Es wird trotzdem versucht."

# ------------------------------------------------------------------------------------------ Angaben
titel "Angaben"
IP=$(curl -4 -fsS --max-time 10 https://api.ipify.org 2>/dev/null || hostname -I | awk '{print $1}')
echo "Öffentliche IP-Adresse dieses Servers: $IP"
echo "Adresse für die Buchhaltung: eigene Subdomain (z. B. buchhaltung.omikronconsulting.de – dafür muss vorher"
echo "ein DNS-Eintrag Typ A auf $IP zeigen) oder leer lassen für eine kostenlose Adresse aus der IP."
ADRESSE=$(frage "Adresse" "${ADRESSE:-}")
if [ -z "$ADRESSE" ]; then
  ADRESSE="$(echo "$IP" | tr . -).sslip.io"
  echo "Verwende: $ADRESSE"
else
  ADRESSE="${ADRESSE#https://}"; ADRESSE="${ADRESSE#http://}"; ADRESSE="${ADRESSE%%/*}"
  AUFGELOEST=$(getent ahostsv4 "$ADRESSE" | awk 'NR==1{print $1}' || true)
  if [ "$AUFGELOEST" != "$IP" ]; then
    gelb "WARNUNG: $ADRESSE zeigt auf „${AUFGELOEST:-nichts}“, nicht auf $IP. Ohne richtigen DNS-Eintrag gibt es kein HTTPS-Zertifikat."
    [ "$(frage 'Trotzdem fortfahren? (j/n)' n)" = j ] || exit 1
  fi
fi
EMAIL=$(frage "E-Mail-Adresse für Hinweise zum HTTPS-Zertifikat (optional)" "${EMAIL:-}")

# ------------------------------------------------------------------------------------------ System
titel "1/5 System aktualisieren und absichern"
apt-get update -q
apt-get -yq -o Dpkg::Options::=--force-confold upgrade
PAKETE="caddy git ufw unattended-upgrades curl python3"
# Docker nur installieren, wenn es fehlt (eine vorhandene Docker-Installation nicht ersetzen)
command -v docker >/dev/null 2>&1 || PAKETE="docker.io $PAKETE"
docker compose version >/dev/null 2>&1 || PAKETE="docker-compose-v2 $PAKETE"
# shellcheck disable=SC2086  # Paketliste bewusst als einzelne Wörter
apt-get -yq install $PAKETE
dpkg-reconfigure -f noninteractive unattended-upgrades   # Sicherheitsupdates automatisch
systemctl enable --now docker
ufw allow OpenSSH >/dev/null
ufw allow 80/tcp >/dev/null
ufw allow 443/tcp >/dev/null
ufw allow 443/udp >/dev/null
ufw --force enable >/dev/null
gruen "System aktuell, automatische Sicherheitsupdates an, Firewall: nur SSH, HTTP, HTTPS."

# ------------------------------------------------------------------------------------------ Programm
titel "2/5 Programm holen"
# Neueste Version: über die Webseite (Weiterleitung auf …/releases/tag/vX.Y.Z) – ohne API-Abfragegrenze
VERSION=$(curl -fsSI --max-time 20 "https://github.com/$REPO/releases/latest" \
  | sed -n 's|^[Ll]ocation: .*/releases/tag/\([^[:space:]]*\).*|\1|p' | tr -d '\r')
[ -n "$VERSION" ] || { rot "Neueste Version nicht ermittelbar (GitHub nicht erreichbar?) – bitte später erneut starten."; exit 1; }
if [ -d "$ZIEL/.git" ]; then
  # Versionsnummer nur aus dem tatsächlich ausgecheckten Stand – sonst hielte buchhaltung-update den Server
  # fälschlich für aktuell. Aktualisiert wird unten über buchhaltung-update.
  git -C "$ZIEL" describe --tags --exact-match > "$ZIEL/.installierte_version" 2>/dev/null \
    || echo "unbekannt" > "$ZIEL/.installierte_version"
  echo "Programm ist schon vorhanden ($(cat "$ZIEL/.installierte_version")) – Daten bleiben unverändert."
  WIEDERHOLUNG=1
else
  git clone -q --depth 1 --branch "$VERSION" "https://github.com/$REPO.git" "$ZIEL"
  echo "$VERSION" > "$ZIEL/.installierte_version"
fi
mkdir -p "$ZIEL/daten" "$SICHERUNGEN"
chown 1000:1000 "$ZIEL/daten"            # im Container läuft das Programm als Benutzer 1000
chmod 700 "$SICHERUNGEN"
gruen "Version $VERSION in $ZIEL"

# ------------------------------------------------------------------------------------------ Start
titel "3/5 Programm starten"
ERSTES_PASSWORT=""
if [ ! -f "$ZIEL/daten/buchhaltung.db" ]; then
  ERSTES_PASSWORT=$(python3 -c 'import secrets,string; a=string.ascii_letters+string.digits; print("".join(secrets.choice(a) for _ in range(16)))')
fi
cat > "$ZIEL/.env" <<EOF
RSB_MODUS=server
RSB_DATEN=/daten
RSB_HOST=0.0.0.0
RSB_PORT=5000
RSB_HINTER_PROXY=1
RSB_SICHERE_COOKIES=1
RSB_ERSTES_PASSWORT=$ERSTES_PASSWORT
EOF
chmod 600 "$ZIEL/.env"
cd "$ZIEL"
docker compose up -d --build --force-recreate --quiet-pull 2>&1 | tail -3
printf 'Warte auf den Start '
for _ in $(seq 1 60); do curl -fsS --max-time 3 http://127.0.0.1:5000/version >/dev/null 2>&1 && break; printf '.'; sleep 3; done
echo
curl -fsS --max-time 5 http://127.0.0.1:5000/version >/dev/null || { rot "Programm startet nicht. Protokoll: docker compose -f $ZIEL/docker-compose.yml logs"; exit 1; }
# Erstpasswort ist gesetzt – aus der Datei entfernen
sed -i 's/^RSB_ERSTES_PASSWORT=.*/RSB_ERSTES_PASSWORT=/' "$ZIEL/.env"
docker compose up -d >/dev/null 2>&1
gruen "Programm läuft."

# ------------------------------------------------------------------------------------------ HTTPS
titel "4/5 HTTPS einrichten"
{
  if [ -n "$EMAIL" ]; then printf '{\n\temail %s\n}\n\n' "$EMAIL"; fi
  printf '%s {\n\tencode gzip\n\treverse_proxy 127.0.0.1:5000\n' "$ADRESSE"
  # Zugriffsprotokoll (für buchhaltung-zugriffe): höchstens 14 Tage bzw. 5 × 10 MB, danach automatisch gelöscht
  printf '\tlog {\n\t\toutput file /var/log/caddy/zugriffe.log {\n\t\t\troll_size 10MiB\n\t\t\troll_keep 5\n'
  printf '\t\t\troll_keep_for 336h\n\t\t}\n\t}\n}\n'
} > /etc/caddy/Caddyfile
mkdir -p /var/log/caddy && chown caddy:caddy /var/log/caddy 2>/dev/null || true
cat > /usr/local/bin/buchhaltung-zugriffe <<'SKRIPT'
#!/usr/bin/env bash
# Zeigt die letzten Zugriffe auf die Buchhaltung (Zeit, IP-Adresse, Gerät, Seite, Status).
# Aufruf: buchhaltung-zugriffe [Anzahl, Standard 40]   ·   live mitlesen: buchhaltung-zugriffe live
LOG=/var/log/caddy/zugriffe.log
[ -f "$LOG" ] || { echo "Noch keine Zugriffe protokolliert."; exit 0; }
FILTER='
import json, sys, datetime
for zeile in sys.stdin:
    try:
        z = json.loads(zeile); a = z.get("request", {})
    except ValueError:
        continue
    uri = a.get("uri", "")
    # Nebenaufrufe ausblenden: Dateien (Logo, Symbole), Hintergrundabfragen und „nicht geändert“ (304)
    if z.get("status") == 304 or uri.startswith(("/static/", "/einstellungen/logo.png", "/einstellungen/suche.json",
                                                 "/favicon")):
        continue
    ua = (a.get("headers", {}).get("User-Agent") or [""])[0]
    if ua.startswith("Buchhaltung-App"):
        geraet = "App " + ua[ua.find("(") + 1:ua.rfind(")")]
    else:
        system = next((n for k, n in (("iPhone", "iPhone"), ("iPad", "iPad"), ("Android", "Android"), ("Windows", "Windows"),
                                     ("Macintosh", "Mac"), ("curl", "curl"), ("Linux", "Linux")) if k in ua), "?")
        geraet = system
    zeit = datetime.datetime.fromtimestamp(z.get("ts", 0)).strftime("%d.%m. %H:%M:%S")
    ip, status, methode = a.get("remote_ip", "?"), z.get("status", ""), a.get("method", "")
    print(f"{zeit}  {ip:<15}  {geraet[:28]:<28}  {status}  {methode} {uri[:60]}", flush=True)
'
if [ "${1:-}" = "live" ]; then
  echo "Live-Zugriffe (Beenden mit Strg + C):"; tail -n 0 -F "$LOG" | python3 -c "$FILTER"
else
  tail -n "${1:-40}" "$LOG" | python3 -c "$FILTER"
fi
SKRIPT
chmod 755 /usr/local/bin/buchhaltung-zugriffe
systemctl enable caddy >/dev/null 2>&1
systemctl reload caddy 2>/dev/null || systemctl restart caddy
printf 'Warte auf das Zertifikat '
OK=""
for _ in $(seq 1 40); do
  if curl -fsS --max-time 5 "https://$ADRESSE/version" >/dev/null 2>&1; then OK=1; break; fi
  printf '.'; sleep 3
done
echo
if [ -n "$OK" ]; then gruen "HTTPS aktiv: https://$ADRESSE"; else
  gelb "HTTPS antwortet noch nicht. Häufig nur eine Frage von Minuten (DNS). Prüfen: journalctl -u caddy -n 30"
fi

# ------------------------------------------------------------------------------------------ Updates
titel "5/5 Automatische Programm-Updates"
cat > /usr/local/bin/buchhaltung-update <<'SKRIPT'
#!/usr/bin/env bash
# Holt die neueste veröffentlichte Version aus GitHub. Vorher Sicherung, bei Fehlern zurück zur alten Version.
set -euo pipefail
REPO="ReparaturServiceBredin/Omikron-Consulting"
ZIEL=/opt/buchhaltung
SICHERUNGEN=/opt/buchhaltung-sicherungen
cd "$ZIEL"
ALT=$(cat .installierte_version 2>/dev/null || echo "")
NEU=$(curl -fsSI --max-time 20 "https://github.com/$REPO/releases/latest" \
  | sed -n 's|^[Ll]ocation: .*/releases/tag/\([^[:space:]]*\).*|\1|p' | tr -d '\r')
if [ -z "$NEU" ]; then echo "Neueste Version nicht ermittelbar (GitHub nicht erreichbar?) – später erneut."; exit 1; fi
if [ "$NEU" = "$ALT" ]; then echo "Aktuell ($ALT)."; exit 0; fi
echo "Update $ALT → $NEU"
STAND=$(date +%Y-%m-%d_%H%M%S)
docker compose stop
tar -czf "$SICHERUNGEN/vor_update_${ALT}_${STAND}.tar.gz" --exclude=./daten/backups -C "$ZIEL" ./daten
ls -1t "$SICHERUNGEN"/vor_update_*.tar.gz | tail -n +11 | xargs -r rm -f     # die letzten 10 behalten
git fetch -q --depth 1 origin "refs/tags/$NEU:refs/tags/$NEU"
git checkout -q -f "$NEU"
docker compose up -d --build --force-recreate --quiet-pull
ANTWORT=""
for _ in $(seq 1 60); do
  sleep 3
  ANTWORT=$(curl -sS --max-time 5 http://127.0.0.1:5000/version 2>&1 || true)
  case "$ANTWORT" in
    *"\"${NEU#v}\""*)
      echo "$NEU" > .installierte_version; docker image prune -f >/dev/null; echo "Update auf $NEU fertig."; exit 0 ;;
  esac
done
echo "FEHLER: $NEU startet nicht – zurück zu $ALT."
echo "Letzte Antwort: ${ANTWORT:0:300}"
docker compose ps || true
docker compose logs --tail 40 || true
git checkout -q -f "$ALT"
docker compose up -d --build --force-recreate --quiet-pull
exit 1
SKRIPT
chmod 755 /usr/local/bin/buchhaltung-update
cat > /etc/systemd/system/buchhaltung-update.service <<'EOF'
[Unit]
Description=Omikron Buchhaltung: Programm-Update aus GitHub
After=network-online.target docker.service
Wants=network-online.target

[Service]
Type=oneshot
ExecStart=/usr/local/bin/buchhaltung-update
EOF
cat > /etc/systemd/system/buchhaltung-update.timer <<'EOF'
[Unit]
Description=Omikron Buchhaltung: täglich nach Updates sehen

[Timer]
OnCalendar=*-*-* 03:30:00
RandomizedDelaySec=45min
Persistent=true

[Install]
WantedBy=timers.target
EOF
cat > /usr/local/bin/buchhaltung-passwort <<'SKRIPT'
#!/usr/bin/env bash
# Vergessenes Passwort zurücksetzen: erzeugt ein neues und zeigt es an (Daten bleiben unverändert).
exec docker compose -f /opt/buchhaltung/docker-compose.yml exec -T rsb python -m rsb.passwort
SKRIPT
chmod 755 /usr/local/bin/buchhaltung-passwort
systemctl daemon-reload
systemctl enable --now buchhaltung-update.timer >/dev/null 2>&1
gruen "Täglich gegen 3:30 Uhr: neue Version holen (vorher Sicherung in $SICHERUNGEN)."
if [ -n "${WIEDERHOLUNG:-}" ]; then
  echo "Programm auf die neueste Version bringen …"
  /usr/local/bin/buchhaltung-update || gelb "Update fehlgeschlagen – die bisherige Version läuft weiter."
fi

# ------------------------------------------------------------------------------------------ Ergebnis
titel "Fertig"
cat <<EOF

  Link zur Buchhaltung:   https://$ADRESSE
EOF
if [ -n "$ERSTES_PASSWORT" ]; then
cat <<EOF
  Erstpasswort:           $ERSTES_PASSWORT
                          (Anmeldung: Benutzername leer lassen. Bitte notieren und nach dem ersten Anmelden
                           unter Einstellungen → Anmeldung & Benutzer ändern.)
EOF
else
  echo "  Passwort:               unverändert (Programm war schon eingerichtet)."
fi
cat <<EOF

  Für den Kunden:  App öffnen → Einstellungen → Server-Verbindung → Link einfügen → „Verbinden“.
                   Bisherige Daten: dort „Sicherung dieses Geräts herunterladen“ und auf dem Server unter
                   Einstellungen → Backup → „Sicherung hochladen“ → „Wiederherstellen“.

  Nützlich:        Passwort vergessen:  buchhaltung-passwort   (zeigt ein neues Passwort an)
                   Update sofort:   buchhaltung-update
                   Protokoll:       docker compose -f $ZIEL/docker-compose.yml logs --tail 50
                   Zugriffe:        buchhaltung-zugriffe   (live: buchhaltung-zugriffe live)
                   Neustart:        docker compose -f $ZIEL/docker-compose.yml restart
                   Daten:           $ZIEL/daten   (tägliche Sicherungen in $ZIEL/daten/backups)
EOF
