# Versionsprotokoll

Alle Versionen mit Neuerungen, Änderungen und Fehlerbehebungen. Die neueste Version steht oben.

**So funktionieren Versionen**
- Die Versionsnummer steht unten links im Programm und unter *Einstellungen → Programm & Updates*.
- Aufbau: `Haupt.Funktion.Korrektur`. Die mittlere Zahl steigt bei neuen Funktionen, die letzte Zahl bei
  reinen Fehlerbehebungen.
- Jede Version gibt es als Windows-EXE unter *GitHub → Releases* dieses Repositorys. Die EXE installiert neue
  Versionen selbst und erstellt vorher ein Backup.
- Ihre Daten bleiben bei jedem Update erhalten. Neue Datenbankfelder ergänzt das Programm beim Start selbst.
- Der Abschnitt einer Version erscheint im Programm als Hinweistext, wenn diese Version zum Update bereitsteht.

| Version | Datum | Schwerpunkt |
|---|---|---|
| 1.5.1 | 09.12.2026 | Anmeldungen und App-Verbindungen im Protokoll |
| 1.5.0 | 09.12.2026 | Passwort-Richtlinie: Passwörter laufen nach X Tagen ab |
| 1.4.4 | 09.12.2026 | Server: richtige Programmseite, erneutes Einrichten aktualisiert zuverlässig |
| 1.4.3 | 09.12.2026 | Server: vergessenes Passwort zurücksetzen |
| 1.4.2 | 02.12.2026 | Mac-App wieder in der Veröffentlichung |
| 1.4.1 | 02.12.2026 | Update-Prüfung auch bei gesperrter GitHub-Schnittstelle |
| 1.4.0 | 02.12.2026 | Mac-App aktualisiert sich automatisch |
| 1.3.1 | 02.12.2026 | Mac: Update-Prüfung und Server-Verbindung funktionieren (Zertifikate) |
| 1.3.0 | 30.11.2026 | Zentraler Server: Apps per Link verbinden, Server-Einrichtungsskript |
| 1.2.0 | 12.11.2026 | Mac-App für Apple-Chips, Installationshilfen |
| 1.1.2 | 04.11.2026 | Installationspaket für SharePoint |
| 1.1.1 | 04.11.2026 | Finanzen: Einnahmen nach Leistungsart, nur berechnete Leistungen |
| 1.1.0 | 04.11.2026 | Oberfläche anpassen: Bausteine, Spalten, eigene Einträge in Auswahllisten |
| 1.0.0 | 04.11.2026 | Erste eigene Version für Omikron Consulting |

---

## 1.5.1 – 09.12.2026
### Neu
- **Erfolgreiche Anmeldungen** stehen jetzt im Protokoll – mit Gerät und Browser (z. B. „Windows · Edge“, „iPhone · Safari“).
- **App-Verbindungen:** Mit dem Server verbundene Windows- und Mac-Apps melden sich beim Start kurz beim Server
  (höchstens einmal pro Stunde ein Protokolleintrag, mit Rechnername).
- *Einstellungen → Anmeldung & Benutzer → Letzte Anmeldungen & App-Verbindungen*: die letzten 20 Einträge auf einen Blick.

## 1.5.0 – 09.12.2026
### Neu
- **Passwort-Richtlinie** (*Einstellungen → Anmeldung & Benutzer*): Passwörter gelten eine einstellbare Zahl von
  Tagen (z. B. 42 = 6 Wochen). Danach muss bei der nächsten Anmeldung ein neues Passwort festgelegt werden – das
  bisherige darf nicht wiederverwendet werden. Mit jeder Änderung beginnt die Frist von vorn. 7 Tage vorher erscheint
  ein Hinweis mit Link „jetzt ändern“.
- Gilt für den Inhaber und alle weiteren Benutzer. Auf dem Server gilt die Regel für alle Geräte (Windows-App,
  Mac-App, Browser), da dort angemeldet wird.
- Vom Inhaber gesetzte Passwörter weiterer Benutzer und mit `buchhaltung-passwort` zurückgesetzte Passwörter müssen
  bei der ersten Anmeldung geändert werden (bei eingeschalteter Richtlinie).

## 1.4.4 – 09.12.2026
### Fehlerbehebung
- **Server:** Unter *Einstellungen → Programm & Updates* stand fälschlich ein Hinweis auf `start.bat` sowie Schalter
  für Programmfenster und EXE-Updates. Jetzt: Hinweis auf die nächtlichen Updates des Servers.
