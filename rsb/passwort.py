"""Passwort des Inhabers zurücksetzen (z. B. wenn es vergessen wurde) – auf dem Server per SSH:

    buchhaltung-passwort
    (bzw. docker compose -f /opt/buchhaltung/docker-compose.yml exec rsb python -m rsb.passwort)

Erzeugt ein neues, zufälliges Passwort, speichert es und zeigt es einmal an. Die Daten bleiben unverändert; der
Vorgang steht im Änderungsprotokoll. Weitere Benutzer setzt der Inhaber danach selbst unter
Einstellungen → Anmeldung & Benutzer zurück.
"""
import secrets
import string
import sys

from werkzeug.security import generate_password_hash

from . import create_app
from . import db as dbm


def neues_passwort(laenge=16):
    zeichen = string.ascii_letters + string.digits
    return "".join(secrets.choice(zeichen) for _ in range(laenge))


def zuruecksetzen(app, passwort=None):
    passwort = passwort or neues_passwort()
    con = dbm.verbinden(app.config["DB_PFAD"])
    try:
        with dbm.Transaktion(con):
            dbm.einstellungen_speichern({"passwort_hash": generate_password_hash(passwort), "login_aktiv": True}, con)
            from . import passwortregel
            passwortregel.merken(con, erzwingen=True)
            dbm.protokollieren("passwort_zurueckgesetzt", "system", None, {"benutzer": "inhaber", "quelle": "Server"},
                               con=con)
    finally:
        con.close()
    return passwort


def main():
    app = create_app()
    pw = zuruecksetzen(app)
    print("\nNeues Passwort für die Anmeldung (Benutzername leer lassen):\n")
    print(f"    {pw}\n")
    print("Bitte dem Kunden sicher mitteilen (z. B. per Telefon) und nach der Anmeldung unter")
    print("Einstellungen → Anmeldung & Benutzer ändern lassen.\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
