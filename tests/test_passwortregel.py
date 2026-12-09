"""Passwort-Richtlinie: Passwörter laufen nach X Tagen ab, danach Pflicht zur Änderung, dann beginnt die Frist neu."""
from datetime import timedelta

import pytest
from werkzeug.security import generate_password_hash

from rsb import benutzer as bn
from rsb import db as dbm
from rsb import passwortregel
from rsb.hilfen import heute_datum
from tests.conftest import post


@pytest.fixture(autouse=True)
def anmeldung_an(app):
    con = dbm.verbinden(app.config["DB_PFAD"])
    dbm.einstellungen_speichern({"passwort_hash": generate_password_hash("geheim123"), "login_aktiv": True}, con)
    con.commit()
    con.close()
    bn._versuche.clear()
    yield
    bn._versuche.clear()


def anmelden(app, name, pw):
    c = app.test_client()
    r = c.post("/login", data={"benutzer": name, "passwort": pw}, environ_base={"REMOTE_ADDR": "198.51.100.7"})
    with c.session_transaction() as s:
        s["csrf"] = "test-token"
    return c, r


def setzen(app, **werte):
    con = dbm.verbinden(app.config["DB_PFAD"])
    with dbm.Transaktion(con):
        dbm.einstellungen_speichern(werte, con)
    con.close()


def vor_tagen(n):
    return (heute_datum() - timedelta(days=n)).isoformat()


def test_regel_aus_keine_pflicht(app):
    setzen(app, passwort_geaendert_am=vor_tagen(500))
    c, _ = anmelden(app, "", "geheim123")
    assert c.get("/kunden").status_code == 200


def test_abgelaufen_erzwingt_aenderung_und_frist_beginnt_neu(app, con):
    setzen(app, passwort_ablauf_tage=42, passwort_geaendert_am=vor_tagen(43))
    c, _ = anmelden(app, "", "geheim123")
    r = c.get("/kunden")
    assert r.status_code == 302 and "/passwort-erneuern" in r.headers["Location"]
    assert "Passwort abgelaufen" in c.get("/passwort-erneuern").get_data(as_text=True)
    # gleiches Passwort wird abgelehnt, falsches bisheriges auch
    post(c, "/passwort-erneuern", alt="geheim123", neu="geheim123", neu2="geheim123")
    assert c.get("/kunden").status_code == 302
    post(c, "/passwort-erneuern", alt="falsch123", neu="neues-pw-1", neu2="neues-pw-1")
    assert c.get("/kunden").status_code == 302
    r = post(c, "/passwort-erneuern?weiter=/kunden", alt="geheim123", neu="neues-pw-1", neu2="neues-pw-1")
    assert r.status_code == 302 and r.headers["Location"].endswith("/kunden")
    assert c.get("/kunden").status_code == 200
    assert dbm.einstellung("passwort_geaendert_am", con) == heute_datum().isoformat()
    assert passwortregel.verbleibend(con, {}) == 42
    assert anmelden(app, "", "neues-pw-1")[0].get("/kunden").status_code == 200


def test_hinweis_vor_ablauf(app):
    setzen(app, passwort_ablauf_tage=42, passwort_geaendert_am=vor_tagen(38))
    c, _ = anmelden(app, "", "geheim123")
    seite = c.get("/kunden").get_data(as_text=True)
    assert "Ihr Passwort läuft in 4 Tagen ab" in seite


def test_einschalten_ohne_datum_zaehlt_ab_heute(app, con):
    c, _ = anmelden(app, "", "geheim123")
    r = post(c, "/einstellungen/passwortregel", tage="28")
    assert r.status_code == 302
    assert dbm.einstellung("passwort_ablauf_tage", con) == 28
    assert passwortregel.verbleibend(con, {}) == 28
    assert c.get("/kunden").status_code == 200
    assert "Passwort-Richtlinie" in c.get("/einstellungen/sicherheit").get_data(as_text=True)


def test_mitarbeiter_muss_gesetztes_passwort_aendern(app, con):
    setzen(app, passwort_ablauf_tage=42, passwort_geaendert_am=vor_tagen(1))
    inhaber, _ = anmelden(app, "", "geheim123")
    post(inhaber, "/benutzer/neu", name="max", anzeigename="Max", rolle="mitarbeiter", passwort="start-pw-1",
         passwort2="start-pw-1")
    c, _ = anmelden(app, "max", "start-pw-1")
    r = c.get("/kunden")
    assert r.status_code == 302 and "/passwort-erneuern" in r.headers["Location"]
    post(c, "/passwort-erneuern", alt="start-pw-1", neu="eigenes-pw-1", neu2="eigenes-pw-1")
    assert c.get("/kunden").status_code == 200  # Sitzung bleibt gültig
    bid = con.execute("SELECT id FROM benutzer WHERE name='max'").fetchone()[0]
    assert passwortregel.verbleibend(con, {"benutzer_id": bid}) == 42
    # Inhaber selbst ist nicht betroffen (sein Passwort ist erst 1 Tag alt)
    assert inhaber.get("/kunden").status_code == 200


def test_zuruecksetzen_erzwingt_aenderung(app, con):
    from rsb import passwort
    setzen(app, passwort_ablauf_tage=42)
    neu = passwort.zuruecksetzen(app)
    c, _ = anmelden(app, "", neu)
    assert "/passwort-erneuern" in c.get("/kunden").headers["Location"]
