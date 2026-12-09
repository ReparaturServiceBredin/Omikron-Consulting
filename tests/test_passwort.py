"""Vergessenes Passwort auf dem Server zurücksetzen (python -m rsb.passwort)."""
from werkzeug.security import check_password_hash

from conftest import post
from rsb import create_app
from rsb import db as dbm
from rsb import passwort


def test_passwort_zuruecksetzen_und_anmelden(tmp_path, monkeypatch):
    monkeypatch.setenv("RSB_MODUS", "server")
    app = create_app(tmp_path / "Daten", testing=True)
    con = dbm.verbinden(app.config["DB_PFAD"])
    with dbm.Transaktion(con):
        dbm.einstellungen_speichern({"passwort_hash": "vergessen", "login_aktiv": True}, con)
    neu = passwort.zuruecksetzen(app)
    assert len(neu) == 16 and check_password_hash(dbm.einstellung("passwort_hash", con), neu)
    assert con.execute("SELECT COUNT(*) FROM protokoll WHERE aktion='passwort_zurueckgesetzt'").fetchone()[0] == 1
    con.close()
    c = app.test_client()
    c.environ_base["REMOTE_ADDR"] = "203.0.113.5"  # Zugriff aus dem Internet
    r = c.post("/login", data={"passwort": neu})
    assert r.status_code == 302 and "/login" not in r.headers["Location"]
    assert c.get("/kunden").status_code == 200


def test_kommandozeile_zeigt_passwort(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("RSB_DATEN", str(tmp_path / "Daten"))
    assert passwort.main() == 0
    ausgabe = capsys.readouterr().out
    assert "Neues Passwort" in ausgabe and "Benutzername leer lassen" in ausgabe
