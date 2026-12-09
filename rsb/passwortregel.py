"""Passwort-Richtlinie: Passwörter laufen nach einer einstellbaren Zahl von Tagen ab.

Gilt für den Inhaber und alle weiteren Benutzer. Nach jeder Passwortänderung beginnt die Frist von vorn.
Auf dem Server gilt die Regel damit für alle Geräte (Windows-App, Mac-App, Browser), weil dort angemeldet wird.
Bei Anmeldung mit dem Microsoft-Konto (Entra) regelt Microsoft das Passwort – dann ist diese Regel ohne Wirkung.
"""
from datetime import date, timedelta

from . import db as dbm
from .hilfen import heute, heute_datum

ERZWINGEN = "1970-01-01"   # Passwort muss bei der nächsten Anmeldung geändert werden (z. B. nach Zurücksetzen)
WARNEN_TAGE = 7


def tage(con=None):
    """Gültigkeitsdauer in Tagen; 0 = Regel aus."""
    try:
        return max(0, int(dbm.einstellung("passwort_ablauf_tage", con) or 0))
    except (TypeError, ValueError):
        return 0


def _datum(text):
    try:
        return date.fromisoformat(str(text)[:10])
    except (TypeError, ValueError):
        return None


def geaendert_am(con, sitzung):
    """Datum der letzten Passwortänderung des angemeldeten Benutzers (ohne Angabe: Beginn der Regel)."""
    if sitzung.get("benutzer_id"):
        r = con.execute("SELECT passwort_geaendert_am FROM benutzer WHERE id=?", (sitzung["benutzer_id"],)).fetchone()
        wert = r["passwort_geaendert_am"] if r else None
    else:
        wert = dbm.einstellung("passwort_geaendert_am", con)
    return _datum(wert) or _datum(dbm.einstellung("passwort_regel_seit", con)) or heute_datum()


def verbleibend(con, sitzung):
    """Tage bis zum Ablauf (0 oder weniger = abgelaufen); None, wenn die Regel nicht gilt."""
    if sitzung.get("entra"):
        return None
    t = tage(con)
    if not t:
        return None
    return (geaendert_am(con, sitzung) + timedelta(days=t) - heute_datum()).days


def abgelaufen(con, sitzung):
    rest = verbleibend(con, sitzung)
    return rest is not None and rest <= 0


def merken(con, benutzer_id=None, erzwingen=False):
    """Passwort wurde gesetzt: Frist beginnt neu. erzwingen=True (bei aktiver Regel): Änderung bei nächster Anmeldung."""
    wert = ERZWINGEN if erzwingen and tage(con) else heute()
    if benutzer_id:
        con.execute("UPDATE benutzer SET passwort_geaendert_am=? WHERE id=?", (wert, benutzer_id))
    else:
        dbm.einstellungen_speichern({"passwort_geaendert_am": wert}, con)
