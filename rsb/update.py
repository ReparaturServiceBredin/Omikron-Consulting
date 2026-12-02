"""Automatische Updates der EXE-Version über GitHub-Releases (kostenlos, ohne eigenen Server).

Ablauf:
  1. Beim Start und danach alle paar Stunden wird
     https://api.github.com/repos/<REPO>/releases/latest abgefragt.
  2. Ist dort eine neuere Version, wird die EXE (Name aus firma.toml) heruntergeladen und mit der
     veröffentlichten SHA-256-Prüfsumme verglichen.
  3. Vor dem Austausch wird ein Backup der Daten erstellt.
  4. Die laufende EXE wird umbenannt (Windows erlaubt das, löschen nicht), die neue an ihre
     Stelle gelegt und das Programm neu gestartet. Die alte Datei wird beim nächsten Start gelöscht.

Die Daten (Ordner „Daten“) werden dabei nie angefasst; Datenbank-Änderungen neuer Versionen
werden beim Start automatisch nachgezogen.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

from . import marke
from .netz import ssl_kontext

REPO = marke.update_repo()  # aus firma.toml bzw. RSB_UPDATE_REPO; leer = keine Updates
API_URL = os.environ.get("RSB_UPDATE_API") or (f"https://api.github.com/repos/{REPO}/releases/latest" if REPO else "")
# Ersatzweg ohne GitHub-Schnittstelle (die erlaubt ohne Anmeldung nur ~60 Abfragen je Stunde und Internetanschluss)
WEB_BASIS = os.environ.get("RSB_UPDATE_WEB") or (f"https://github.com/{REPO}/releases" if REPO else "")
EXE_NAME = marke.exe_name()
MAC_PAKET = f"{marke.kurzname()}-macOS.zip"   # Mac-App als ZIP (so veröffentlicht der Build-Ablauf sie)
TIMEOUT = 15


class UpdateFehler(Exception):
    pass


def ist_exe():
    """True, wenn das Programm als gebaute Windows-EXE (PyInstaller) läuft – nur dann tauscht es sich selbst aus."""
    return bool(getattr(sys, "frozen", False)) and sys.platform != "darwin"


def ist_mac_app():
    """True für die gebaute Mac-App: sie prüft auf neue Versionen, installiert sie aber nicht selbst."""
    return bool(getattr(sys, "frozen", False)) and sys.platform == "darwin"


def app_bundle():
    """Mac: Pfad der laufenden App (…/Omikron-Buchhaltung.app) oder None."""
    if not ist_mac_app():
        return None
    for teil in Path(sys.executable).resolve().parents:
        if teil.suffix == ".app":
            return teil
    return None


def kann_aktualisieren():
    """Kann sich das Programm selbst austauschen? Windows-EXE immer; Mac-App, wenn ihr Ordner beschreibbar ist."""
    if ist_exe():
        return True
    bundle = app_bundle()
    return bool(bundle and os.access(bundle.parent, os.W_OK) and os.access(bundle, os.W_OK))


def paket_name():
    return MAC_PAKET if ist_mac_app() else EXE_NAME


def download_seite():
    """Seite mit der neuesten Version (für die Mac-App: dort die neue Version herunterladen)."""
    return f"https://github.com/{REPO}/releases/latest" if REPO else ""


def versions_tupel(text):
    """'v0.4.1' / '0.4.1 (Name)' -> (0, 4, 1)"""
    text = (text or "").strip().lstrip("vV").split(" ")[0]
    teile = []
    for t in text.split("."):
        ziffern = "".join(c for c in t if c.isdigit())
        teile.append(int(ziffern) if ziffern else 0)
    return tuple(teile + [0] * (3 - len(teile)))[:3]


def ist_neuer(kandidat, aktuell):
    return versions_tupel(kandidat) > versions_tupel(aktuell)


def _abrufen(url, timeout=TIMEOUT):
    anfrage = urllib.request.Request(url, headers={"User-Agent": f"{marke.kurzname()}-Updater",
                                                   "Accept": "application/vnd.github+json"})
    try:
        with urllib.request.urlopen(anfrage, timeout=timeout, context=ssl_kontext()) as antwort:
            return antwort.read()
    except OSError as e:
        raise UpdateFehler(f"Update-Server nicht erreichbar: {e}")


def _ueber_webseite():
    """Neueste Version über die Weiterleitung von …/releases/latest auf …/releases/tag/vX.Y.Z ermitteln.
    Die Download-Adressen der Dateien folgen festem Muster: …/releases/download/vX.Y.Z/<Datei>."""
    anfrage = urllib.request.Request(f"{WEB_BASIS}/latest", headers={"User-Agent": f"{marke.kurzname()}-Updater"})
    try:
        with urllib.request.urlopen(anfrage, timeout=TIMEOUT, context=ssl_kontext()) as antwort:
            ziel = antwort.geturl()
    except OSError as e:
        raise UpdateFehler(f"Update-Server nicht erreichbar: {e}")
    tag = ziel.rstrip("/").rsplit("/tag/", 1)[-1] if "/tag/" in ziel else ""
    if not tag:
        raise UpdateFehler("Es ist noch keine Version veröffentlicht.")
    paket = paket_name()
    basis = f"{WEB_BASIS}/download/{tag}"
    try:
        _abrufen(f"{basis}/{paket}.sha256")  # gibt es die Datei für dieses System in der Version?
    except UpdateFehler:
        raise UpdateFehler("In der neuesten Version ist keine EXE-Datei enthalten." if paket == EXE_NAME else
                           "In der neuesten Version ist noch keine Mac-App enthalten – bitte später erneut prüfen.")
    return {"version": tag.lstrip("vV"), "exe_url": f"{basis}/{paket}", "sha_url": f"{basis}/{paket}.sha256",
            "hinweise": "", "datum": ""}


def verbindung_pruefen():
    """Sichere Verbindung zur Download-Seite (ohne Abfragegrenze). Gibt die Adresse der neuesten Version zurück."""
    if not WEB_BASIS:
        raise UpdateFehler("Keine Update-Quelle eingestellt (firma.toml → [programm] update_repo).")
    anfrage = urllib.request.Request(f"{WEB_BASIS}/latest", headers={"User-Agent": f"{marke.kurzname()}-Updater"})
    try:
        with urllib.request.urlopen(anfrage, timeout=TIMEOUT, context=ssl_kontext()) as antwort:
            return antwort.geturl()
    except OSError as e:
        raise UpdateFehler(f"Update-Server nicht erreichbar: {e}")


def neueste_version():
    """Liest die neueste Veröffentlichung. Gibt dict mit version, exe_url, sha_url, hinweise zurück."""
    if not API_URL:
        raise UpdateFehler("Keine Update-Quelle eingestellt (firma.toml → [programm] update_repo).")
    try:
        daten = json.loads(_abrufen(API_URL))
    except UpdateFehler:
        if not WEB_BASIS:
            raise
        return _ueber_webseite()  # z. B. „rate limit exceeded“ – Ersatzweg ohne Abfragegrenze
    except ValueError:
        raise UpdateFehler("Antwort des Update-Servers ist ungültig.")
    assets = {a.get("name"): a.get("browser_download_url") for a in daten.get("assets", [])}
    paket = paket_name()
    if paket not in assets:
        raise UpdateFehler("In der neuesten Version ist keine EXE-Datei enthalten." if paket == EXE_NAME else
                           "In der neuesten Version ist noch keine Mac-App enthalten – bitte später erneut prüfen.")
    return {
        "version": (daten.get("tag_name") or "").lstrip("vV"),
        "exe_url": assets[paket],
        "sha_url": assets.get(paket + ".sha256"),
        "hinweise": (daten.get("body") or "").strip(),
        "datum": daten.get("published_at") or "",
    }


def herunterladen(info, ziel: Path):
    """Lädt die neue EXE nach ziel und prüft die SHA-256-Prüfsumme."""
    if not info.get("sha_url"):
        raise UpdateFehler("Zur neuen Version fehlt die Prüfsumme – Update wird aus Sicherheitsgründen nicht installiert.")
    erwartet = _abrufen(info["sha_url"]).decode("ascii", "replace").split()[0].strip().lower()
    temp = ziel.with_suffix(ziel.suffix + ".download")
    anfrage = urllib.request.Request(info["exe_url"], headers={"User-Agent": f"{marke.kurzname()}-Updater"})
    h = hashlib.sha256()
    try:
        with urllib.request.urlopen(anfrage, timeout=120, context=ssl_kontext()) as antwort, open(temp, "wb") as datei:
            while True:
                block = antwort.read(1024 * 256)
                if not block:
                    break
                h.update(block)
                datei.write(block)
    except OSError as e:
        temp.unlink(missing_ok=True)
        raise UpdateFehler(f"Download fehlgeschlagen: {e}")
    if h.hexdigest() != erwartet:
        temp.unlink(missing_ok=True)
        raise UpdateFehler("Die heruntergeladene Datei ist beschädigt (Prüfsumme stimmt nicht). Update abgebrochen.")
    temp.replace(ziel)
    return ziel


def exe_pfad():
    return Path(sys.executable).resolve()


def _mac_arbeitsordner(bundle):
    """Versteckter Ordner neben der App (gleiches Laufwerk – Umbenennen statt Kopieren)."""
    return bundle.parent / f".{bundle.stem}-update"


def alte_versionen_aufraeumen():
    """Löscht die beim letzten Update zurückgelegte alte Version (gelingt, sobald sie nicht mehr läuft)."""
    if ist_mac_app():
        bundle = app_bundle()
        if bundle:
            shutil.rmtree(_mac_arbeitsordner(bundle), ignore_errors=True)
        return
    if not ist_exe():
        return
    exe = exe_pfad()
    for alt in exe.parent.glob(exe.stem + ".alt*"):
        for _ in range(10):
            try:
                alt.unlink()
                break
            except OSError:
                time.sleep(0.5)
    for rest in exe.parent.glob(exe.stem + ".neu*"):
        try:
            rest.unlink()
        except OSError:
            pass


def _entpacken(zip_datei, ziel):
    """Mac-ZIP mit dem Werkzeug von macOS entpacken (erhält Signatur, Verknüpfungen und Rechte)."""
    try:
        subprocess.run(["/usr/bin/ditto", "-x", "-k", str(zip_datei), str(ziel)], check=True, capture_output=True,
                       timeout=300)
    except (OSError, subprocess.SubprocessError) as e:
        raise UpdateFehler(f"Neue Version konnte nicht entpackt werden ({e}).")


def _signatur_pruefen(app):
    """Die neue App muss vollständig und unverändert sein (Signatur aus dem Build-Ablauf)."""
    try:
        subprocess.run(["/usr/bin/codesign", "--verify", "--deep", "--strict", str(app)], check=True,
                       capture_output=True, timeout=300)
    except (OSError, subprocess.SubprocessError) as e:
        raise UpdateFehler(f"Die neue Version ist nicht unversehrt (Signaturprüfung: {e}). Update abgebrochen.")
    subprocess.run(["/usr/bin/xattr", "-dr", "com.apple.quarantine", str(app)], capture_output=True, timeout=120)


def _installieren_mac(info, vor_austausch=None):
    """Mac: neue App herunterladen, prüfen und die laufende App austauschen (alte Version bleibt bis zum
    nächsten Start im versteckten Update-Ordner liegen – bei Fehlern wird zurückgetauscht)."""
    bundle = app_bundle()
    if not kann_aktualisieren():
        raise UpdateFehler("Die App liegt in einem Ordner ohne Schreibrecht – bitte die neue Version von Hand "
                           "installieren (in den Ordner „Programme“ ziehen).")
    arbeit = _mac_arbeitsordner(bundle)
    shutil.rmtree(arbeit, ignore_errors=True)
    (arbeit / "entpackt").mkdir(parents=True)
    zip_datei = herunterladen(info, arbeit / "paket.zip")
    _entpacken(zip_datei, arbeit / "entpackt")
    neue = next((p for p in (arbeit / "entpackt").iterdir() if p.suffix == ".app"), None)
    if not neue:
        raise UpdateFehler("Im Download ist keine Mac-App enthalten. Update abgebrochen.")
    _signatur_pruefen(neue)
    if vor_austausch:
        vor_austausch()
    alt = arbeit / "alte-version.app"
    bundle.rename(alt)  # die laufende App darf verschoben werden – ihre geöffneten Dateien bleiben gültig
    try:
        neue.rename(bundle)
    except OSError:
        alt.rename(bundle)  # zurückrollen
        raise UpdateFehler("Die neue Version konnte nicht an ihren Platz gelegt werden. Es bleibt bei der alten.")
    (arbeit / "paket.zip").unlink(missing_ok=True)
    return bundle


def installieren(info, vor_austausch=None):
    """Lädt die neue Version herunter und tauscht die EXE (bzw. Mac-App) aus. Startet NICHT neu."""
    if ist_mac_app():
        return _installieren_mac(info, vor_austausch)
    if not ist_exe():
        raise UpdateFehler("Automatische Updates funktionieren nur in der EXE-Version des Programms.")
    exe = exe_pfad()
    neu = exe.with_name(exe.stem + ".neu" + exe.suffix)
    herunterladen(info, neu)
    try:
        os.chmod(neu, exe.stat().st_mode)  # ausführbar wie die bisherige Datei (wichtig außerhalb von Windows)
    except OSError:
        pass
    if vor_austausch:
        vor_austausch()
    alt = exe.with_name(exe.stem + ".alt" + exe.suffix)
    if alt.exists():
        try:
            alt.unlink()
        except OSError:
            alt = exe.with_name(f"{exe.stem}.alt{int(time.time())}{exe.suffix}")
    exe.rename(alt)  # die laufende Datei darf unter Windows umbenannt werden
    try:
        neu.rename(exe)
    except OSError:
        alt.rename(exe)  # zurückrollen
        raise UpdateFehler("Die neue Version konnte nicht an ihren Platz gelegt werden. Es bleibt bei der alten.")
    return exe


def neu_starten(verzoegerung=1.0):
    """Startet die (neue) EXE und beendet dieses Programm."""
    def _los():
        time.sleep(verzoegerung)
        umgebung = dict(os.environ, RSB_KEIN_BROWSER="1", RSB_WARTE_AUF_PORT="1")
        umgebung.pop("_MEIPASS2", None)
        umgebung.pop("_PYI_APPLICATION_HOME_DIR", None)
        umgebung["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
        try:
            subprocess.Popen([str(exe_pfad())], env=umgebung, cwd=str(exe_pfad().parent), close_fds=True)
        except OSError as e:
            print(f"Neustart fehlgeschlagen ({e}). Bitte {EXE_NAME} von Hand neu starten.")
        from .fenster import symbol_entfernen
        symbol_entfernen()  # altes Symbol neben der Uhr ausblenden
        os._exit(0)

    threading.Thread(target=_los, daemon=True).start()