- **Server-Einrichtungsskript:** Beim erneuten Ausführen wurde die neueste Versionsnummer notiert, ohne die Version
  zu installieren – das automatische Update hielt den Server dadurch für aktuell. Jetzt bringt ein erneutes
  Ausführen den Server tatsächlich auf die neueste Version.

## 1.4.3 – 09.12.2026
### Neu
- **Vergessenes Passwort auf dem Server zurücksetzen:** per SSH `buchhaltung-passwort` – zeigt ein neues Passwort
  an, die Daten bleiben unverändert, der Vorgang steht im Änderungsprotokoll.

## 1.4.2 – 02.12.2026
### Technik
- Der Verbindungstest im Build-Ablauf prüft nur noch die sichere Verbindung. Vorher blockierte eine Version ohne
  Mac-App den nächsten Mac-Build (1.4.0 und 1.4.1 erschienen deshalb nur für Windows).

## 1.4.1 – 02.12.2026
### Fehlerbehebung
- Die Update-Prüfung funktioniert auch, wenn GitHub die Schnittstelle vorübergehend sperrt („rate limit exceeded“,
  z. B. wenn sich viele Geräte einen Internetanschluss teilen): Die neueste Version wird dann über die normale
  Download-Seite ermittelt.

## 1.4.0 – 02.12.2026
### Neu
- **Automatische Updates auch auf dem Mac:** Wie unter Windows prüft die Mac-App beim Start und alle 6 Stunden auf
  neue Versionen und installiert sie beim nächsten Start selbst (oder sofort über „Jetzt aktualisieren“). Vorher
  wird eine Sicherung angelegt; die neue Version wird per Prüfsumme und Signatur kontrolliert, die alte bleibt bis
  zum nächsten Start als Rückfall erhalten. Eine erneute Freigabe in den Systemeinstellungen ist nicht nötig.
- Liegt die App in einem Ordner ohne Schreibrecht, zeigt sie wie bisher einen Hinweis mit Download-Link.

### Technik
- Jede Veröffentlichung testet das Selbst-Update der Mac-App auf einem echten Mac (Austausch, Signatur, Neustart).

## 1.3.1 – 02.12.2026
### Fehlerbehebung
- **Mac-App:** Die Update-Prüfung schlug fehl („Update-Server nicht erreichbar … CERTIFICATE_VERIFY_FAILED“), weil
  die eingebaute Python-Laufzeit die Zertifikate von macOS nicht findet. Jetzt bringt das Programm eine eigene
  Zertifikatsliste mit – das betrifft auch die neue **Server-Verbindung**, die auf dem Mac sonst nicht geklappt hätte.
- Verständlichere Meldung, wenn auf dem Mac „Jetzt aktualisieren“ aufgerufen wird.

### Technik
- Jede neue Version wird vor der Veröffentlichung mit einer echten HTTPS-Anfrage aus der fertigen Windows-EXE und
  der fertigen Mac-App geprüft.

## 1.3.0 – 30.11.2026
### Neu
- **Server-Verbindung:** Unter *Einstellungen → Server-Verbindung* den Link des zentralen Servers einfügen –
  ab dann öffnet die App (Windows und Mac) beim Start die Buchhaltung auf dem Server. Alle Geräte sehen denselben
  Stand. Die Daten auf dem Gerät bleiben als Archiv erhalten („Lokales Archiv öffnen“ im Programmsymbol).
- **Umzug auf den Server:** „Sicherung dieses Geräts herunterladen“ und auf dem Server unter Backup hochladen.
- **Server-Einrichtungsskript** für einen eigenen kleinen Linux-Server (`verteilung/server/server-einrichten.sh`):
  Firewall, HTTPS, automatische System- und Programm-Updates mit Sicherung und Rückfall.

### Geändert
- Die tägliche Sicherung entsteht jetzt auch bei Dauerbetrieb (vorher nur beim Programmstart).
- Mit einem Server verbunden, laufen auf dem Gerät keine automatischen Vertragsrechnungen, Mahnläufe oder
  E-Mail-Abrufe mehr – das übernimmt der Server, damit nichts doppelt verschickt wird.

## 1.2.0 – 12.11.2026
### Neu
- **Mac-App** für Macs mit Apple-Chip (M1 und neuer, ab macOS 12): `Omikron-Buchhaltung-macOS.zip` bei jeder
  Veröffentlichung, dazu die Anleitung „Installation Mac.pdf“. Bedienung über das Waben-Symbol in der Menüleiste,
  die Oberfläche öffnet sich in Safari. Daten unter `~/Library/Application Support/Omikron-Buchhaltung/Daten`.
- Die Mac-App erkennt neue Versionen und zeigt einen Hinweis mit Download-Link (kein automatischer Austausch).
- **Installationshilfe Windows** (PDF) mit Hilfe nach Fehlerbild, auch im SharePoint-Paket.

