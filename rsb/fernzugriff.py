"""Verbindung der Windows-EXE bzw. Mac-App mit einem zentralen Server.

Ist ein Server eingetragen (Einstellungen → Server-Verbindung), öffnet die App beim Start nicht mehr die lokalen
Daten, sondern das Programm auf dem Server – alle Geräte arbeiten dann mit denselben Daten. Die lokalen Daten
bleiben als Archiv erhalten; Hintergrundaufgaben (automatische Vertragsrechnungen, Mahnläufe, E-Mail-Abruf) laufen
dann nur noch auf dem Server, damit nichts doppelt verschickt wird.

Die Adresse steht in `server.json` im Datenordner (nicht in der Datenbank), damit sie schon vor dem Start des
lokalen Programms bekannt ist.
"""
import json
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

from .netz import ssl_kontext

DATEI = "server.json"
TIMEOUT = 10


class VerbindungsFehler(Exception):
    pass


def _pfad(daten_dir):
    return Path(daten_dir) / DATEI


def normalisieren(text):
    """„buchhaltung.firma.de“ → „https://buchhaltung.firma.de“; nur HTTPS (http nur für localhost zum Testen)."""
    t = (text or "").strip()
    if not t:
        raise VerbindungsFehler("Bitte die Adresse des Servers eintragen.")
    if "://" not in t:
        t = "https://" + t
    teile = urlsplit(t)
    lokal = teile.hostname in ("localhost", "127.0.0.1")
    if teile.scheme != "https" and not (teile.scheme == "http" and lokal):
        raise VerbindungsFehler("Die Adresse muss mit https:// beginnen (verschlüsselte Verbindung).")
    if not teile.hostname or teile.username or teile.password:
        raise VerbindungsFehler("Das ist keine gültige Server-Adresse.")
    return urlunsplit((teile.scheme, teile.netloc, "", "", "")).rstrip("/")


def laden(daten_dir):
    """Eingetragene Server-Adresse oder None."""
    try:
        url = json.loads(_pfad(daten_dir).read_text(encoding="utf-8")).get("url")
        return normalisieren(url) if url else None
    except (OSError, ValueError, VerbindungsFehler):
        return None


def speichern(daten_dir, url, version=""):
    from .hilfen import jetzt_dt
    daten = {"url": normalisieren(url), "seit": jetzt_dt().isoformat(timespec="seconds"), "server_version": version}
    _pfad(daten_dir).write_text(json.dumps(daten, ensure_ascii=False, indent=1), encoding="utf-8")
    return daten["url"]


def trennen(daten_dir):
    _pfad(daten_dir).unlink(missing_ok=True)


def app_kennung():
    """User-Agent der Apps – der Server protokolliert damit, welches Gerät sich verbunden hat."""
    import platform
    import sys

    from . import VERSION_NUMMER
    system = "Mac" if sys.platform == "darwin" else ("Windows" if sys.platform.startswith("win") else "Linux")
    rechner = (platform.node() or "").split(".")[0][:40]
    return f"Buchhaltung-App/{VERSION_NUMMER} ({system}; {rechner})"


def melden(url):
    """Beim Start der App: dem Server kurz Bescheid geben (für das Protokoll). Fehler sind egal."""
    try:
        testen(url)
    except Exception:
        pass


def testen(url):
    """Fragt <url>/version ab. Gibt die Versionsnummer des Servers zurück oder wirft VerbindungsFehler."""
    url = normalisieren(url)
    anfrage = urllib.request.Request(url + "/version", headers={"User-Agent": app_kennung()})
    try:
        with urllib.request.urlopen(anfrage, timeout=TIMEOUT, context=ssl_kontext()) as antwort:
            daten = json.loads(antwort.read(65536).decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise VerbindungsFehler(f"Der Server antwortet mit Fehler {e.code}. Ist die Adresse richtig?")
    except (urllib.error.URLError, OSError) as e:
        grund = getattr(e, "reason", e)
        raise VerbindungsFehler(f"Server nicht erreichbar ({grund}). Adresse und Internetverbindung prüfen.")
    except ValueError:
        raise VerbindungsFehler("Unter dieser Adresse läuft kein Buchhaltungs-Server.")
    version = str(daten.get("version") or "") if isinstance(daten, dict) else ""
    if not version:
        raise VerbindungsFehler("Unter dieser Adresse läuft kein Buchhaltungs-Server.")
    return version