### Technik
- Auf dem Mac nutzt das Programm Port 5055, da macOS Port 5000 für AirPlay belegt.

## 1.1.2 – 04.11.2026
### Neu
- **Installationspaket für SharePoint** (`Omikron-Buchhaltung-SharePoint.zip` bei jeder Veröffentlichung):
  `Installieren.cmd` lädt die neueste Version, installiert ohne Administratorrechte, legt Verknüpfungen auf dem
  Desktop und im Startmenü an. `Deinstallieren.cmd` entfernt das Programm, die Daten bleiben erhalten.
  Dazu eine Anleitung als PDF.

## 1.1.1 – 04.11.2026
### Geändert
- **Finanzen → Einnahmen:** Statt fester Zeilen (Reparaturen, Artikelverkauf, Leihgebühren, KVA-Gebühren) zeigt
  die Aufstellung jetzt die **Leistungsarten, die im Zeitraum tatsächlich berechnet wurden** – z. B. Beratung,
  Schulung, Projekt –, größte zuerst. Maßgeblich ist die Leistungsart der Rechnungsposition, sonst die des Artikels.
  Artikel ohne Leistungsart zählen als Artikelverkauf, Positionen ohne Leistungsart als „Sonstige Leistungen“.
  Ohne Umsatz erscheint der Hinweis „Im Zeitraum wurde nichts berechnet.“

## 1.1.0 – 04.11.2026
### Neu
- **Übersicht und Finanzen anpassen:** Knopf **„Anpassen“** oben rechts. Jeder Baustein lässt sich **ausblenden
  bzw. einblenden**, **verschieben** (ziehen oder Pfeile ↑ ↓) und in der **Breite** ändern (¼, ⅓, ½, ⅔, ganz).
  „Fertig“ beendet das Anpassen, „Standard“ stellt die ursprüngliche Anordnung wieder her. Die Einstellung gilt je
  Benutzer und auf allen Geräten.
- **Zusätzliche Kacheln auf der Übersicht** zum Einblenden: neue Anfragen, überfällige Rechnungen,
  Benachrichtigungen, überfällige Leihgeräte, Lager unter Mindestbestand, Schnellzugriff.
- **Tabellenspalten ein-/ausblenden:** Bei allen Listen mit mehreren Spalten oben rechts **„⚙ Spalten“**.
- **Eigene Einträge in Auswahllisten:** Wo eine Liste nur Vorschläge enthält (Leistungsart, Kostenart,
  Fixkosten-Kategorie, Gerätetyp, Anrede, Versanddienst, Vertragskategorie, Nebenkosten im Arbeitskalender), gibt es
  **„✎ Eigener Eintrag …“**. Neue Leistungsarten, Kostenarten und Fixkosten-Kategorien werden automatisch in die
  Vorgabenliste übernommen und stehen beim nächsten Mal zur Auswahl.
- Auswahllisten, die feste Programmlogik steuern (z. B. Status, Zahlart, Besteuerung, Abrechnungsart), bleiben
  bewusst fest, damit Berechnungen und Buchungen stimmen.

## 1.0.0 – 04.11.2026
### Neu
- **Eigenständige Installation** mit leerem Datenbestand: keine Kunden, Belege oder Vorlagen aus anderen
  Installationen. Alte Datenordner auf dem Rechner werden nicht mehr automatisch übernommen.
- **Zentrale Konfiguration** in `firma.toml`: Programmname, Firmendaten, Farben und Standardwerte (MwSt.,
  Stundensatz, Kilometersatz, Pauschalen, Zahlungsziele) an einer Stelle.
- **Anmeldung mit dem Microsoft-Konto** (Microsoft Entra ID) beim Betrieb auf Azure App Service
  (`RSB_ANMELDUNG=entra`), Rollen Inhaber/Mitarbeiter über E-Mail-Liste oder App-Rolle.
- **Einbetten in SharePoint**: Freigabe nur für die eigene SharePoint-Adresse (`RSB_EINBETTEN_ERLAUBT`),
  Anmeldung im eingebetteten Fenster per Popup, Ausweg „In neuem Tab öffnen“.
- Logo von Omikron Consulting, Programmsymbol mit den drei Waben, EXE heißt `Omikron-Buchhaltung.exe`.

### Technik
- `RSB_SQLITE_JOURNAL=DELETE` für den Betrieb der Datenbank auf Netzlaufwerken (Azure App Service `/home`).
- Neue Tests für Neuinstallation, Microsoft-Anmeldung und Einbetten.
